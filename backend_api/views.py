import hashlib
import hmac
import json
import os
import re
import secrets
from datetime import datetime, time, timedelta
from functools import wraps
from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.db import IntegrityError, transaction
from django.http import JsonResponse, HttpResponse
from django.shortcuts import redirect
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime
from django.views.decorators.csrf import csrf_exempt

from .models import (Account, ApiToken, BackendSettings, CaptchaChallenge,
    EmailVerifyRecord, FinanceSnapshot, FrontendUser,
)
from . import wechat
from home.captcha import (REGISTER_SESSION_KEY, clear_code, new_code,
    LOGIN_CHARSET, LOGIN_LENGTH, render as render_captcha,
)

User = get_user_model()

PHONE_PATTERN = re.compile(r"^1[3-9]\d{9}$")
EMAIL_PATTERN = re.compile(r"^[\w.+-]+@[\w-]+(\.[\w-]+)+$")
# 用户名：3–20 位，可含字母、数字、下划线、中文，首尾不用下划线。
USERNAME_PATTERN = re.compile(r"^[\w\u4e00-\u9fa5]{3,20}$")
MAX_BODY_SIZE = 5 * 1024 * 1024


def json_error(detail, status=400):
    return JsonResponse({"detail": detail}, status=status)


def parse_body(request):
    if len(request.body) > MAX_BODY_SIZE:
        raise ValueError("请求数据过大")
    if not request.body:
        return {}
    try:
        value = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("请求体不是有效 JSON") from error
    if not isinstance(value, dict):
        raise ValueError("请求体必须是 JSON 对象")
    return value


def handle_body_errors(view):
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        try:
            return view(request, *args, **kwargs)
        except ValueError as error:
            return json_error(str(error))
        except IntegrityError:
            return json_error("用户名已存在", status=409)

    return wrapped


def get_api_user(request):
    header = request.headers.get("Authorization", "").strip()
    match = re.match(r"^(?:Bearer|Token)\s+(.+)$", header, re.IGNORECASE)
    if not match:
        return None
    try:
        token_obj = ApiToken.objects.select_related("user").get(
            key=match.group(1).strip()
        )
    except ApiToken.DoesNotExist:
        return None
    user = token_obj.user
    if not user.is_active:
        return None

    # 会话有效期：距最后活跃超过 SESSION_TTL_DAYS 天即过期，删除该令牌并返回 401；
    # 未过期则滑动续期——刷新最后活跃时间，活跃用户不掉线，长期不活跃才掉登录。
    ttl = timedelta(days=settings.SESSION_TTL_DAYS)
    now = timezone.now()
    if now - token_obj.created_at > ttl:
        token_obj.delete()
        return None
    token_obj.created_at = now
    token_obj.save(update_fields=["created_at"])
    return user


def token_required(view):
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        user = get_api_user(request)
        if user is None or not user.is_active:
            return json_error("未登录或 Token 已失效", status=401)
        request.api_user = user
        return view(request, *args, **kwargs)

    return csrf_exempt(wrapped)


def admin_token_required(view):
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        user = get_api_user(request)
        if user is None or not user.is_active:
            return json_error("未登录或 Token 已失效", status=401)
        if not user.is_staff:
            return json_error("无管理员权限", status=403)
        request.api_user = user
        return view(request, *args, **kwargs)

    return csrf_exempt(wrapped)


def _account_of(user):
    """取账号资料对象；缺失时补建。"""
    account, _ = Account.objects.get_or_create(
        user=user,
        defaults={"nickname": user.username},
    )
    return account


def account_payload(user):
    account = _account_of(user)
    return {
        "id": str(user.pk),
        "username": user.username,
        "email": user.email or "",
        "phone": account.phone or "",
        "nickname": account.nickname or "",
        "openid": account.openid or "",
        "authType": "wechat" if account.openid else "password",
        "createdAt": account.created_at.isoformat(),
    }


def create_api_token(user):
    # 多端共存：同一账号可在 App / PC / 小程序同时在线，签发新令牌不剔除旧令牌；
    # 旧令牌继续有效，仅在账号被禁用、或该端手动退出（本地清除凭据）后失效。
    return ApiToken.objects.create(user=user).key


