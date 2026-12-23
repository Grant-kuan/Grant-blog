"""
Django settings for Grant-blog 合并后端。

统一工程：博客 home/mall + 记账本 backend_api，共用同一 MySQL 库与默认 auth_user。
生成方式：手工搭建（Django 5.2 / Python 3.13）
"""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# 读取工程根目录 .env（本地开发注入；生产可不提供）
load_dotenv(BASE_DIR / '.env')

# SECURITY WARNING: keep the secret key used in production secret!
# 从环境变量读取；本地离线调试可用 python -c "import secrets; print(secrets.token_urlsafe(50))" 临时生成
SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', '') or 'local-development-key-change-before-deploy'

# SECURITY WARNING: don't run with debug turned on in production!
# 本地调试可设环境变量 DEBUG=1 开启；生产环境务必为 0/False
DEBUG = os.environ.get('DEBUG', '0') == '1'

# 部署时把域名加进来，例如 ALLOWED_HOSTS = ['127.0.0.1', 'blog.example.com']
# 线上域名/IP 建议经环境变量 ALLOWED_HOSTS 注入，不在代码中写死
ALLOWED_HOSTS = [h.strip() for h in os.environ.get('ALLOWED_HOSTS', '127.0.0.1,localhost').split(',') if h.strip()]

# 本机调试地址：debug 上下文处理器据此开启，本地导航互通按钮仅在调试态显示
INTERNAL_IPS = ['127.0.0.1', 'localhost']

# Application definition
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'home',
    'mall',
    'backend_api',
]

MIDDLEWARE = [
    # 本机联调：frontend/ 挂在别的端口时放行 localhost/127.0.0.1 的跨源请求
    'home.cors.LoopbackCorsMiddleware',
    # 记账本 H5 跨域白名单（按白名单回显 CORS 头）
    'backend_api.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'home.session_split.SplitSessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'blog.urls'

# SplitSessionMiddleware 就是标准 SessionMiddleware 的替换实现（后台/前台分 cookie），
# 这里关掉 admin.E410 对原始类名的硬性检查。
SILENCED_SYSTEM_CHECKS = ['admin.E410']

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [os.path.join(BASE_DIR, 'templates')],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'home.context_processors.sidebar',
            ],
        },
    },
]

WSGI_APPLICATION = 'blog.wsgi.application'

# Database
# 默认连接远程 MySQL；本地想临时用 SQLite 时，设环境变量 BLOG_DB=sqlite 即可。
if os.environ.get('BLOG_DB', 'mysql') == 'sqlite':
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.mysql',
            'NAME': os.environ.get('BLOG_DB_NAME', 'grant_blog'),
            'USER': os.environ.get('BLOG_DB_USER', 'root'),
            'PASSWORD': os.environ.get('BLOG_DB_PASSWORD', ''),
            'HOST': os.environ.get('BLOG_DB_HOST', '127.0.0.1'),
            'PORT': os.environ.get('BLOG_DB_PORT', '3306'),
            'OPTIONS': {
                'charset': 'utf8mb4',
                'init_command': "SET sql_mode='STRICT_TRANS_TABLES'",
            },
            'CONN_MAX_AGE': 60,
        }
    }

# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
     'OPTIONS': {'min_length': 8}},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# Internationalization
LANGUAGE_CODE = 'zh-hans'
TIME_ZONE = 'Asia/Shanghai'
USE_I18N = True
USE_TZ = True

# Static files (CSS, JavaScript, Images)
STATIC_URL = '/static/'
STATICFILES_DIRS = []  # 全部静态资源放在 home/static/ 下，由 app 目录自动发现
STATIC_ROOT = BASE_DIR / 'static'

# 前后端分离后的纯前端目录（CSS/JS/图片无模板语法），静态资源由 /assets/ 提供
FRONTEND_DIR = BASE_DIR / 'frontend'

# 记账本 H5 打包产物内部资源目录（打包时按根绝对路径引用 /assets/、/static/）
LEDGER_H5_DIR = BASE_DIR / 'ledger_assets'
# 旧版产物曾把图标放在 /ledger-static/；保留该目录托管，避免历史入口 404
LEDGER_STATIC_DIR = LEDGER_H5_DIR / 'ledger-static'

