# 部署上线指南（Linux 生产环境）

本项目是 Django 5.2 + 纯静态前端（`frontend/`）。生产环境用 **Gunicorn** 跑 Django，
**Nginx** 负责静态文件、媒体文件和反向代理；后台 `/admin/` 与前台会话各自独立 cookie。

> 本地开发继续用 `python manage.py runserver`；本文只针对正式上线。

## 1. 服务器准备

- Linux（Ubuntu 22.04 / Debian 12 等），Python 3.11+
- MySQL 8.0，已建好库（默认库名 `blog_home`，字符集 `utf8mb4`）
- Nginx
- 域名已解析到服务器公网 IP；防火墙放行 80 / 443

## 2. 上传项目并配置环境变量

把项目放到 `/opt/blog`（路径可改，下面命令按这个路径写）：

```bash
cd /opt/blog
cp .env.example .env
```

编辑 `.env`，至少填这些：

| 变量 | 说明 |
| --- | --- |
| `SECRET_KEY` | 生产密钥，用 `python3 -c "import secrets; print(secrets.token_urlsafe(50))"` 生成 |
| `ALLOWED_HOSTS` | 域名/IP，逗号分隔，例如 `blog.example.com,127.0.0.1` |
| `CSRF_TRUSTED_ORIGINS` | 带协议的站点来源，例如 `https://blog.example.com` |
| `BLOG_DB_NAME / USER / PASSWORD / HOST / PORT` | MySQL 连接信息 |
| `EMAIL_HOST_USER / EMAIL_HOST_PASSWORD` | SMTP 发信账号和授权码（QQ 邮箱填授权码，不是登录密码） |
| `PORT / WORKERS` | Gunicorn 监听端口和进程数，默认 `8000 / 3` |

生产配置在 `blog/production.py`：`DEBUG=False`，密钥、域名、安全 Cookie 全部从环境变量读；
没填 `SECRET_KEY` 或 `ALLOWED_HOSTS` 会直接报错，避免误用开发配置上线。

## 3. 首次部署（脚本）

```bash
cd /opt/blog
chmod +x deploy.sh
./deploy.sh
```

脚本会依次完成：

1. 创建 `.venv` 虚拟环境并安装 `requirements.txt`（含 Gunicorn）
2. `manage.py check --deploy` 生产自检
3. `manage.py migrate --noinput` 数据库迁移
4. `manage.py collectstatic --noinput` 收集 CSS/JS/图标到 `static/`
5. 前台启动 Gunicorn（`127.0.0.1:8000`）

首次上线建议再建后台账号：

```bash
.venv/bin/python manage.py createsuperuser
```

> 演示账号 `admin / admin123456` 上线前请改密码或删除。

## 4. 用 systemd 常驻运行

脚本前台启动只适合排查；正式上线用 systemd 托管。新建
`/etc/systemd/system/blog.service`：

```ini
[Unit]
Description=Kuang Blog Django App
After=network.target mysql.service

[Service]
Type=simple
User=www-data
Group=www-data
WorkingDirectory=/opt/blog
EnvironmentFile=/opt/blog/.env
Environment=DJANGO_SETTINGS_MODULE=blog.production
ExecStart=/opt/blog/.venv/bin/gunicorn blog.wsgi:application \
    --bind 127.0.0.1:8000 --workers 3 --timeout 60
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

> 若 `www-data` 对 `/opt/blog/media`、`.venv` 没有读写权限，把属主改成部署用户，
> 或给 `media` 目录单独授权：`chown -R www-data:www-data /opt/blog/media`。

启用并启动：

```bash
systemctl daemon-reload
systemctl enable --now blog
systemctl status blog
journalctl -u blog -f
```

## 5. Nginx 反向代理

新建 `/etc/nginx/sites-available/blog`：

```nginx
server {
    listen 80;
    server_name blog.example.com;

    # Django 收集出来的静态文件
    location /static/ {
        alias /opt/blog/static/;
        expires 30d;
    }

    # 用户上传的封面、图库图片
    location /media/ {
        alias /opt/blog/media/;
    }

    # 分离版前端纯静态页面与资源（页面位于 /app/，资源位于 /app/assets/）
    location /app/ {
        alias /opt/blog/frontend/;
        index index.html;
        try_files $uri $uri/ /app/index.html;
        expires 7d;
    }

    # 其余请求交给 Gunicorn（含 /app/ 页面、/api/、/admin/）
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_redirect off;
        client_max_body_size 20m;
    }
}
```

启用站点并重载：

```bash
ln -s /etc/nginx/sites-available/blog /etc/nginx/sites-enabled/blog
nginx -t
systemctl reload nginx
```

- 文章封面、图库上传大小受 `client_max_body_size` 限制，默认 20m。
- `/app/` 页面当前由 Django 静态托管；访问量大时可让 Nginx 直接映射
  `frontend/` 目录，进一步减轻 Gunicorn 压力。

## 6. HTTPS

### 6.1 申请证书（Let's Encrypt / certbot）

Ubuntu/Debian 可直接装：

```bash
apt install certbot python3-certbot-nginx
certbot --nginx -d blog.example.com
```

Alibaba Cloud Linux / Anolis 等没有 EPEL、仓库里搜不到 certbot 时，
用独立虚拟环境 pip 安装（本次线上即采用这种方式）：

```bash
python3 -m venv /opt/certbot/.venv
/opt/certbot/.venv/bin/pip install -U pip
/opt/certbot/.venv/bin/pip install certbot certbot-nginx
ln -sf /opt/certbot/.venv/bin/certbot /usr/local/bin/certbot