def sync_frontend_user(user):
    account = _account_of(user)
    if account.phone:
        FrontendUser.objects.update_or_create(
            phone=account.phone,
            defaults={"auth_type": "password"},
        )


def password_matches_legacy(account, password):
    if not account.legacy_salt or not account.legacy_password_hash:
        return False
    try:
        actual = hashlib.scrypt(
            password.encode("utf-8"),
            salt=account.legacy_salt.encode("utf-8"),
            n=16384,
            r=8,
            p=1,
            dklen=64,
        ).hex()
    except (ValueError, MemoryError):
        return False
    return hmac.compare_digest(actual, account.legacy_password_hash)




# 记账本 H5 入口页面：产物 index.html 内的脚本/样式按根绝对路径引用，
# 其内部资源由 /assets/、/static/ 托管；本视图只返回入口 HTML。
def ledger_h5_entry(request):
    index_path = os.path.join(settings.LEDGER_H5_DIR, "index.html")
    if not os.path.exists(index_path):
        return JsonResponse({"ok": False, "message": "记账本 H5 尚未构建"}, status=404)
    with open(index_path, "r", encoding="utf-8") as handle:
        html = handle.read()
    return HttpResponse(html, content_type="text/html; charset=utf-8")


def health(request):
    if request.method != "GET":
        return json_error("请求方法不支持", status=405)
    return JsonResponse({"ok": True, "service": "grant-django-backend"})


def app_version(request):
    """公开的最新客户端版本信息：App/H5/小程序据此检测更新并展示一致版本号。"""
    if request.method != "GET":
        return json_error("请求方法不支持", status=405)
    try:
        version_code = int(os.environ.get("APP_VERSION_CODE", "125") or 125)
    except ValueError:
        version_code = 125
    force_update = os.environ.get("APP_FORCE_UPDATE", "0").lower() in {"1", "true", "yes"}
    return JsonResponse(
        {
            "versionName": os.environ.get(
                "APP_VERSION_NAME", "1.1.25"
            ).strip(),
            "versionCode": version_code,
            "apkUrl": os.environ.get(
                "APP_APK_URL",
                "https://api.zxtselect.com/apk/grant-jizhang-1.1.25.apk",
            ).strip(),
            "releaseNotes": os.environ.get("APP_RELEASE_NOTES", "").strip(),
            "forceUpdate": force_update,
            "wgtUrl": os.environ.get("APP_WGT_URL", "").strip(),
            "wgtVersion": os.environ.get("APP_WGT_VERSION", "").strip(),
            "blogUrl": os.environ.get(
                "BLOG_SITE_URL",
                "https://api.zxtselect.com/app/index.html",
            ).strip(),
            "registerUrl": os.environ.get(
                "BLOG_REGISTER_URL",
                "https://api.zxtselect.com/app/register.html",
            ).strip(),
            "profileUrl": os.environ.get(
                "BLOG_PROFILE_URL",
                "https://api.zxtselect.com/app/profile.html",
            ).strip(),
        }
    )


def root(request):
    frontend_url = os.environ.get("FRONTEND_URL")
    if not frontend_url:
        hostname = urlsplit(f"//{request.get_host()}").hostname or "127.0.0.1"
        frontend_port = os.environ.get("FRONTEND_PORT", "5173")
        frontend_url = f"{request.scheme}://{hostname}:{frontend_port}"
    return redirect(frontend_url)


def _verify_register_captcha(request, body):
    """校验注册图形验证码。

    会话中存在 ``register_captcha``（Web 注册页流程）时强制校验；
    旧版 App / 小程序等无会话调用不带验证码，直接放行，避免影响存量客户端。
    """
    expected = request.session.get(REGISTER_SESSION_KEY)
    if not expected:
        return True, ""
    value = str(body.get("captcha") or "").replace(" ", "").strip()
    if not value:
        return False, "请输入字母+数字验证码"
    normalized = value.upper()
    if len(normalized) != 6 or not re.fullmatch(r"[A-Z0-9]+", normalized):
        return False, "验证码为 6 位字母或数字"
    if not hmac.compare_digest(normalized, expected.upper()):
        return False, "验证码不正确，请重新输入"
    clear_code(request, REGISTER_SESSION_KEY)
    return True, ""


