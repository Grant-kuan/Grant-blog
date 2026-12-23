"""首页、栏目、图库、详情、搜索以及登录注册视图。"""
from django.contrib import messages
from django.contrib.auth import (
    get_user_model,
    login as auth_login,
    logout as auth_logout,
    update_session_auth_hash,
)
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.paginator import Paginator
from django.core.validators import validate_email
from django.db.models import F, Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .captcha import (
    REGISTER_SESSION_KEY,
    RESET_SESSION_KEY,
    SESSION_KEY,
    clear_code,
    ensure_code,
    render as render_captcha,
)
from .email_code import (
    CODE_TTL, COOLDOWN, clear as clear_email_code, cooldown_left,
    issue as issue_email_code, send_code as send_email_code,
)
from .forms import (
    ASCII_EMAIL_RE,
    LoginForm,
    PasswordChangeForm,
    PasswordResetForm,
    RegisterForm,
)
from .models import Article, CarouselImage, Category, Photo
from .site_auth import is_site_authed, mark_site_login

CAPTCHA_KEYS = {
    'login': SESSION_KEY,
    'register': REGISTER_SESSION_KEY,
    'reset': RESET_SESSION_KEY,
}

PAGE_SIZE = 6


def _paginate(request, queryset, per_page=PAGE_SIZE):
    paginator = Paginator(queryset, per_page)
    return paginator.get_page(request.GET.get('page'))


def index(request):
    """首页：后台上传多图轮播单元 + 最新文章列表 + 左右侧栏。"""
    articles = Article.objects.select_related('category').all()
    banners = CarouselImage.objects.filter(slide__is_active=True) \
        .select_related('slide').order_by('slide__order', 'slide__id', 'order', 'id')[:12]

    context = {
        'page_obj': _paginate(request, articles),
        'banners': banners,
        'total': articles.count(),
        'nav': 'index',
    }
    return render(request, 'home/index.html', context)


def article_detail(request, slug):
    article = get_object_or_404(
        Article.objects.select_related('category', 'author'), slug=slug
    )
    Article.objects.filter(pk=article.pk).update(views=F('views') + 1)
    article.views += 1

    related = (
        Article.objects.select_related('category')
        .filter(category=article.category)
        .exclude(pk=article.pk)[:3]
    )
    context = {
        'article': article,
        'related': related,
        'nav': 'index',
    }
    return render(request, 'home/article_detail.html', context)


def category(request, slug):
    """栏目页：新闻 / 文化 / 影像 / 生活 / 随笔 通用。"""
    cat = get_object_or_404(Category, slug=slug)
    articles = Article.objects.select_related('category').filter(category=cat)
    context = {
        'category_obj': cat,
        'page_obj': _paginate(request, articles),
        'total': articles.count(),
        'nav': cat.slug,
    }
    return render(request, 'home/category.html', context)


def gallery(request):
    """图片页：图库瀑布流 + 点击放大。"""
    photos = Photo.objects.select_related('category').all()
    context = {
        'photos': photos,
        'total': photos.count(),
        'nav': 'gallery',
    }
    return render(request, 'home/gallery.html', context)


def about(request):
    """简介页。"""
    return render(request, 'home/about.html', {'nav': 'about'})


def news(request):
    """新闻页（直接复用栏目页逻辑，固定 news 栏目）。"""
    return category(request, 'news')


def culture(request):
    """文化页（固定 culture 栏目）。"""
    return category(request, 'culture')


def search(request):
    """站内搜索：标题、摘要、正文、标签。"""
    q = request.GET.get('q', '').strip()
    results = Article.objects.none()
    if q:
        results = Article.objects.select_related('category').filter(
            Q(title__icontains=q)
            | Q(summary__icontains=q)
            | Q(content__icontains=q)
            | Q(tags__icontains=q)
        )
    context = {
        'q': q,
        'page_obj': _paginate(request, results),
        'total': results.count() if q else 0,
        'nav': '',
    }
    return render(request, 'home/search.html', context)


def login_view(request):
    """登录页（含 4 位数字验证码）。"""
    if is_site_authed(request):
        return redirect('home:index')

    next_url = request.GET.get('next') or request.POST.get('next') or ''
    if request.method == 'POST':
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            clear_code(request)
            user = form.get_user()
            auth_login(request, user)
            mark_site_login(request)
            if not form.cleaned_data.get('remember'):
                request.session.set_expiry(0)          # 关掉浏览器即失效
            else:
                request.session.set_expiry(60 * 60 * 24 * 7)
            messages.success(request, f'欢迎回来，{user.username}！')
            if next_url and url_has_allowed_host_and_scheme(
                next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
            ):
                return redirect(next_url)
            return redirect('home:index')
        # 提交失败就换一张验证码，避免旧图继续被使用
        ensure_code(request, force=True)
        messages.error(request, '登录失败，请检查填写内容。')
    else:
        form = LoginForm(request)
        ensure_code(request)

    return render(request, 'accounts/login.html', {'form': form, 'next': next_url, 'nav': ''})


