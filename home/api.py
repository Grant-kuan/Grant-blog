"""JSON API：前后端分离后的接口层。

约定：
- 所有接口返回 JSON（验证码图片除外），字段用 snake_case；
- 认证走 Session Cookie（浏览器自动带 cookie），POST 需要 X-CSRFToken；
- 校验失败统一 400 + {"ok": false, "errors": {字段: [中文提示]}}。
"""
import json
import re
import time

from django.contrib.auth import get_user_model
from django.contrib.auth import login as auth_login
from django.contrib.auth import logout as auth_logout
from django.contrib.auth import update_session_auth_hash
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.paginator import Paginator
from django.core.validators import validate_email
from django.db.models import Count, F, Q, Sum
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404
from django.utils.html import escape
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST

from .captcha import (
    REGISTER_SESSION_KEY,
    RESET_SESSION_KEY,
    SESSION_KEY,
    clear_code,
    ensure_code,
    render as render_captcha,
)
from .email_code import (
    CODE_TTL,
    COOLDOWN,
    clear as clear_email_code,
    cooldown_left,
    issue as issue_email_code,
    send_code as send_email_code,
)
from .forms import ASCII_EMAIL_RE, LoginForm, PasswordResetForm, RegisterForm
from .models import Article, CarouselImage, Category, Photo, resolve_image_url
from .site_auth import mark_site_login, site_user

User = get_user_model()

CAPTCHA_KEYS = {
    'login': SESSION_KEY,
    'register': REGISTER_SESSION_KEY,
    'reset': RESET_SESSION_KEY,
}
PAGE_SIZE = 6
FRONTEND = '/app'


# ---------------------------------------------------------------- 基础工具

def _payload(request):
    """同时接受 JSON body 和表单编码。"""
    if request.content_type and 'application/json' in request.content_type:
        try:
            data = json.loads(request.body.decode('utf-8') or '{}')
        except (ValueError, UnicodeDecodeError):
            return {}
        return data if isinstance(data, dict) else {}
    return request.POST


def _errors(form):
    result = {}
    for field, messages in form.errors.items():
        key = 'non_field' if field == '__all__' else field
        result[key] = [str(m) for m in messages]
    return result


def _fail(form, message='请检查填写内容。'):
    return JsonResponse({'ok': False, 'message': message, 'errors': _errors(form)}, status=400)


def _new_password_error(value):
    if not value:
        return '请输入新密码。'
    if len(value) < 8:
        return '密码至少 8 位。'
    if len(value) > 32:
        return '密码最多 32 位。'
    if not re.search(r'[A-Za-z]', value) or not re.search(r'\d', value):
        return '密码需同时包含字母和数字。'
    return ''


# ---------------------------------------------------------------- 序列化

def _category(cat):
    count = getattr(cat, 'article_count', None)
    data = {
        'name': cat.name,
        'slug': cat.slug,
        'intro': cat.intro,
        'url': '%s/category.html?slug=%s' % (FRONTEND, cat.slug),
    }
    if count is not None:
        data['count'] = count
    return data


def _article(article, detail=False):
    data = {
        'title': article.title,
        'slug': article.slug,
        'url': '%s/article.html?slug=%s' % (FRONTEND, article.slug),
        'category': {'name': article.category.name, 'slug': article.category.slug,
                     'url': '%s/category.html?slug=%s' % (FRONTEND, article.category.slug)},
        'summary': article.summary,
        'cover': article.cover_url,
        'tags': article.tag_list,
        'read_minutes': article.read_minutes,
        'views': article.views,
        'date': article.created_at.strftime('%Y-%m-%d'),
        'date_cn': '%d 年 %d 月 %d 日' % (
            article.created_at.year, article.created_at.month, article.created_at.day),
    }
    if detail:
        author = article.author.username if article.author else '匡'
        paragraphs = [p.strip() for p in article.content.split('\n') if p.strip()]
        data.update({
            'author': author,
            'content_html': ''.join('<p>%s</p>' % escape(p) for p in paragraphs),
        })
    return data