@csrf_exempt
@handle_body_errors
def register(request):
    if request.method != "POST":
        return json_error("请求方法不支持", status=405)
    body = parse_body(request)
    username = str(body.get("username") or body.get("phone") or "").strip()
    password = str(body.get("password") or "")
    nickname = str(body.get("nickname") or "").strip()[:32]
    phone = str(body.get("phone") or "").strip()
    email = str(body.get("email") or "").strip().lower()

    if not USERNAME_PATTERN.fullmatch(username):
        return json_error("用户名需 3–20 位，可用字母、数字、下划线或中文")
    if len(password) < 4:
        return json_error("密码至少 4 位")
    if User.objects.filter(username=username).exists():
        return json_error("该用户名已注册", status=409)
    # 图形验证码：Web 注册流程会话里存在注册验证码时强制校验；旧客户端无会话则放行。
    captcha_ok, captcha_msg = _verify_register_captcha(request, body)
    if not captcha_ok:
        return json_error(captcha_msg)
    # 手机号为可选资料项：填了就按手机号格式校验，不做唯一性强约束。
    if phone and not PHONE_PATTERN.fullmatch(phone):
        return json_error("手机号格式不正确")
    # 邮箱为可选资料项：填了就按格式校验并检查占用，写入 User.email。
    if email:
        if not EMAIL_PATTERN.fullmatch(email):
            return json_error("邮箱格式不正确")
        if User.objects.filter(email__iexact=email).exists():
            return json_error("该邮箱已被注册", status=409)

    with transaction.atomic():
        user = User.objects.create_user(
            username=username,
            password=password,
            email=email,
        )
        Account.objects.create(
            user=user,
            phone=phone or None,
            nickname=nickname or username,
        )
        token = create_api_token(user)
        sync_frontend_user(user)

    # 注册只签发账单端 Token；博客注册页会回登录页，不应覆盖已有站点会话。
    return JsonResponse(
        {"ok": True, "user": account_payload(user), "token": token},
        status=201,
    )



# 登录图形验证码挑战：5 分钟有效，一次性作废（供 App / H5 / 小程序等无会话客户端使用）。
LOGIN_CAPTCHA_TTL = 300


def _issue_login_captcha():
    code = new_code(LOGIN_LENGTH, LOGIN_CHARSET)
    return CaptchaChallenge.objects.create(
        purpose=CaptchaChallenge.PURPOSE_LOGIN,
        code=code,
        expire_at=timezone.now() + timedelta(seconds=LOGIN_CAPTCHA_TTL),
    )


@csrf_exempt
def issue_login_captcha(request):
    if request.method != "GET":
        return json_error("请求方法不支持", status=405)
    challenge = _issue_login_captcha()
    return JsonResponse({
        "challengeId": challenge.challenge_id,
        "imageUrl": "/auth/captcha/%s/image/" % challenge.challenge_id,
        "expiresIn": LOGIN_CAPTCHA_TTL,
    })


@csrf_exempt
def login_captcha_image(request, challenge_id):
    challenge = CaptchaChallenge.objects.filter(
        challenge_id=challenge_id,
        purpose=CaptchaChallenge.PURPOSE_LOGIN,
    ).first()
    if challenge is None or challenge.consumed or challenge.is_expired:
        return HttpResponse("not found", status=404)
    return HttpResponse(render_captcha(challenge.code), content_type="image/png")


