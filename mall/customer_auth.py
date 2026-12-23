"""商城顾客鉴权：账号与登录态统一复用博客（home）的前台登录体系。

- 账号：auth_user（博客注册用户），商城不再单独维护用户名 / 密码；
- 登录态：博客前台会话（`_auth_user_id` + `site_login` 标记），后台 admin 登录不算；
- Customer 只是挂在 User 上的商城档案（手机号 / 头像），首次进入商城时自动创建。
"""
from functools import wraps

from django.contrib.auth import logout as auth_logout
from django.contrib.auth.models import User
from django.db.models import Q
from django.shortcuts import redirect

from home.site_auth import site_user

from .models import Customer

# 博客登录 / 注册页（Django 干净路由），商城不再提供独立登录页
LOGIN_URL = '/accounts/login/'
REGISTER_URL = '/accounts/register/'
RESET_URL = '/accounts/password-reset/'

# 同一请求内缓存顾客对象，避免装饰器、context processor、视图重复查库
_REQUEST_CACHE_ATTR = '_mall_customer'


def _login_url(base, next_url=''):
    if not next_url:
        return base
    sep = '&' if '?' in base else '?'
    return f'{base}{sep}next={next_url}'


def get_or_create_customer(user):
    """按博客账号取商城档案，不存在时自动建档。"""
    customer = Customer.objects.filter(user=user).first()
    if customer is None:
        customer = Customer.objects.create(user=user)
    return customer


def get_customer(request):
    """返回当前前台登录账号对应的商城顾客；未登录时返回 None（请求级缓存）。"""
    if hasattr(request, _REQUEST_CACHE_ATTR):
        return getattr(request, _REQUEST_CACHE_ATTR)

    user = site_user(request)
    customer = get_or_create_customer(user) if user is not None else None
    setattr(request, _REQUEST_CACHE_ATTR, customer)
    return customer


def login_customer(request, customer):
    """商城侧登记登录态：账号本身由博客登录接口写入 auth 会话，这里只做请求级缓存。"""
    setattr(request, _REQUEST_CACHE_ATTR, customer)


def logout_customer(request):
    """退出博客前台登录态（商城与博客共用同一会话）。"""
    auth_logout(request)
    setattr(request, _REQUEST_CACHE_ATTR, None)


def customer_required(view):
    """前端登录校验装饰器：未登录跳转到博客登录页，登录后回到当前页。"""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if get_customer(request) is None:
            next_url = request.get_full_path()
            return redirect(_login_url(LOGIN_URL, next_url))
        return view(request, *args, **kwargs)

    return wrapper


def is_backend_account(username):
    """该用户名是否属于后台管理账号（staff / 超管），商城前台一律拒绝。"""
    if not username:
        return False
    return User.objects.filter(
        Q(username=username) & (Q(is_staff=True) | Q(is_superuser=True))
    ).exists()