def _page(page_obj):
    return {
        'number': page_obj.number,
        'total_pages': page_obj.paginator.num_pages,
        'count': page_obj.paginator.count,
        'has_previous': page_obj.has_previous(),
        'previous': page_obj.previous_page_number() if page_obj.has_previous() else None,
        'has_next': page_obj.has_next(),
        'next': page_obj.next_page_number() if page_obj.has_next() else None,
        'pages': [n for n in range(1, page_obj.paginator.num_pages + 1)
                  if abs(n - page_obj.number) < 3],
    }


def _banner(image):
    return {
        'id': image.id,
        'title': image.title,
        'image': image.image_url,
        'order': image.slide.order,
    }


def _site_data():
    categories = Category.objects.annotate(article_count=Count('articles'))
    hot = Article.objects.select_related('category').order_by('-views')[:5]

    tag_counter = {}
    for raw in Article.objects.values_list('tags', flat=True):
        for tag in (raw or '').replace('，', ',').split(','):
            tag = tag.strip()
            if tag:
                tag_counter[tag] = tag_counter.get(tag, 0) + 1
    tags = sorted(tag_counter.items(), key=lambda kv: (-kv[1], kv[0]))[:12]

    stats = {
        'articles': Article.objects.count(),
        'categories': Category.objects.count(),
        'photos': Photo.objects.count(),
        'views': Article.objects.aggregate(total=Sum('views'))['total'] or 0,
    }
    return {
        'categories': [_category(c) for c in categories],
        'hot_articles': [_article(a) for a in hot],
        'tags': [{'name': name, 'count': count} for name, count in tags],
        'stats': stats,
    }


# ---------------------------------------------------------------- 站点 / 内容

@ensure_csrf_cookie
@require_GET
def site(request):
    """导航、侧栏、页脚共用的公共数据；同时下发 csrftoken cookie。"""
    return JsonResponse({'ok': True, **_site_data()})


@require_GET
def home(request):
    articles = Article.objects.select_related('category').all()
    featured = Article.objects.select_related('category').filter(is_featured=True).first() \
        or articles.first()
    carousel = Article.objects.select_related('category') \
        .order_by('-is_featured', '-created_at')[:5]
    banners = CarouselImage.objects.filter(slide__is_active=True) \
        .select_related('slide').order_by('slide__order', 'slide__id', 'order', 'id')[:12]
    page = Paginator(articles, PAGE_SIZE).get_page(request.GET.get('page'))
    return JsonResponse({
        'ok': True,
        'featured': _article(featured) if featured else None,
        'carousel': [_article(a) for a in carousel],
        'banners': [_banner(b) for b in banners],
        'total': articles.count(),
        'page': _page(page),
        'articles': [_article(a) for a in page],
        'categories': [_category(c) for c in
                       Category.objects.annotate(article_count=Count('articles'))],
        'site': _site_data(),
    })


@require_GET
def articles(request, slug=None):
    """栏目页 / 文章详情。

    /api/articles/?category=news&page=1  → 栏目列表
    /api/articles/<slug>/                → 详情（阅读量 +1）
    """
    if slug:
        article = get_object_or_404(
            Article.objects.select_related('category', 'author'), slug=slug)
        Article.objects.filter(pk=article.pk).update(views=F('views') + 1)
        article.views += 1
        related = (Article.objects.select_related('category')
                   .filter(category=article.category).exclude(pk=article.pk)[:3])
        return JsonResponse({
            'ok': True,
            'article': _article(article, detail=True),
            'related': [_article(a) for a in related],
            'site': _site_data(),
        })

    category_slug = request.GET.get('category', '')
    category_obj = None
    queryset = Article.objects.select_related('category').all()
    if category_slug:
        category_obj = get_object_or_404(Category, slug=category_slug)
        queryset = queryset.filter(category=category_obj)

    q = request.GET.get('q', '').strip()
    if q:
        queryset = queryset.filter(
            Q(title__icontains=q) | Q(summary__icontains=q)
            | Q(content__icontains=q) | Q(tags__icontains=q)
        )

    page = Paginator(queryset, PAGE_SIZE).get_page(request.GET.get('page'))
    return JsonResponse({
        'ok': True,
        'category': _category(category_obj) if category_obj else None,
        'q': q,
        'total': queryset.count(),
        'page': _page(page),
        'articles': [_article(a) for a in page],
        'site': _site_data(),
    })