def _verify_login_captcha(body):
    challenge_id = str(body.get("challengeId") or "").strip()
    value = str(body.get("captcha") or "").replace(" ", "").strip()
    if not challenge_id:
        return False, "请输入图形验证码"
    if not value:
        return False, "请输入图形验证码"
    challenge = CaptchaChallenge.objects.filter(
        challenge_id=challenge_id,
        purpose=CaptchaChallenge.PURPOSE_LOGIN,
    ).first()
    if challenge is None:
        return False, "验证码已失效，请刷新后重试"
    if challenge.consumed or challenge.is_expired:
        return False, "验证码已失效，请刷新后重试"
    if len(value) != LOGIN_LENGTH or not value.isdigit():
        return False, "验证码为 %d 位数字" % LOGIN_LENGTH
    if not hmac.compare_digest(value, challenge.code):
        return False, "验证码不正确，请重新输入"
    challenge.consumed = True
    challenge.save(update_fields=["consumed"])
    return True, ""


@csrf_exempt
@handle_body_errors
def login(request):
    if request.method != "POST":
        return json_error("请求方法不支持", status=405)
    body = parse_body(request)
    captcha_ok, captcha_msg = _verify_login_captcha(body)
    if not captcha_ok:
        return json_error(captcha_msg)
    username = str(body.get("username") or body.get("phone") or "").strip()
    password = str(body.get("password") or "")
    if "@" in username:
        email_user = User.objects.filter(email__iexact=username).first()
        if email_user is not None:
            username = email_user.get_username()
    user = authenticate(request, username=username, password=password)
    if user is None:
        # 兼容旧账号：手机号曾作为用户名存储，按手机号回退查找。
        account = Account.objects.select_related("user").filter(phone=username).first()
        if account is not None:
            user = authenticate(
                request, username=account.user.username, password=password
            )
            if user is None and password_matches_legacy(account, password):
                account.user.set_password(password)
                account.user.save(update_fields=["password"])
                account.legacy_salt = ""
                account.legacy_password_hash = ""
                account.save(update_fields=["legacy_salt", "legacy_password_hash"])
                user = account.user
    if user is None or not user.is_active:
        return json_error("账号或密码不正确", status=401)

    token = create_api_token(user)
    sync_frontend_user(user)
    # 账单端以 Token 维持登录，避免同源浏览器中的博客 sessionid 被覆盖。
    return JsonResponse({"ok": True, "user": account_payload(user), "token": token})


@csrf_exempt
@handle_body_errors
def wechat_login(request):
    """微信小程序静默登录：code 换 openid，按 openid 找/建账号并签发 token。"""
    if request.method != "POST":
        return json_error("请求方法不支持", status=405)
    body = parse_body(request)
    code = str(body.get("code") or "").strip()
    try:
        session = wechat.code2session(code)
    except wechat.WechatAuthError as error:
        return json_error(error.detail, status=401)

    openid = session["openid"]
    unionid = session["unionid"]
    account = Account.objects.filter(openid=openid).select_related("user").first()
    if account is None:
        username = f"wx_{openid}"
        with transaction.atomic():
            user = User.objects.create_user(username=username)
            account = Account.objects.create(
                user=user,
                openid=openid,
                unionid=unionid,
            )
    elif unionid and account.unionid != unionid:
        account.unionid = unionid
        account.save(update_fields=["unionid"])

    if not account.user.is_active:
        return json_error("账号已被禁用", status=403)

    token = create_api_token(account.user)
    return JsonResponse({"ok": True, "user": account_payload(account.user), "token": token})


@admin_token_required
def admin_overview(request):
    if request.method != "GET":
        return json_error("请求方法不支持", status=405)
    settings_row = BackendSettings.objects.select_related("primary_user").filter(pk=1).first()
    snapshots = {
        item.user_id: {"phone": _account_of(item.user).phone, "snapshot": item.data}
        for item in FinanceSnapshot.objects.select_related("user").all()
    }
    return JsonResponse(
        {
            "ok": True,
            "currentUserId": str(request.api_user.pk),
            "primaryUserId": str(settings_row.primary_user_id) if settings_row and settings_row.primary_user_id else "",
            "users": [account_payload(item.user) for item in Account.objects.select_related("user").all()],
            "snapshots": {
                str(item.user_id): {
                    "phone": _account_of(item.user).phone,
                    "snapshot": snapshots.get(item.user_id, {}).get("snapshot"),
                }
                for item in Account.objects.select_related("user").all()
            },
            "frontendUsers": [
                frontend_user_payload(item) for item in FrontendUser.objects.all()
            ],
        }
    )


