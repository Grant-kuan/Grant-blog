"""
Django settings for blog project.

项目：匡·博客
生成方式：手工搭建（Django 6.1.3 / Python 3.13）
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# SECURITY WARNING: keep the secret key used in production secret!
SECRET_KEY = 'django-insecure-blog-demo-9k2#x7@q4t&z!w8^%m1p*l5v$c0r3h6u'

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = True

# 部署时把域名加进来，例如 ALLOWED_HOSTS = ['127.0.0.1', 'blog.example.com']
# ALLOWED_HOSTS = ['www.zxtselect.com', '120.55.12.171']
ALLOWED_HOSTS = []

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
]

MIDDLEWARE = [
    # 本机联调：frontend/ 挂在别的端口时放行 localhost/127.0.0.1 的跨源请求
    'home.cors.LoopbackCorsMiddleware',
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
            'NAME': os.environ.get('BLOG_DB_NAME', 'blog_home'),
            'USER': os.environ.get('BLOG_DB_USER', 'root'),
            'PASSWORD': os.environ.get('BLOG_DB_PASSWORD', 'qwe123'),
            'HOST': os.environ.get('BLOG_DB_HOST', '120.55.12.171'),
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

# 前后端分离后的纯前端目录（HTML/CSS/JS 无模板语法），由 /app/ 直接提供
FRONTEND_DIR = BASE_DIR / 'frontend'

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

# 邮件（注册 / 重置邮箱验证码）
# 默认走真实 SMTP（QQ 邮箱），验证码会真的发到用户邮箱；
# 本地离线调试想只在控制台打印、不发信：设环境变量 EMAIL_BACKEND=console。
SMTP_PARAMS = {
    'EMAIL_HOST': os.environ.get('EMAIL_HOST', 'smtp.qq.com'),
    'EMAIL_PORT': int(os.environ.get('EMAIL_PORT', '465')),
    'EMAIL_USE_SSL': os.environ.get('EMAIL_USE_SSL', '1') == '1',
    'EMAIL_HOST_USER': os.environ.get('EMAIL_HOST_USER', 'jkuanh@qq.com'),
    # QQ/163 填授权码，不是登录密码
    'EMAIL_HOST_PASSWORD': os.environ.get('EMAIL_HOST_PASSWORD', 'zjuevoifbusnbhce'),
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

# 未登录用户访问受保护页面时，Django 会带上 ?next= 参数
