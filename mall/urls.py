from django.contrib import admin
from django.urls import path, re_path
from django.conf import settings
from django.conf.urls.static import static
from django.views.static import serve as serve_static
from mall import views
from mall import payment_views
from mall import api

urlpatterns = [
    # path('mall/admin/', admin.site.urls),
    path('admin/stats/', views.admin_stats, name='admin_stats'),
    # SPA 前端页面：/mall/ 与 /mall/mall-*.html 直接托管 frontend/ 目录
    re_path(r'^(?P<path>mall-[\w-]+\.html)$', serve_static,
            {'document_root': settings.FRONTEND_DIR}),
    path('', serve_static, {'path': 'mall-shop.html', 'document_root': settings.FRONTEND_DIR}, name='shop'),

    path('pay/alipay/precreate/<str:order_no>/', payment_views.alipay_precreate, name='alipay_precreate'),
    path('pay/alipay/notify/', payment_views.alipay_notify, name='alipay_notify'),
    path('pay/alipay/query/<str:order_no>/', payment_views.alipay_query, name='alipay_query'),
    path('pay/change-method/<str:order_no>/', payment_views.change_pay_method, name='change_pay_method'),

    # ---- 前后端分离的 JSON API（/mall/api/...）----
    path('api/csrf/', api.csrf, name='api_csrf'),
    path('api/products/', api.products, name='api_products'),
    path('api/products/<int:pid>/', api.product_detail, name='api_product_detail'),
    path('api/products/<int:pid>/reviews/', api.review_create, name='api_review_create'),
    path('api/pay-methods/', api.pay_methods, name='api_pay_methods'),

    # 登录 / 注册 / 重置密码统一走博客账号：/accounts/login/、/accounts/register/
    path('api/me/', api.me, name='api_me'),
    path('api/auth/logout/', api.logout_api, name='api_logout'),
    path('api/auth/email-code/', api.email_code_api, name='api_email_code'),
    path('api/auth/password/change/', api.password_change, name='api_password_change'),
    path('api/profile/save/', api.profile_save, name='api_profile_save'),

    path('api/cart/', api.cart_list, name='api_cart'),
    path('api/cart/add/', api.cart_add, name='api_cart_add'),
    path('api/cart/update/', api.cart_update, name='api_cart_update'),
    path('api/cart/remove/', api.cart_remove, name='api_cart_remove'),

    path('api/addresses/', api.address_list, name='api_addresses'),
    path('api/addresses/save/', api.address_save, name='api_address_save'),
    path('api/addresses/<int:addr_id>/default/', api.address_set_default, name='api_address_default'),
    path('api/addresses/<int:addr_id>/delete/', api.address_delete, name='api_address_delete'),

    path('api/orders/', api.order_list, name='api_orders'),
    path('api/orders/create/', api.order_create, name='api_order_create'),
    path('api/orders/<str:order_no>/', api.order_detail, name='api_order_detail'),
    path('api/orders/<str:order_no>/confirm/', api.order_confirm, name='api_order_confirm'),
    path('api/orders/<str:order_no>/cancel/', api.order_cancel, name='api_order_cancel'),
    path('api/orders/<str:order_no>/repurchase/', api.order_repurchase, name='api_order_repurchase'),
    path('api/orders/<str:order_no>/delete/', api.order_delete, name='api_order_delete'),

    path('api/contact/', api.contact_list, name='api_contact'),
    path('api/contact/submit/', api.contact_submit, name='api_contact_submit'),
]

# 本地开发环境下直接提供上传的商品图片
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
