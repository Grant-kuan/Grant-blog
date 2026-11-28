"""本机联调用的极简 CORS：只放行 localhost / 127.0.0.1 的任意端口。

前后端分离后，常把 frontend/ 用 Live Server 之类挂在 5500 预览，页面在 5500、
接口在 8000，属于跨源请求，需要带上凭据并放行预检。生产环境请交给 Nginx，
不要把这个中间件带到线上。
"""
import re

from django.conf import settings
from django.http import HttpResponse

LOOPBACK_ORIGIN = re.compile(r'^http://(localhost|127\.0\.0\.1)(:\d+)?$')


class LoopbackCorsMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # 只在本机开发（DEBUG）时放行；线上请用 Nginx 同源反代
        if not settings.DEBUG:
            return self.get_response(request)

        origin = request.headers.get('Origin', '')
        allowed = bool(origin) and LOOPBACK_ORIGIN.match(origin) is not None

        if allowed and request.method == 'OPTIONS':
            response = HttpResponse(status=204)
        else:
            response = self.get_response(request)

        if allowed:
            response['Access-Control-Allow-Origin'] = origin
            response['Access-Control-Allow-Credentials'] = 'true'
            response['Vary'] = 'Origin'
            if request.method == 'OPTIONS':
                response['Access-Control-Allow-Methods'] = 'GET, POST, OPTIONS'
                response['Access-Control-Allow-Headers'] = 'Content-Type, X-CSRFToken, Accept'
                response['Access-Control-Max-Age'] = '600'
        return response