certbot certonly --nginx -d www.blog.example.com \
  --non-interactive --agree-tos -m you@example.com --no-eff-email
```

证书默认存放在：

```text
/etc/letsencrypt/live/www.blog.example.com/fullchain.pem
/etc/letsencrypt/live/www.blog.example.com/privkey.pem
```

### 6.2 Nginx 443 配置

`/etc/nginx/conf.d/blog.conf`（RHEL/Alinux 系）拆成两个 server 块：
80 端口仅保留 ACME 验证路径，其余 301 跳转到 443；443 端口引用证书：

```nginx
server {
    listen 80;
    listen [::]:80;
    server_name www.blog.example.com;

    location /.well-known/acme-challenge/ {
        root /var/www/acme;
    }
    location / {
        return 301 https://$host$request_uri;
    }
}

server {
    listen 443 ssl;
    listen [::]:443 ssl;
    server_name www.blog.example.com;

    ssl_certificate     /etc/letsencrypt/live/www.blog.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/www.blog.example.com/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;

    # /static/、/media/、/app/、location / 反代到 127.0.0.1:8000，同第 5 节
}
```

改完执行 `nginx -t && systemctl reload nginx`；若 443 端口未出现，
`systemctl restart nginx` 重新打开监听 socket。

### 6.3 安全 Cookie 与来源

`.env` 里开启安全 Cookie，并把受信来源改为 HTTPS：

```ini
SESSION_COOKIE_SECURE=1
CSRF_COOKIE_SECURE=1
CSRF_TRUSTED_ORIGINS=https://www.blog.example.com
```

然后重启应用：

```bash
systemctl restart blog
```

### 6.4 自动续期

pip 安装的 certbot 不带自带 timer，需自建 systemd 单元。

`/etc/systemd/system/certbot-renew.service`：

```ini
[Unit]
Description=Renew Let's Encrypt certificates
After=network-online.target

[Service]
Type=oneshot
ExecStart=/usr/local/bin/certbot renew --quiet --deploy-hook "systemctl reload nginx"
```

`/etc/systemd/system/certbot-renew.timer`：

```ini
[Unit]
Description=Daily certbot renewal check

[Timer]
OnCalendar=*-*-* 03:17:00
OnCalendar=*-*-* 15:17:00
RandomizedDelaySec=3600
Persistent=true

[Install]
WantedBy=timers.target
```

启用：

```bash
systemctl daemon-reload
systemctl enable --now certbot-renew.timer
```

手动验证续期链路：`certbot renew --dry-run`。

## 7. 日常运维

```bash
# 拉取新代码后
cd /opt/blog
.venv/bin/pip install -r requirements.txt
.venv/bin/python manage.py migrate --noinput
.venv/bin/python manage.py collectstatic --noinput
systemctl restart blog

# 查看日志
journalctl -u blog -f
nginx -t && systemctl reload nginx

# 备份：数据库 + media 目录
mysqldump -h BLOG_DB_HOST -u BLOG_DB_USER -p blog_home > blog_home.sql
tar -czf media.tar.gz media/
```

## 8. 上线检查清单

- [ ] `.env` 没有使用仓库里的演示密钥、数据库密码、邮箱授权码
- [ ] `DEBUG=False`（生产配置已强制）
- [ ] `ALLOWED_HOSTS`、`CSRF_TRUSTED_ORIGINS` 与域名一致
- [ ] 数据库迁移完成，静态文件已收集到 `static/`
- [ ] 后台 `/admin/` 可登录，前台 `/app/index.html` 可打开
- [ ] 上传一张图片，确认 `/media/` 能正常访问
- [ ] 注册/重置验证码邮件能收到（或已切 `EMAIL_BACKEND=console` 调试）
- [ ] 演示账号已改密或删除