def captcha_image(request, kind='login'):
    """输出验证码图片；带 ?refresh=1 时强制换一张。

    login / register / reset 各用独立的 session 键，互不干扰。
    """
    key = CAPTCHA_KEYS.get(kind, SESSION_KEY)
    code = ensure_code(request, key=key, force=request.GET.get('refresh') == '1')
    response = HttpResponse(render_captcha(code), content_type='image/png')
    response['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
    response['Pragma'] = 'no-cache'
    response['Expires'] = '0'
    return response


def register_view(request):
    """注册入口统一跳转到分离站静态注册页（/app/register.html）。

    博客 Web / H5 / App 三端共用这一个 Web 注册页；本站模板表单保留为兜底，
    不再作为对外注册入口。登录页维持不变。
    """
    if is_site_authed(request):
        return redirect('home:index')
    if request.method != 'POST':
        return redirect('/app/register.html')

    if request.method == 'POST':
        form = RegisterForm(request, request.POST)
        if form.is_valid():
            user = form.save()
            clear_email_code(request)
            clear_code(request, REGISTER_SESSION_KEY)
            auth_login(request, user)
            mark_site_login(request)
            messages.success(request, f'注册成功，欢迎加入！你的用户名是 {user.username}。')
            return redirect('home:index')
        # 注册失败也换一张字母+数字验证码
        ensure_code(request, key=REGISTER_SESSION_KEY, force=True)
        messages.error(request, '注册信息有误，请按提示修改。')
    else:
        form = RegisterForm(request)
        ensure_code(request, key=REGISTER_SESSION_KEY)

    return render(request, 'accounts/register.html', {'form': form, 'nav': ''})


@require_POST
def send_register_code(request):
    """给注册邮箱发验证码（AJAX 调用）。"""
    email = (request.POST.get('email') or '').strip().lower()
    if not email.isascii() or not ASCII_EMAIL_RE.match(email):
        return JsonResponse({
            'ok': False,
            'message': '邮箱只能使用英文、数字和常见符号，请填写英文地址。',
        }, status=400)
    try:
        validate_email(email)
    except DjangoValidationError:
        return JsonResponse({'ok': False, 'message': '邮箱格式不正确，请检查后重试。'}, status=400)

    if get_user_model().objects.filter(email__iexact=email).exists():
        return JsonResponse({'ok': False, 'message': '该邮箱已注册，可以直接登录。'}, status=400)

    left = cooldown_left(request)
    if left:
        return JsonResponse({
            'ok': False,
            'message': '请 %d 秒后再获取验证码。' % left,
            'cooldown': left,
        }, status=429)

    code = issue_email_code(request, email)
    if not send_email_code(email, code):
        clear_email_code(request)
        return JsonResponse({'ok': False, 'message': '验证码邮件发送失败，请稍后重试。'}, status=500)

    return JsonResponse({
        'ok': True,
        'message': '验证码已发送到 %s，%d 分钟内有效。' % (email, CODE_TTL // 60),
        'cooldown': COOLDOWN,
    })


def password_reset_view(request):
    """忘记密码页：邮箱验证码 + 新密码 + 字母+数字验证码。"""
    if request.method == 'POST':
        form = PasswordResetForm(request, request.POST)
        if form.is_valid():
            form.save()
            clear_email_code(request, prefix='reset')
            clear_code(request, RESET_SESSION_KEY)
            messages.success(request, '密码已重置，请用新密码登录。')
            return redirect('home:login')
        ensure_code(request, key=RESET_SESSION_KEY, force=True)
        messages.error(request, '重置失败，请按提示修改。')
    else:
        form = PasswordResetForm(request)
        ensure_code(request, key=RESET_SESSION_KEY)

    return render(request, 'accounts/password_reset.html', {'form': form, 'nav': ''})


@require_POST
def send_reset_code(request):
    """向已注册邮箱发送重置密码验证码（AJAX 调用）。"""
    email = (request.POST.get('email') or '').strip().lower()
    if not email.isascii() or not ASCII_EMAIL_RE.match(email):
        return JsonResponse({
            'ok': False,
            'message': '邮箱只能使用英文、数字和常见符号，请填写英文地址。',
        }, status=400)
    try:
        validate_email(email)
    except DjangoValidationError:
        return JsonResponse({'ok': False, 'message': '邮箱格式不正确，请检查后重试。'}, status=400)

    if not get_user_model().objects.filter(email__iexact=email).exists():
        return JsonResponse({'ok': False, 'message': '该邮箱还没有注册，请检查拼写。'}, status=400)

    left = cooldown_left(request, prefix='reset')
    if left:
        return JsonResponse({
            'ok': False,
            'message': '请 %d 秒后再获取验证码。' % left,
            'cooldown': left,
        }, status=429)

    code = issue_email_code(request, email, prefix='reset')
    if not send_email_code(email, code, purpose='reset'):
        clear_email_code(request, prefix='reset')
        return JsonResponse({'ok': False, 'message': '验证码邮件发送失败，请稍后重试。'}, status=500)

    return JsonResponse({
        'ok': True,
        'message': '验证码已发送到 %s，%d 分钟内有效。' % (email, CODE_TTL // 60),
        'cooldown': COOLDOWN,
    })


@require_POST
def logout_view(request):
    """退出登录（只接受 POST，防止被外部链接触发）。"""
    if is_site_authed(request):
        auth_logout(request)
        messages.success(request, '你已安全退出。')
    return redirect('home:index')


@login_required
def profile(request):
    """登录后的个人中心：资料 + 我的文章。"""
    return render(request, 'accounts/profile.html', {
        'my_articles': request.user.articles.all()[:10],
        'nav': '',
    })


@login_required
def password_change_view(request):
    """独立修改密码页：校验当前密码与新密码规则。"""
    if request.method == 'POST':
        form = PasswordChangeForm(request.user, data=request.POST)
        if form.is_valid():
            form.save()
            # 刷新会话认证哈希，改密后仍保持当前登录状态
            update_session_auth_hash(request, request.user)
            messages.success(request, '密码已修改，下次登录请使用新密码。')
            return redirect('home:profile')
        messages.error(request, '密码修改失败，请按提示检查。')
    else:
        form = PasswordChangeForm(request.user)

    return render(request, 'accounts/password_change.html', {
        'form': form,
        'nav': '',
    })
