"""Grant-blog 合并后端总路由。

- ``/`` 博客站点 + 博客 JSON 接口（home.urls）
- ``/mall/`` 商城 SPA 页面 + 商城 JSON 接口（mall.urls）
- ``/api/v1/`` 记账本 App / 小程序 / H5 接口（backend_api 视图）
- ``/app/`` 纯前端静态页面托管
"""
from django.conf import settings
from django.conf.urls.static import static
from django.http import HttpResponse
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve as serve_static

from backend_api import views as ledger_views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('home.urls')),

    # 商城 SPA 页面与 /mall/api/ 接口
    path('mall/', include('mall.urls')),

    # 记账本接口（App / 小程序 / H5），前缀 /api/v1/
    path('api/v1/health', ledger_views.health),
    re_path(r'^api/v1/app-version/?$', ledger_views.app_version),
    re_path(r'^api/v1/auth/register/?$', ledger_views.register),
    re_path(r'^api/v1/auth/login/?$', ledger_views.login),
    re_path(r'^api/v1/auth/captcha/?$', ledger_views.issue_login_captcha),
    re_path(r'^api/v1/auth/captcha/(?P<challenge_id>[^/]+)/image/?$',
            ledger_views.login_captcha_image),
    re_path(r'^api/v1/auth/wechat/login/?$', ledger_views.wechat_login),
    re_path(r'^api/v1/admin/overview/?$', ledger_views.admin_overview),
    re_path(r'^api/v1/admin/users/?$', ledger_views.admin_users),
    re_path(r'^api/v1/admin/users/(?P<user_id>[^/]+)/?$', ledger_views.admin_user_item),
    re_path(r'^api/v1/admin/primary/?$', ledger_views.admin_primary),
    re_path(r'^api/v1/admin/frontend-users/?$', ledger_views.admin_frontend_users),
    re_path(
        r'^api/v1/admin/frontend-users/(?P<user_id>[^/]+)/?$',
        ledger_views.admin_frontend_user_item,
    ),
    re_path(
        r'^api/v1/admin/snapshots/(?P<user_id>[^/]+)/?$',
        ledger_views.admin_snapshot_item,
    ),
    re_path(r'^api/v1/finance/sync/?$', ledger_views.finance_sync),
    # 统一用户中心：跨端资料聚合 + 邮箱/手机绑定（Token 或站点会话均可）
    re_path(r'^api/v1/me/profile/?$', ledger_views.unified_profile),
    re_path(r'^api/v1/me/email-code/?$', ledger_views.send_bind_email_code),
    re_path(r'^api/v1/me/email/bind/?$', ledger_views.bind_email),
    re_path(r'^api/v1/me/phone/bind/?$', ledger_views.bind_phone),

    # 纯前端页面：frontend/ 目录直接对外，/app/index.html 即分离后的站点
    path('app/', serve_static,
         {'path': 'index.html', 'document_root': settings.FRONTEND_DIR}),
    re_path(r'^app/(?P<path>[\w\-./]+)$', serve_static,
            {'document_root': settings.FRONTEND_DIR}),

    # 记账本 H5 入口：/bill/；其打包产物内部资源由下面的 /assets/、/static/ 托管
    path('bill/', ledger_views.ledger_h5_entry),
    re_path(r'^assets/(?P<path>[\w\-./]+)$', serve_static,
            {'document_root': settings.LEDGER_H5_DIR / 'assets'}),
    re_path(r'^ledger-static/(?P<path>[\w\-./]+)$', serve_static,
            {'document_root': settings.LEDGER_STATIC_DIR}),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

admin.site.site_header = 'Grant-blog 管理后台'
admin.site.site_title = 'Grant-blog'
admin.site.index_title = '内容管理'