@admin_token_required
@handle_body_errors
def admin_users(request):
    if request.method != "POST":
        return json_error("请求方法不支持", status=405)
    body = parse_body(request)
    username = str(body.get("username") or body.get("phone") or "").strip()
    password = str(body.get("password") or "")
    phone = str(body.get("phone") or "").strip()
    if not USERNAME_PATTERN.fullmatch(username):
        return json_error("用户名需 3–20 位，可用字母、数字、下划线或中文")
    if len(password) < 4:
        return json_error("密码至少 4 位")
    if User.objects.filter(username=username).exists():
        return json_error("该用户名已存在", status=409)
    with transaction.atomic():
        user = User.objects.create_user(username=username, password=password)
        account = Account.objects.create(
            user=user, phone=phone or None, nickname=username,
        )
    return JsonResponse(
        {"ok": True, "message": "用户已新增", "user": account_payload(account.user)},
        status=201,
    )


@admin_token_required
@handle_body_errors
def admin_user_item(request, account_id):
    try:
        account = Account.objects.select_related("user").get(pk=account_id)
    except Account.DoesNotExist:
        return json_error("用户不存在", status=404)
    user = account.user
    if request.method == "DELETE":
        user.delete()
        return JsonResponse({"ok": True, "message": "用户已删除"})
    if request.method != "PUT":
        return json_error("请求方法不支持", status=405)
    body = parse_body(request)
    phone = str(body.get("phone") or "").strip()
    password = str(body.get("password") or "")
    if phone and not PHONE_PATTERN.fullmatch(phone):
        return json_error("手机号格式不正确")
    if password and len(password) < 6:
        return json_error("密码至少 6 位")
    account.phone = phone or None
    if password:
        user.set_password(password)
        user.save(update_fields=["password"])
        account.legacy_salt = ""
        account.legacy_password_hash = ""
    account.save()
    return JsonResponse({"ok": True, "message": "用户已修改", "user": account_payload(user)})


@admin_token_required
@handle_body_errors
def admin_primary(request):
    if request.method != "PUT":
        return json_error("请求方法不支持", status=405)
    body = parse_body(request)
    account_id = str(body.get("userId") or "")
    try:
        primary = Account.objects.select_related("user").get(pk=account_id)
    except Account.DoesNotExist:
        return json_error("账号不存在")
    settings_row, _ = BackendSettings.objects.get_or_create(pk=1)
    settings_row.primary_user = primary.user
    settings_row.save(update_fields=["primary_user"])
    return JsonResponse(
        {"ok": True, "message": "主账号已设置", "primaryUserId": str(primary.user.pk)}
    )


def frontend_user_payload(user):
    return {
        "id": user.id,
        "phone": user.phone,
        "authType": user.auth_type,
        "createdAt": user.created_at.isoformat(),
    }


def parse_created_at(value):
    if not value:
        return None
    parsed = parse_datetime(str(value))
    if parsed:
        return parsed
    parsed_date = parse_date(str(value))
    if not parsed_date:
        return None
    return timezone.make_aware(datetime.combine(parsed_date, time.min))