@require_GET
def gallery(request):
    photos = Photo.objects.select_related('category').all()
    return JsonResponse({
        'ok': True,
        'total': photos.count(),
        'photos': [{
            'title': p.title,
            'image': p.image_url,
            'description': p.description,
            'category': p.category.name if p.category else '',
        } for p in photos],
        'site': _site_data(),
    })


@require_GET
def search(request):
    q = request.GET.get('q', '').strip()
    if q:
        queryset = Article.objects.select_related('category').filter(
            Q(title__icontains=q) | Q(summary__icontains=q)
            | Q(content__icontains=q) | Q(tags__icontains=q)
        )
    else:
        queryset = Article.objects.none()
    page = Paginator(queryset, PAGE_SIZE).get_page(request.GET.get('page'))
    return JsonResponse({
        'ok': True,
        'q': q,
        'total': queryset.count(),
        'page': _page(page),
        'articles': [_article(a) for a in page],
        'site': _site_data(),
    })


@require_GET
def about(request):
    return JsonResponse({'ok': True, 'site': _site_data()})


# ---------------------------------------------------------------- 认证

@ensure_csrf_cookie
@require_GET
def me(request):
    """当前登录状态；同时给前端下发 csrftoken。

    只认前台自己登录过的会话：从 /admin/ 登录不算，避免后台登录把前台带成已登录。
    """
    user = site_user(request)
    if user is None:
        return JsonResponse({'ok': True, 'authenticated': False})

    return JsonResponse({
        'ok': True,
        'authenticated': True,
        'user': {
            'username': user.username,
            'email': user.email or '',
            'date_joined': user.date_joined.strftime('%Y-%m-%d'),
        },
        'my_articles': [_article(a) for a in user.articles.select_related('category')[:10]],
    })


@require_POST
def login_api(request):
    if site_user(request) is not None:
        return JsonResponse({'ok': True, 'authenticated': True,
                             'user': {'username': request.user.username}})

    form = LoginForm(request, data=_payload(request))
    if form.is_valid():
        clear_code(request)
        user = form.get_user()
        auth_login(request, user)
        mark_site_login(request)
        if not form.cleaned_data.get('remember'):
            request.session.set_expiry(0)
        else:
            request.session.set_expiry(60 * 60 * 24 * 7)
        return JsonResponse({
            'ok': True,
            'authenticated': True,
            'message': '欢迎回来，%s！' % user.username,
            'user': {'username': user.username},
            'redirect': '%s/index.html' % FRONTEND,
        })

    # 失败换一张验证码，避免暴力复用旧图
    ensure_code(request, force=True)
    payload = {'ok': False, 'message': '登录失败，请检查填写内容。',
               'errors': _errors(form), 'captcha_ts': int(time.time())}
    return JsonResponse(payload, status=400)


@require_POST
def logout_api(request):
    if request.headers.get('X-Auth-Scope') == 'tab':
        authorization = request.headers.get('Authorization', '').split()
        if len(authorization) == 2 and authorization[0].lower() in ('token', 'bearer'):
            from backend_api.models import ApiToken
            ApiToken.objects.filter(key=authorization[1]).delete()
        return JsonResponse({'ok': True, 'authenticated': False, 'message': '你已安全退出。'})

    auth_logout(request)
    return JsonResponse({'ok': True, 'authenticated': False, 'message': '你已安全退出。'})


@require_POST
def password_change_api(request):
    """已登录用户在个人中心修改密码：校验当前密码 + 新密码规则。"""
    user = site_user(request)
    if user is None:
        return JsonResponse({'ok': False, 'message': '请先登录后再修改密码。'}, status=401)

    data = _payload(request)
    old_password = data.get('old_password') or ''
    password1 = data.get('password1') or ''
    password2 = data.get('password2') or ''

    errors = {}
    if not old_password:
        errors['old_password'] = ['请输入当前密码。']
    elif not user.check_password(old_password):
        errors['old_password'] = ['当前密码不正确。']

    pwd_message = _new_password_error(password1)
    if pwd_message:
        errors['password1'] = [pwd_message]
    elif password1 == old_password:
        errors['password1'] = ['新密码不能与当前密码相同。']

    if not password2:
        errors['password2'] = ['请再次输入新密码。']
    elif password1 and password1 != password2:
        errors['password2'] = ['两次输入的新密码不一致。']

    if errors:
        return JsonResponse({'ok': False, 'message': '请按提示修改。', 'errors': errors}, status=400)

    user.set_password(password1)
    user.save(update_fields=['password'])
    # 刷新当前会话里的认证哈希，避免改密后被自己的会话踢下线
    update_session_auth_hash(request, user)
    return JsonResponse({'ok': True, 'message': '密码已修改，下次登录请使用新密码。'})


