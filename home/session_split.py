"""前后台会话隔离：Django admin 与前台各用一个 session cookie。

- 前台（`/`、`/app/`、`/api/`）继续用默认的 `sessionid`；
- 后台（`/admin/`）单独用 `adminsessionid`。

这样在前台登录不会把后台带成已登录，在后台登录也不会影响前台；
两边退出互不影响。
"""
import time
from importlib import import_module

from django.conf import settings
from django.contrib.sessions.backends.base import UpdateError
from django.contrib.sessions.exceptions import SessionInterrupted
from django.utils.cache import patch_vary_headers
from django.utils.deprecation import MiddlewareMixin
from django.utils.http import http_date

ADMIN_SESSION_COOKIE_NAME = 'adminsessionid'


def cookie_name_for(request):
    """按请求路径决定本次读写哪个会话 cookie。"""
    if request.path.startswith('/admin/'):
        return ADMIN_SESSION_COOKIE_NAME
    return settings.SESSION_COOKIE_NAME


class SplitSessionMiddleware(MiddlewareMixin):
    """在标准 SessionMiddleware 基础上，按路径切换 cookie 名。"""

    def __init__(self, get_response):
        super().__init__(get_response)
        engine = import_module(settings.SESSION_ENGINE)
        self.SessionStore = engine.SessionStore

    def process_request(self, request):
        name = cookie_name_for(request)
        request.session_cookie_name = name
        request.session = self.SessionStore(request.COOKIES.get(name))

    def process_response(self, request, response):
        try:
            name = getattr(request, 'session_cookie_name', settings.SESSION_COOKIE_NAME)
            accessed = request.session.accessed
            modified = request.session.modified
            empty = request.session.is_empty()
        except AttributeError:
            return response

        if name in request.COOKIES and empty:
            response.delete_cookie(
                name,
                path=settings.SESSION_COOKIE_PATH,
                domain=settings.SESSION_COOKIE_DOMAIN,
                samesite=settings.SESSION_COOKIE_SAMESITE,
            )
            need_vary_cookie = True
        else:
            need_vary_cookie = accessed
            if (modified or settings.SESSION_SAVE_EVERY_REQUEST) and not empty:
                if request.session.get_expire_at_browser_close():
                    max_age = None
                    expires = None
                else:
                    max_age = request.session.get_expiry_age()
                    expires = http_date(time.time() + max_age)
                if response.status_code < 500:
                    try:
                        request.session.save()
                    except UpdateError:
                        raise SessionInterrupted(
                            "The request's session was deleted before the "
                            "request completed. The user may have logged "
                            "out in a concurrent request, for example."
                        )
                    response.set_cookie(
                        name,
                        request.session.session_key,
                        max_age=max_age,
                        expires=expires,
                        domain=settings.SESSION_COOKIE_DOMAIN,
                        path=settings.SESSION_COOKIE_PATH,
                        secure=settings.SESSION_COOKIE_SECURE or None,
                        httponly=settings.SESSION_COOKIE_HTTPONLY or None,
                        samesite=settings.SESSION_COOKIE_SAMESITE,
                    )
                    need_vary_cookie = True

        if need_vary_cookie:
            patch_vary_headers(response, ('Cookie',))
        return response
