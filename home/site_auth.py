"""前台登录态（模板版与分离版共用）。

Django admin 登录只会写 `_auth_user_id`；前台登录额外写 `site_login` 标记。
这样“后台登录”不会让前台页面显示成已登录，两套入口互不串号。
"""

SITE_LOGIN_KEY = 'site_login'


def _token_user(request):
    """Token 鉴权回退：App / H5 令牌用户在博客站点同样识别为已登录。

    函数内延迟导入 backend_api.views，避免模块级循环依赖。
    """
    from backend_api.views import get_api_user
    return get_api_user(request)


def site_user(request):
    """返回前台登录用户；标签页 API 只认 Token，其余请求兼容站点会话。"""
    if request.headers.get("X-Auth-Scope") == "tab":
        return _token_user(request)

    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated and request.session.get(SITE_LOGIN_KEY):
        return user
    return _token_user(request)


def mark_site_login(request):
    """前台登录成功后调用（在 auth_login 之后）。"""
    request.session[SITE_LOGIN_KEY] = True


def is_site_authed(request):
    return site_user(request) is not None