# 本机预览 frontend/ 时常见的端口；跨端口 POST 需要 Origin 在受信列表里
_DEV_PORTS = sorted({3000, 4173, 5173, 5500, 8080} | set(range(8000, 8021)))
CSRF_TRUSTED_ORIGINS = [
    'http://%s:%d' % (host, port)
    for host in ('localhost', '127.0.0.1')
    for port in _DEV_PORTS
]

# 用户上传目录（文章封面、图库原图都可以放这里）
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

# 登录相关跳转
LOGIN_URL = '/accounts/login/'
LOGIN_REDIRECT_URL = '/'
LOGOUT_REDIRECT_URL = '/'

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# ---- 记账本（backend_api）配置 ----
# 登录态有效期（天）：Bearer Token 滑动续期；过期后前端按 401 清除本地凭据。
try:
    SESSION_TTL_DAYS = int(os.environ.get('SESSION_TTL_DAYS', '3'))
except ValueError:
    SESSION_TTL_DAYS = 3
SESSION_TTL_DAYS = max(SESSION_TTL_DAYS, 1)

# 微信小程序登录（jscode2session）；未配置时微信登录接口返回配置错误，不影响手机号/密码登录。
WECHAT_APPID = os.environ.get('WECHAT_APPID', '').strip()
WECHAT_APPSECRET = os.environ.get('WECHAT_APPSECRET', '').strip()

# 记账本 H5 跨域白名单（逗号分隔，协议+域名，不带路径）；小程序请求不带 Origin，无需此项。
CORS_ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get('CORS_ALLOWED_ORIGINS', 'http://127.0.0.1:5173,http://localhost:5173').split(',')
    if origin.strip()
]

# 记账本前端地址（根路径跳转用）
FRONTEND_URL = os.environ.get('FRONTEND_URL', '').strip()
FRONTEND_PORT = os.environ.get('FRONTEND_PORT', '5173')


# 邮件（注册 / 重置邮箱验证码）
# 默认走真实 SMTP（QQ 邮箱），验证码会真的发到用户邮箱；
# 本地离线调试想只在控制台打印、不发信：设环境变量 EMAIL_BACKEND=console。
SMTP_PARAMS = {
    'EMAIL_HOST': os.environ.get('EMAIL_HOST', 'smtp.qq.com'),
    'EMAIL_PORT': int(os.environ.get('EMAIL_PORT', '465')),
    'EMAIL_USE_SSL': os.environ.get('EMAIL_USE_SSL', '1') == '1',
    'EMAIL_HOST_USER': os.environ.get('EMAIL_HOST_USER', ''),
    # QQ/163 填授权码，不是登录密码
    'EMAIL_HOST_PASSWORD': os.environ.get('EMAIL_HOST_PASSWORD', ''),
    'EMAIL_TIMEOUT': 10,
}
if os.environ.get('EMAIL_BACKEND', 'smtp') == 'console':
    EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'
    DEFAULT_FROM_EMAIL = os.environ.get(
        'DEFAULT_FROM_EMAIL', '匡·博客 <noreply@kuangblog.local>')
else:
    EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
    EMAIL_HOST = SMTP_PARAMS['EMAIL_HOST']
    EMAIL_PORT = SMTP_PARAMS['EMAIL_PORT']
    EMAIL_USE_SSL = SMTP_PARAMS['EMAIL_USE_SSL']
    EMAIL_HOST_USER = SMTP_PARAMS['EMAIL_HOST_USER']
    EMAIL_HOST_PASSWORD = SMTP_PARAMS['EMAIL_HOST_PASSWORD']
    EMAIL_TIMEOUT = SMTP_PARAMS['EMAIL_TIMEOUT']
    DEFAULT_FROM_EMAIL = os.environ.get(
        'DEFAULT_FROM_EMAIL', '匡·博客 <%s>' % EMAIL_HOST_USER)

# 接收顾客来信 / 客服回信的后台邮箱，默认与发信账号一致，可用环境变量覆盖
MAILBOX_RECEIVER = os.environ.get('MAILBOX_RECEIVER', SMTP_PARAMS['EMAIL_HOST_USER'])

# 未登录用户访问受保护页面时，Django 会带上 ?next= 参数