@admin_token_required
@handle_body_errors
def admin_frontend_users(request):
    if request.method not in {"PUT", "POST"}:
        return json_error("请求方法不支持", status=405)
    body = parse_body(request)
    if request.method == "POST":
        phone = str(body.get("phone") or "").strip()
        if not PHONE_PATTERN.fullmatch(phone):
            return json_error("请输入正确的手机号")
        if FrontendUser.objects.filter(phone=phone).exists():
            return json_error("该手机号已存在", status=409)
        user = FrontendUser.objects.create(
            phone=phone,
            auth_type="wechat" if body.get("authType") == "wechat" else "password",
        )
        return JsonResponse(
            {"ok": True, "message": "用户已新增", "user": frontend_user_payload(user)},
            status=201,
        )

    users = body.get("users")
    if not isinstance(users, list):
        return json_error("users 必须是数组")
    clean_users = []
    seen_phones = set()
    for item in users:
        if not isinstance(item, dict):
            continue
        phone = str(item.get("phone") or item.get("username") or "").strip()
        if not PHONE_PATTERN.fullmatch(phone) or phone in seen_phones:
            continue
        seen_phones.add(phone)
        clean_users.append(
            {
                "id": str(item.get("id") or secrets.token_hex(16))[:64],
                "phone": phone,
                "auth_type": "wechat" if item.get("authType") == "wechat" else "password",
                "created_at": parse_created_at(item.get("createdAt")),
            }
        )
    with transaction.atomic():
        FrontendUser.objects.all().delete()
        for item in clean_users:
            values = {
                "phone": item["phone"],
                "auth_type": item["auth_type"],
            }
            if item["created_at"] is not None:
                values["created_at"] = item["created_at"]
            FrontendUser.objects.create(id=item["id"], **values)
    return JsonResponse({"ok": True, "message": "注册用户已同步"})


@admin_token_required
@handle_body_errors
def admin_frontend_user_item(request, user_id):
    try:
        user = FrontendUser.objects.get(pk=user_id)
    except FrontendUser.DoesNotExist:
        return json_error("用户不存在", status=404)
    if request.method == "DELETE":
        user.delete()
        return JsonResponse({"ok": True, "message": "用户已删除"})
    if request.method != "PUT":
        return json_error("请求方法不支持", status=405)
    body = parse_body(request)
    phone = str(body.get("phone") or "").strip()
    if not PHONE_PATTERN.fullmatch(phone):
        return json_error("请输入正确的手机号")
    if FrontendUser.objects.filter(phone=phone).exclude(pk=user_id).exists():
        return json_error("该手机号已存在", status=409)
    user.phone = phone
    user.auth_type = "wechat" if body.get("authType") == "wechat" else "password"
    user.save(update_fields=["phone", "auth_type"])
    return JsonResponse(
        {"ok": True, "message": "用户已修改", "user": frontend_user_payload(user)}
    )


@admin_token_required
@handle_body_errors
def admin_snapshot_item(request, account_id):
    try:
        account = Account.objects.select_related("user").get(pk=account_id)
    except Account.DoesNotExist:
        return json_error("用户不存在", status=404)
    if request.method == "DELETE":
        FinanceSnapshot.objects.filter(user=account.user).delete()
        return JsonResponse({"ok": True, "message": "数据已删除"})
    if request.method != "PUT":
        return json_error("请求方法不支持", status=405)
    snapshot = parse_body(request)
    FinanceSnapshot.objects.update_or_create(user=account.user, defaults={"data": snapshot})
    return JsonResponse({"ok": True, "message": "数据已修改"})




# ---------------------------------------------------------------- 统一用户中心

EMAIL_CODE_TTL = 10 * 60          # 验证码有效期（秒）
EMAIL_CODE_COOLDOWN = 30          # 同邮箱两次发码最小间隔（秒）
EMAIL_CODE_MAX_ATTEMPTS = 5        # 最多试错次数


def _resolve_api_user(request):
    """双鉴权：先按 Token（App / H5），再回退 Session（浏览器站点会话）。

    返回 ``(user, auth_mode)``；未登录返回 ``(None, None)``。
    """
    user = get_api_user(request)
    if user is not None:
        return user, "token"
    if request.headers.get("X-Auth-Scope") == "tab":
        return None, None
    session_user = getattr(request, "user", None)
    if session_user is not None and session_user.is_authenticated:
        # 站点会话需带 site_login 标记（与 home.site_user 口径一致），避免后台登录串号。
        if request.session.get("site_login"):
            return session_user, "session"
    return None, None


def _login_required(view):
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        user, mode = _resolve_api_user(request)
        if user is None or not user.is_active:
            return json_error("未登录或登录已失效", status=401)
        request.api_user = user
        request.api_auth_mode = mode
        return view(request, *args, **kwargs)
    return csrf_exempt(wrapped)


