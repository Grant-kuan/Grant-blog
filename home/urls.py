"""home 应用路由。"""
from django.conf.urls.static import static
from django.urls import path
from blog import settings
from . import api, views

app_name = 'home'

urlpatterns = [
    path('', views.index, name='index'),
    path('gallery/', views.gallery, name='gallery'),
    path('about/', views.about, name='about'),
    path('news/', views.news, name='news'),
    path('culture/', views.culture, name='culture'),
    path('category/<slug:slug>/', views.category, name='category'),
    path('article/<slug:slug>/', views.article_detail, name='article'),
    path('search/', views.search, name='search'),

    path('accounts/login/', views.login_view, name='login'),
    path('accounts/captcha/', views.captcha_image, {'kind': 'login'}, name='captcha'),
    path('accounts/captcha/register/', views.captcha_image, {'kind': 'register'},
         name='register_captcha'),
    path('accounts/captcha/reset/', views.captcha_image, {'kind': 'reset'},
         name='reset_captcha'),
    path('accounts/register/', views.register_view, name='register'),
    path('accounts/register/code/', views.send_register_code, name='register_code'),
    path('accounts/password-reset/', views.password_reset_view, name='password_reset'),
    path('accounts/password-reset/code/', views.send_reset_code, name='password_reset_code'),
    path('accounts/logout/', views.logout_view, name='logout'),
    path('accounts/profile/', views.profile, name='profile'),
    path('accounts/password-change/', views.password_change_view, name='password_change'),

    # ---- 前后端分离的 JSON API（前端在 /app/ 下）----
    path('api/site/', api.site, name='api_site'),
    path('api/home/', api.home, name='api_home'),
    path('api/articles/', api.articles, name='api_articles'),
    path('api/articles/<slug:slug>/', api.articles, name='api_article'),
    path('api/gallery/', api.gallery, name='api_gallery'),
    path('api/about/', api.about, name='api_about'),
    path('api/search/', api.search, name='api_search'),
    path('api/me/', api.me, name='api_me'),
    path('api/auth/login/', api.login_api, name='api_login'),
    path('api/auth/logout/', api.logout_api, name='api_logout'),
    path('api/auth/password-change/', api.password_change_api, name='api_password_change'),
    path('api/auth/register/', api.register_api, name='api_register'),
    path('api/auth/register/code/', api.register_code, name='api_register_code'),
    path('api/auth/password-reset/', api.password_reset_api, name='api_password_reset'),
    path('api/auth/password-reset/code/', api.password_reset_code,
         name='api_password_reset_code'),
    path('api/captcha/', api.captcha, {'kind': 'login'}, name='api_captcha'),
    path('api/captcha/<str:kind>/', api.captcha, name='api_captcha_kind'),
    path('api/csrf/', api.csrf, name='api_csrf'),
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
