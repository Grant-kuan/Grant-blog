"""生产环境配置。

用法：把 `DJANGO_SETTINGS_MODULE` 设为 `blog.production` 即可：

    export DJANGO_SETTINGS_MODULE=blog.production

敏感值全部从环境变量读取，不要把线上密钥、数据库密码、邮箱授权码写进代码仓库。
"""
import os

from .settings import *  # noqa: F401,F403

# 生产环境必须关闭调试；`check --deploy` 也会检查这一项。
DEBUG = False

# 线上必须提供独立密钥，可用以下命令生成：
#   python -c "import secrets; print(secrets.token_urlsafe(50))"
SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', os.environ.get('SECRET_KEY', '')).strip()
if not SECRET_KEY:
    raise RuntimeError('生产环境必须设置环境变量 SECRET_KEY（可用 secrets.token_urlsafe(50) 生成）')

# 逗号分隔，例如：blog.example.com,www.blog.example.com,127.0.0.1
ALLOWED_HOSTS = [
    host.strip() for host in os.environ.get('ALLOWED_HOSTS', '').split(',') if host.strip()
]
if not ALLOWED_HOSTS:
    raise RuntimeError('生产环境必须设置环境变量 ALLOWED_HOSTS（逗号分隔的域名/IP）')

# 反代到 Nginx 后，识别转发过来的 HTTPS 协议头
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

# 安全 Cookie：默认只在 HTTPS 下携带；纯 HTTP 内网测试可临时设 0 关闭。
SESSION_COOKIE_SECURE = os.environ.get('SESSION_COOKIE_SECURE', '1') == '1'
CSRF_COOKIE_SECURE = os.environ.get('CSRF_COOKIE_SECURE', '1') == '1'
SESSION_COOKIE_SAMESITE = os.environ.get('SESSION_COOKIE_SAMESITE', 'Lax')
CSRF_COOKIE_SAMESITE = os.environ.get('CSRF_COOKIE_SAMESITE', 'Lax')

# 受信来源（HTTPS 域名，不带末尾斜杠），逗号分隔
_csrf_origins = [
    origin.strip() for origin in os.environ.get('CSRF_TRUSTED_ORIGINS', '').split(',')
    if origin.strip()
]
if _csrf_origins:
    CSRF_TRUSTED_ORIGINS = _csrf_origins

# 静态文件统一收集到 STATIC_ROOT，由 Nginx 直接托管
STATIC_ROOT = BASE_DIR / 'static'  # noqa: F405

# 上传文件目录保持在项目内，由 Nginx 直接托管
MEDIA_ROOT = BASE_DIR / 'media'  # noqa: F405

# 数据库：沿用 settings.py 的环境变量命名，线上在 .env 里覆盖
# BLOG_DB_NAME / BLOG_DB_USER / BLOG_DB_PASSWORD / BLOG_DB_HOST / BLOG_DB_PORT

# 邮件：沿用 settings.py 的 SMTP 环境变量；不想真发信时设 EMAIL_BACKEND=console。