def _blog_stats(user):
    """跨端个人数据聚合：博客文章 / 图集数量（home 应用不可用时返回空计数）。"""
    try:
        from home.models import Article, Photo
        article_count = Article.objects.filter(author=user).count()
        photo_count = Photo.objects.filter(author=user).count()
    except Exception:
        article_count, photo_count = 0, 0
    return {"articles": article_count, "photos": photo_count}


def _ledger_summary(user):
    """账单快照汇总：流水 / 账户 / 分类 / 预算数量。"""
    snapshot = FinanceSnapshot.objects.filter(user=user).first()
    data = snapshot.data if snapshot and isinstance(snapshot.data, dict) else {}
    def _len(key):
        value = data.get(key)
        return len(value) if isinstance(value, list) else (len(value) if isinstance(value, dict) else 0)
    return {
        "records": _len("records"),
        "accounts": _len("accounts"),
        "categories": _len("categories"),
        "budgets": len(data.get("budgets") or {}) if isinstance(data.get("budgets"), dict) else 0,
        "updated_at": snapshot.updated_at.isoformat() if snapshot else "",
    }


def _unified_profile(user):
    account = _account_of(user)
    return {
        "id": str(user.pk),
        "username": user.username,
        "email": user.email or "",
        "phone": account.phone or "",
        "nickname": account.nickname or "",
        "date_joined": user.date_joined.strftime("%Y-%m-%d"),
        "blog": _blog_stats(user),
        "ledger": _ledger_summary(user),
    }


