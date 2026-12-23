from django.conf import settings
from django.http import HttpResponse


class CorsMiddleware:
    """按白名单回显 CORS 来源；不在名单内的请求不下发跨域头。

    小程序请求不带 Origin，无需 CORS；此中间件主要服务 H5 浏览器跨域访问。
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def _allowed_origins(self):
        return set(getattr(settings, "CORS_ALLOWED_ORIGINS", []) or [])

    def __call__(self, request):
        origin = request.headers.get("Origin", "")
        allowed = bool(origin) and origin in self._allowed_origins()

        if request.method == "OPTIONS":
            response = HttpResponse(status=204)
        else:
            response = self.get_response(request)

        if allowed:
            response["Access-Control-Allow-Origin"] = origin
            response["Access-Control-Allow-Headers"] = (
                "Content-Type, Authorization, X-Auth-Scope"
            )
            response["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
            response["Vary"] = "Origin"
        return response