@require_POST
def register_api(request):
    if site_user(request) is not None:
        return JsonResponse({'ok': False, 'message': '你已经登录了。'}, status=400)

    form = RegisterForm(request, data=_payload(request))
    if form.is_valid():
        user = form.save()
        clear_email_code(request)
        clear_code(request, REGISTER_SESSION_KEY)
        auth_login(request, user)
        mark_site_login(request)
        return JsonResponse({
            'ok': True,
            'authenticated': True,
            'message': '注册成功，欢迎加入！你的用户名是 %s。' % user.username,
            'user': {'username': user.username},
            'redirect': '%s/index.html' % FRONTEND,
        })

    ensure_code(request, key=REGISTER_SESSION_KEY, force=True)
    return _fail(form, '注册信息有误，请按提示修改。')


@require_POST
def register_code(request):
    return _send_email_code(request, purpose='register')


@require_POST
def password_reset_api(request):
    form = PasswordResetForm(request, data=_payload(request))
    if form.is_valid():
        form.save()
        clear_email_code(request, prefix='reset')
        clear_code(request, RESET_SESSION_KEY)
        return JsonResponse({
            'ok': True,
            'message': '密码已重置，请用新密码登录。',
            'redirect': '%s/login.html' % FRONTEND,
        })

    ensure_code(request, key=RESET_SESSION_KEY, force=True)
    return _fail(form, '重置失败，请按提示修改。')


@require_POST
def password_reset_code(request):
    return _send_email_code(request, purpose='reset')


def _send_email_code(request, purpose):
    """注册 / 重置共用的发码逻辑。"""
    prefix = 'reset' if purpose == 'reset' else 'register'
    email = (_payload(request).get('email') or '').strip().lower()

    if not email.isascii() or not ASCII_EMAIL_RE.match(email):
        return JsonResponse({'ok': False,
                             'message': '邮箱只能使用英文、数字和常见符号，请填写英文地址。'},
                            status=400)
    try:
        validate_email(email)
    except DjangoValidationError:
        return JsonResponse({'ok': False, 'message': '邮箱格式不正确，请检查后重试。'}, status=400)

    exists = User.objects.filter(email__iexact=email).exists()
    if purpose == 'register' and exists:
        return JsonResponse({'ok': False, 'message': '该邮箱已注册，可以直接登录。'}, status=400)
    if purpose == 'reset' and not exists:
        return JsonResponse({'ok': False, 'message': '该邮箱还没有注册，请检查拼写。'}, status=400)

    left = cooldown_left(request, prefix=prefix)
    if left:
        return JsonResponse({'ok': False, 'message': '请 %d 秒后再获取验证码。' % left,
                             'cooldown': left}, status=429)

    code = issue_email_code(request, email, prefix=prefix)
    if not send_email_code(email, code, purpose=purpose):
        clear_email_code(request, prefix=prefix)
        return JsonResponse({'ok': False, 'message': '验证码邮件发送失败，请稍后重试。'},
                            status=500)

    return JsonResponse({
        'ok': True,
        'message': '验证码已发送到 %s，%d 分钟内有效。' % (email, CODE_TTL // 60),
        'cooldown': COOLDOWN,
    })


# ---------------------------------------------------------------- 验证码

@require_GET
def captcha(request, kind='login'):
    kind = request.GET.get('kind') or kind
    key = CAPTCHA_KEYS.get(kind, SESSION_KEY)
    code = ensure_code(request, key=key, force=request.GET.get('refresh') == '1')
    response = HttpResponse(render_captcha(code), content_type='image/png')
    response['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
    response['Pragma'] = 'no-cache'
    response['Expires'] = '0'
    return response


@ensure_csrf_cookie
@require_GET
def csrf(request):
    from django.middleware.csrf import get_token
    return JsonResponse({'ok': True, 'csrfToken': get_token(request)})
