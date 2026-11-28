#!/usr/bin/env bash
# 匡·博客 —— Linux 服务器一键部署 / 启动脚本
#
# 用法：
#   1. 把项目传到服务器（例如 /opt/blog）
#   2. 复制并填写环境变量：cp .env.example .env（见 DEPLOY.md）
#   3. 给脚本执行权限：chmod +x deploy.sh
#   4. 首次部署：./deploy.sh
#
# 脚本会：建虚拟环境 → 装依赖 → 生产配置自检 → 迁移数据库 → 收集静态文件 → 启动 Gunicorn。
# 常驻服务建议配合 systemd（单元文件见 DEPLOY.md），本脚本前台启动，便于看日志排查。

set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$APP_DIR"

# 可选：项目根目录下的 .env（KEY=VALUE，# 开头为注释）
if [[ -f .env ]]; then
    set -a
    # shellcheck disable=SC1091
    . ./.env
    set +a
fi

# 默认走生产配置；本地调试想切回开发配置可在 .env 里覆盖
export DJANGO_SETTINGS_MODULE="${DJANGO_SETTINGS_MODULE:-blog.production}"

PYTHON_BIN="${PYTHON:-python3}"
PORT="${PORT:-8000}"
WORKERS="${WORKERS:-3}"

echo "==> 项目目录：$APP_DIR"
echo "==> Django 配置：$DJANGO_SETTINGS_MODULE"

# 1. 虚拟环境
if [[ ! -d .venv ]]; then
    echo "==> 创建虚拟环境 .venv"
    "$PYTHON_BIN" -m venv .venv
fi
# shellcheck disable=SC1091
source .venv/bin/activate

# 2. 依赖
echo "==> 安装/更新依赖"
pip install --upgrade pip
pip install -r requirements.txt

# 3. 生产配置自检（只告警，不中断）
echo "==> Django 部署自检"
python manage.py check --deploy || true

# 4. 数据库迁移
echo "==> 执行数据库迁移"
python manage.py migrate --noinput

# 5. 收集静态文件（CSS/JS/图标）
echo "==> 收集静态文件到 STATIC_ROOT"
python manage.py collectstatic --noinput

# 6. 确保上传目录存在
mkdir -p media

echo "==> 启动 Gunicorn：127.0.0.1:$PORT（workers=$WORKERS）"
exec gunicorn blog.wsgi:application \
    --bind "127.0.0.1:$PORT" \
    --workers "$WORKERS" \
    --timeout 60 \
    --access-logfile - \
    --error-logfile -