def _send_bind_email_code(email, code):
    """发送绑定 / 换绑验证码邮件，复用 home.email_code 的发码文案。"""
    try:
        from django.core.mail import send_mail
        from django.conf import settings
        subject = "【匡·博客】邮箱绑定验证码"
        body = (
            "你好：\n\n"
            "你正在绑定「匡·博客 / 记账本」账号邮箱，本次验证码是：%s\n"
            "验证码 %d 分钟内有效，请勿转发给他人。\n\n"
            "如果这不是你本人的操作，忽略这封邮件即可。\n\n—— 匡·博客"
        ) % (code, EMAIL_CODE_TTL // 60)
        from_email = getattr(settings, "DEFAULT_FROM_EMAIL", None) or "noreply@kuangblog.local"
        send_mail(subject, body, from_email, [email], fail_silently=False)
    except Exception:
        import logging
        logging.getLogger(__name__).exception("绑定邮箱验证码发送失败：%s", email)
        return False
    return True


@_login_required
def unified_profile(request):
    """统一用户中心：聚合博客 / 账单个人资料与跨端数据概览。"""
    if request.method != "GET":
        return json_error("请求方法不支持", status=405)
    return JsonResponse({"ok": True, "profile": _unified_profile(request.api_user)})


@_login_required
@handle_body_errors
def send_bind_email_code(request):
    """给当前账号待绑定邮箱发验证码（服务端记录，供 App / H5 / Web 共用）。"""
    if request.method != "POST":
        return json_error("请求方法不支持", status=405)
    body = parse_body(request)
    email = str(body.get("email") or "").strip().lower()
    if not EMAIL_PATTERN.fullmatch(email):
        return json_error("邮箱格式不正确，请检查后重试")
    # 邮箱已被其他账号占用则不可绑定。
    occupied = User.objects.filter(email__iexact=email).exclude(pk=request.api_user.pk).exists()
    if occupied:
        return json_error("该邮箱已绑定其他账号", status=409)

    latest = EmailVerifyRecord.objects.filter(
        email=email, purpose=EmailVerifyRecord.PURPOSE_BIND,
    ).order_by("-created_at").first()
    if latest and latest.created_at:
        elapsed = (timezone.now() - latest.created_at).total_seconds()
        if elapsed < EMAIL_CODE_COOLDOWN:
            return json_error("请 %d 秒后再获取验证码" % int(EMAIL_CODE_COOLDOWN - elapsed), status=429)

    code = "".join(secrets.choice("0123456789") for _ in range(6))
    if not _send_bind_email_code(email, code):
        return json_error("验证码邮件发送失败，请稍后重试", status=500)
    expire_at = timezone.now() + timezone.timedelta(seconds=EMAIL_CODE_TTL)
    EmailVerifyRecord.objects.create(
        email=email, purpose=EmailVerifyRecord.PURPOSE_BIND,
        code=code, expire_at=expire_at,
    )
    return JsonResponse({"ok": True, "message": "验证码已发送到 %s" % email,
                        "cooldown": EMAIL_CODE_COOLDOWN})


def _verify_bind_email(user, email, code):
    """校验绑定邮箱验证码；通过后返回 (True, "")，否则 (False, 提示)。"""
    record = EmailVerifyRecord.objects.filter(
        email=email, purpose=EmailVerifyRecord.PURPOSE_BIND, consumed=False,
    ).order_by("-created_at").first()
    if record is None:
        return False, "请先点击「获取验证码」"
    if timezone.now() > record.expire_at:
        return False, "验证码已过期，请重新获取"
    if record.attempts >= EMAIL_CODE_MAX_ATTEMPTS:
        return False, "验证码错误次数过多，请重新获取"
    if not (code.isdigit() and len(code) == 6):
        record.attempts += 1
        record.save(update_fields=["attempts"])
        return False, "验证码为 6 位数字"
    if not hmac.compare_digest(record.code, code):
        record.attempts += 1
        record.save(update_fields=["attempts"])
        return False, "验证码不正确，请重新输入"
    record.consumed = True
    record.save(update_fields=["consumed"])
    return True, ""


@_login_required
@handle_body_errors
def bind_email(request):
    """绑定 / 更换邮箱：需通过邮箱验证码；复用 User.email。"""
    if request.method != "POST":
        return json_error("请求方法不支持", status=405)
    body = parse_body(request)
    email = str(body.get("email") or "").strip().lower()
    code = str(body.get("code") or "").strip()
    if not EMAIL_PATTERN.fullmatch(email):
        return json_error("邮箱格式不正确，请检查后重试")
    occupied = User.objects.filter(email__iexact=email).exclude(pk=request.api_user.pk).exists()
    if occupied:
        return json_error("该邮箱已绑定其他账号", status=409)
    ok, message = _verify_bind_email(request.api_user, email, code)
    if not ok:
        return json_error(message)
    request.api_user.email = email
    request.api_user.save(update_fields=["email"])
    return JsonResponse({"ok": True, "message": "邮箱已绑定", "profile": _unified_profile(request.api_user)})


@_login_required
@handle_body_errors
def bind_phone(request):
    """绑定 / 更换手机号：只做格式 + 唯一性校验，短信验证码后期再加。"""
    if request.method != "POST":
        return json_error("请求方法不支持", status=405)
    body = parse_body(request)
    phone = str(body.get("phone") or "").strip()
    if phone and not PHONE_PATTERN.fullmatch(phone):
        return json_error("手机号格式不正确")
    occupied = Account.objects.filter(phone=phone).exclude(user=request.api_user).first()
    if occupied is not None:
        return json_error("该手机号已绑定其他账号", status=409)
    account = _account_of(request.api_user)
    account.phone = phone or None
    account.save(update_fields=["phone"])
    sync_frontend_user(request.api_user)
    return JsonResponse({"ok": True, "message": "手机号已保存", "profile": _unified_profile(request.api_user)})


@token_required
@handle_body_errors
def finance_sync(request):
    user = request.api_user
    if request.method == "GET":
        snapshot = FinanceSnapshot.objects.filter(user=user).first()
        return JsonResponse({"ok": True, "snapshot": snapshot.data if snapshot else None})
    if request.method == "PUT":
        data = parse_body(request)
        FinanceSnapshot.objects.update_or_create(user=user, defaults={"data": data})
        return JsonResponse({"ok": True, "message": "云端数据已保存"})
    if request.method == "DELETE":
        FinanceSnapshot.objects.filter(user=user).delete()
        return JsonResponse({"ok": True, "message": "云端数据已删除"})
    return json_error("请求方法不支持", status=405)
