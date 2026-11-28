"""blog 项目总路由。"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve as serve_static

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('home.urls')),

    # 纯前端页面：frontend/ 目录直接对外，/app/index.html 即分离后的站点
    path('app/', serve_static,
         {'path': 'index.html', 'document_root': settings.FRONTEND_DIR}),
    re_path(r'^app/(?P<path>[\w\-./]+)$', serve_static,
            {'document_root': settings.FRONTEND_DIR}),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

admin.site.site_header = '匡·博客 管理后台'
admin.site.site_title = '匡·博客'
admin.site.index_title = '内容管理'
