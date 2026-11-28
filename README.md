# 匡·博客（Django 版）

一个可以直接跑起来的个人博客：首页三栏布局（左侧栏 + 文章区 + 右侧栏）、顶部导航、底部页脚，
外加独立的登录页和注册页。所有页面都是手写 HTML + CSS + JS，不依赖任何前端框架或 CDN。

同一套内容提供两种前端：

- **模板版**：`/`、`/accounts/login/` … 由 Django 模板直接渲染（保留作为参考/后台自用）；
- **前后端分离版**：纯静态页面在 `/app/` 下（`frontend/` 目录，零模板语法），
  数据与认证全部走 `/api/` JSON 接口，登录态用 Session Cookie（浏览器自动携带），
  POST 需带 `X-CSRFToken`。两个入口共用同一个数据库与账号。

- Python 3.13 / Django 5.2.19（MySQL 8.0 只支持到 5.2 LTS，Django 6 要求 MySQL 8.4+）
- 数据库：远程 MySQL 8.0（库名 `blog_home`，已建表并灌入演示数据）；
  本地想用 SQLite 时设环境变量 `BLOG_DB=sqlite`
- 静态资源：`home/static/`（模板版）、`frontend/assets/`（分离版，样式复用同一份 CSS）

---

## 1. 快速开始

```bash
cd C:\Users\jkuan\kuang\blog
pip install -r requirements.txt      # Django / pymysql / Pillow
python manage.py migrate             # 建表（blog_home 已就绪，新环境才需要）
python manage.py seed_demo           # 灌入 5 个栏目 / 12 篇文章 / 9 张照片
python manage.py runserver 127.0.0.1:8000
```

打开 <http://127.0.0.1:8000/app/index.html>（前后端分离版）或 <http://127.0.0.1:8000/>（模板版）。

演示账号（后台与前台通用）：

| 账号 | 密码 | 权限 |
| --- | --- | --- |
| admin | admin123456 | 超级管理员，可进 `/admin/` |
| kuang | 无密码 | 演示文章的作者 |

> `seed_demo` 可重复执行；加 `--reset` 会先清空栏目、文章、照片再重建。

---

## 2. 页面与路由

| 页面 | URL | 视图 | 模板 |
| --- | --- | --- | --- |
| 首页 | `/` | `index` | `home/index.html` |
| 图片 | `/gallery/` | `gallery` | `home/gallery.html` |
| 简介 | `/about/` | `about` | `home/about.html` |
| 新闻 | `/news/` | `news` → `category('news')` | `home/category.html` |
| 文化 | `/culture/` | `culture` → `category('culture')` | `home/category.html` |
| 任意栏目 | `/category/<slug>/` | `category` | `home/category.html` |
| 文章详情 | `/article/<slug>/` | `article_detail` | `home/article_detail.html` |
| 站内搜索 | `/search/?q=关键词` | `search` | `home/search.html` |
| 登录 | `/accounts/login/` | `login_view` | `accounts/login.html` |
| 登录验证码图 | `/accounts/captcha/` | `captcha_image` | 动态 PNG（`?refresh=1` 换码） |
| 注册 | `/accounts/register/` | `register_view` | `accounts/register.html` |
| 注册验证码图 | `/accounts/captcha/register/` | `captcha_image`（`kind=register`） | 动态 PNG（`?refresh=1` 换码） |
| 发送注册邮箱码 | `/accounts/register/code/` | `send_register_code`（仅 POST） | JSON |
| 忘记密码 / 重置 | `/accounts/password-reset/` | `password_reset_view` | `accounts/password_reset.html` |
| 重置验证码图 | `/accounts/captcha/reset/` | `captcha_image`（`kind=reset`） | 动态 PNG（`?refresh=1` 换码） |
| 发送重置邮箱码 | `/accounts/password-reset/code/` | `send_reset_code`（仅 POST） | JSON |
| 个人中心 | `/accounts/profile/` | `profile`（需登录） | `accounts/profile.html` |
| 退出 | `/accounts/logout/` | `logout_view`（仅 POST） | — |
| 后台 | `/admin/` | Django Admin | — |

导航栏顺序固定为：**首页 · 图片 · 简介 · 新闻 · 文化**，右侧是 **登录 / 注册**；
登录后右侧变成「用户名 + 退出」。

### 图形验证码（登录数字 / 注册与重置字母+数字）与邮箱验证

**登录页**：4 位数字图形验证码，由 `home/captcha.py` 用 Pillow 生成 PNG（带干扰线和噪点）。

- 码存在 session（键 `login_captcha`），点击图片或「换一张」请求 `?refresh=1` 换码；
- 后端 `LoginForm.clean_captcha` 用 `hmac.compare_digest` 比对，登录成功立即作废；
- 提交失败会自动换一张，旧图不会继续有效。

**注册页**：

1. 4 位**字母+数字**图形验证码（去掉易混的 I、O、0、1），不区分大小写，用独立 session 键
   `register_captcha`，两个页面各开一个标签页也互不干扰；接口是 `/accounts/captcha/register/`。
   提交失败会自动换一张。
2. 6 位数字邮箱验证码，绑定当前填写的邮箱：
   - 「获取验证码」用 `fetch` 调 `POST /accounts/register/code/`，同一会话 **30 秒冷却**；
   - 验证码 **10 分钟有效**，最多试错 5 次，注册成功后作废；
   - 邮箱格式错误、邮箱已注册、冷却中都会返回中文提示，前端显示在输入框下方。
3. 邮箱必须是**英文（ASCII）地址**：后端 `clean_email` 与发码接口都会拒绝中文/全角字符，
   并要求域名带合法后缀（如 `name@example.com`）；前端失焦和提交时同样校验，提示「不能包含中文」。

**忘记密码 / 重置（登录页「忘记密码？」入口）**：

1. 登录页密码框右侧有「忘记密码？」链接，跳到 `/accounts/password-reset/`；
2. 页面要求填**注册邮箱** + 邮箱验证码（6 位，`prefix='reset'` 的独立 session 键
   `reset_email_code`，与注册的冷却、试错次数互不影响，邮件标题「【匡·博客】重置密码验证码」）
   + 新密码（8-32 位，需含字母和数字）+ 4 位字母+数字图形验证码（`reset_captcha`）；
3. 邮箱必须是已注册账号，未注册会直接提示；前端「获取验证码」同样 30 秒倒计时；
4. 重置成功调用 `set_password()` 写回数据库，两套验证码立即作废，跳回登录页用新密码登录。

**发信配置**：默认就是真实 SMTP（QQ 邮箱 `smtp.qq.com:465`，SSL），验证码会真的发到用户邮箱，
不用额外设环境变量也能收到信。已在本地实测：`send_mail` 返回 1，重置验证码接口返回 200。

- 主体邮箱与授权码在 `settings.py` 的 `SMTP_PARAMS` 里，**QQ 邮箱要填授权码，不是登录密码**；
  建议上线前改成环境变量注入，不要把授权码提交到仓库。
- 想换别的发信邮箱：设 `EMAIL_HOST` / `EMAIL_PORT` / `EMAIL_USE_SSL` / `EMAIL_HOST_USER` /
  `EMAIL_HOST_PASSWORD` / `DEFAULT_FROM_EMAIL` 即可，代码不用动。
- 本地离线、不想真的发信时，用 console 后端把验证码打印在 `runserver` 窗口：

```powershell
$env:EMAIL_BACKEND="console"
python manage.py runserver 127.0.0.1:8000
```

- 自检脚本（`check_pages.py` / `check_api.py`）内部会自动切到内存后端，不会往真实邮箱发信。

### 前后端分离版（`/app/` + `/api/`）

`frontend/` 是纯静态前端：页面里没有任何 `{{ }}` / `{% %}`，导航、文章、侧栏、分页、
图库灯箱、登录/注册/重置全部由 `assets/js/app.js` 通过 `fetch` 拉 JSON 后渲染。

| 前端页面 | 说明 |
| --- | --- |
| `/app/index.html` | 首页：推荐位 + 最新文章 + 左右侧栏 + 分页 |
| `/app/gallery.html` | 图库瀑布流 + 灯箱 |
| `/app/about.html` | 简介（文案在前端，统计数字来自 `/api/site/`） |
| `/app/news.html`、`/app/culture.html` | 固定栏目列表 |
| `/app/category.html?slug=news` | 任意栏目列表 |
| `/app/article.html?slug=...` | 文章详情 + 同类文章 |
| `/app/search.html?q=...` | 搜索结果 |
| `/app/login.html`、`/app/register.html`、`/app/password-reset.html` | 登录 / 注册 / 重置密码 |
| `/app/profile.html` | 个人中心（未登录跳登录页） |

| 接口 | 方法 | 说明 |
| --- | --- | --- |
| `/api/site/` | GET | 栏目、热门文章、标签云、统计；顺带下发 `csrftoken` |
| `/api/home/` | GET | 首页推荐位 + 文章分页（`?page=`） |
| `/api/articles/` | GET | 栏目列表（`?category=slug&page=`，带 `q` 也可搜） |
| `/api/articles/<slug>/` | GET | 文章详情，阅读量原子 +1，附同类文章 |
| `/api/gallery/` | GET | 图库照片 |
| `/api/search/?q=` | GET | 站内搜索 |
| `/api/about/` | GET | 简介页需要的统计数字 |
| `/api/me/` | GET | 当前登录态 + 我的文章（未登录返回 `authenticated: false`） |
| `/api/auth/login/` | POST | 用户名/邮箱 + 密码 + 数字验证码 + `remember` |
| `/api/auth/logout/` | POST | 退出 |
| `/api/auth/register/` | POST | 注册（邮箱码 + 字母数字码 + 协议） |
| `/api/auth/register/code/` | POST | 发注册邮箱验证码 |
| `/api/auth/password-reset/` | POST | 重置密码 |
| `/api/auth/password-reset/code/` | POST | 发重置邮箱验证码 |
| `/api/captcha/?kind=login\|register\|reset&refresh=1` | GET | 图形验证码 PNG |
| `/api/csrf/` | GET | 取 CSRF token（前端启动时调用） |

约定：成功返回 `{"ok": true, ...}`；校验失败返回 400 + `{"ok": false, "message": ..., "errors": {"字段": ["中文提示"]}}`；
发码冷却为 429；验证码图片禁止缓存。前端 `assets/js/api.js` 统一处理 CSRF 头、错误与字段提示。

> 静态页面由 `blog/urls.py` 里的 `django.views.static.serve` 指向 `FRONTEND_DIR`（即 `frontend/`），
> 仅适合本地/演示；正式部署请用 Nginx 直接把 `frontend/` 作为站点根目录，并把 `/api/` 反代到 Django。
> 完整上线步骤见 [`DEPLOY.md`](DEPLOY.md)：`deploy.sh` 一键部署、`blog/production.py` 生产配置、`.env.example` 环境变量模板。

### 登录态与访问地址（登录不上先看这里）

登录态就是一个 session cookie，**cookie 按主机名保存，端口不隔离**，所以：

- 推荐始终从 Django 这边访问：`http://127.0.0.1:8000/app/index.html`。
  不管是在模板版 `/accounts/login/` 登录，还是在 `/app/login.html` 登录，两边都认这份 cookie。
- **后台 `/admin/` 与前台完全隔离（双向）**：两边用不同的 session cookie——前台
  是默认的 `sessionid`，后台是 `adminsessionid`，由 `home/session_split.py` 按路径切换。
  在前台登录不会把 `/admin/` 带成已登录；在后台登录也不会让 `/app/` 或模板版显示已登录；
  后台退出不会把前台会话一起清掉，反之亦然。另外 `home/site_auth.py` 还留了一层
  `site_login` 标记做兜底：`/api/me/` 和页头只认前台自己登录过的会话。
- `localhost` 和 `127.0.0.1` 是两个不同的主机名，cookie 不互通。别在 `localhost` 登录、
  再去 `127.0.0.1` 的前端页面刷，浏览器不会带 cookie，页面自然显示「登录 / 注册」。
- 直接双击 `frontend/index.html`（`file://`）也不行，浏览器不会给这种页面发 cookie。
- 端口不同不影响 cookie：把 `frontend/` 用 Live Server 挂在 5500 也能登录，但要告诉页面后端在哪：
  `http://127.0.0.1:5500/index.html?api=http://127.0.0.1:8000`。
  地址会记进 localStorage，之后翻页不用重复带；想恢复正常同源模式，加 `?api=same`。
- 跨端口的 JSON 请求由 `home/cors.py` 的 `LoopbackCorsMiddleware` 放行（只放行
  `localhost` / `127.0.0.1`，且只在 `DEBUG=True` 时生效），CSRF 受信来源见 settings 里的
  `CSRF_TRUSTED_ORIGINS`；新增端口时把它补进列表即可。
- 接口单独在别的端口时，封面/图库的 `/static/`、`/media/` 路径由前端 `UI.asset()` 自动指回后端。

自查登录态：浏览器打开 `http://127.0.0.1:8000/api/me/`，返回 `authenticated: true` 就是已登录；
前端页面右上角应显示用户名和「退出」，而不是「登录 / 注册」。

---

## 3. 目录结构

```
blog/
├── manage.py
├── db.sqlite3                  # 仅供 BLOG_DB=sqlite 时使用（当前默认走 MySQL）
├── requirements.txt
├── blog/                       # 项目配置
│   ├── settings.py
│   ├── urls.py
│   ├── wsgi.py / asgi.py
├── home/                       # 唯一的业务 app
│   ├── models.py               # Category / Article / Photo
│   ├── views.py                # 模板版视图：首页、栏目、图库、详情、搜索、登录注册、重置
│   ├── api.py                  # 分离版的 JSON 接口（内容 + 认证 + 验证码）
│   ├── cors.py                 # 本机联调 CORS：放行 localhost/127.0.0.1 跨端口访问
│   ├── forms.py                # LoginForm / RegisterForm / PasswordResetForm（中文校验提示）
│   ├── captcha.py              # 图形验证码（登录 4 位数字 / 注册与重置 4 位字母+数字）
│   ├── email_code.py           # 邮箱验证码：register / reset 两套命名空间
│   ├── context_processors.py   # 全站侧栏数据（栏目/热门/标签/统计）
│   ├── admin.py                # 后台配置
│   ├── management/commands/seed_demo.py
│   ├── migrations/0001_initial.py
│   ├── templates/
│   │   ├── base.html           # 顶栏 + 消息 + 页脚 + 回到顶部
│   │   ├── home/
│   │   │   ├── index.html          # 首页（hero + 卡片列表 + 分页）
│   │   │   ├── article_detail.html # 文章详情（含相关文章）
│   │   │   ├── category.html       # 栏目/新闻/文化共用
│   │   │   ├── gallery.html        # 图库 + 灯箱
│   │   │   ├── about.html          # 简介
│   │   │   ├── search.html         # 搜索结果
│   │   │   ├── _sidebar_left.html  # 左侧栏
│   │   │   ├── _sidebar_right.html # 右侧栏
│   │   │   └── _pagination.html    # 分页
│   │   └── accounts/
│   │       ├── login.html
│   │       ├── register.html
│   │       ├── password_reset.html
│   │       └── profile.html
│   └── static/
│       ├── css/style.css       # 全站样式（设计变量 + 组件 + 响应式）
│       ├── js/main.js          # 导航/灯箱/表单校验/强度条/复制链接
│       └── img/                # 16 个 SVG 占位素材
├── frontend/                   # 前后端分离版（纯静态，无模板语法）
│   ├── index.html / gallery.html / about.html
│   ├── news.html / culture.html / category.html
│   ├── article.html / search.html / profile.html
│   ├── login.html / register.html / password-reset.html
│   └── assets/
│       ├── css/style.css       # 与模板版同源的设计系统
│       └── js/
│           ├── api.js          # fetch 封装：cookie + CSRF + 统一错误
│           ├── ui.js           # 公共壳、侧栏、卡片、分页
│           ├── auth.js         # 登录/注册/重置表单逻辑
│           └── app.js          # 按 data-page 路由并渲染
├── media/                      # covers / gallery 上传目录（预留）
└── tools/
    ├── make_placeholders.py    # 重新生成 SVG 占位图
    ├── check_pages.py          # 模板版自检（逐页/验证码/注册与重置邮箱码/静态/数据）
    └── check_api.py            # 分离版自检（静态页 + JSON 接口 + CSRF + 认证全链路）
```

---

## 4. 前后端各自做了什么

### 模板（HTML）
- `base.html` 统一承载顶栏、消息条、页脚、回到顶部按钮；子模板只填 `content`。
- 三个侧栏块拆成 `_sidebar_left.html` / `_sidebar_right.html`，首页、栏目、图库、搜索、详情共用。
- 登录、注册页用独立布局：左侧表单卡片 + 右侧深色说明面板（窄屏自动隐藏面板）。

### 样式（CSS）
- 一套 CSS 变量控制配色（米白纸感 + 墨绿主色 + 陶土橙点缀），无紫色系。
- 三栏走 `grid-template-columns: 218px 1fr 300px`；
  `<=1120px` 右侧栏改为整行三宫格；`<=940px` 左右侧栏依次下移；`<=860px` 顶栏折叠为汉堡菜单。
- 卡片、按钮、标签、分页、表单、灯箱、简介时间线等均为独立组件样式。
- 入场动画只用位移/缩放，**不以 `opacity: 0` 起始**，避免后台标签页或截图时内容整块不可见。

### 交互（JS，原生无依赖）
- 顶栏滚动加阴影；移动端菜单开合（点击外部 / Esc / 拉伸窗口自动收起）。
- 回到顶部按钮。
- 图库灯箱：点击/回车打开，Esc 或点遮罩关闭，关闭后焦点回到原图。
- 文章页「复制本文链接」（Clipboard API + `execCommand` 兜底，带 toast）。
- 订阅表单前端校验（演示用，不发请求）。
- 登录/注册：失焦校验、提交拦截、密码显隐、注册页密码强度条、表单错误定位。

---

## 5. 数据模型

| 模型 | 关键字段 |
| --- | --- |
| `Category` | `name` / `slug` / `intro` / `order`，`get_absolute_url()` 指向栏目页 |
| `Article` | `title` / `slug` / `category(FK)` / `summary` / `content` / `cover` / `tags` / `author(FK)` / `is_featured` / `views` / `created_at` |
| `Photo` | `title` / `image` / `description` / `category(FK)` / `order` |

- `cover` / `image` 存的是**相对 `static` 的路径**（如 `img/cover-1.svg`），
  这样占位图无需 Pillow 处理；换成真实上传可改成 `ImageField(upload_to='covers/')` 并把模板里的
  `{% static article.cover %}` 换成 `{{ article.cover.url }}`。
- 正文按空行分段，详情页用 `{{ article.content|linebreaks }}` 渲染（自动转义，安全）。
- 阅读量在访问详情页时用 `F('views') + 1` 原子递增。

---

## 6. 自检

```bash
python manage.py check
python tools/check_pages.py     # 模板版：141 项
python tools/check_api.py       # 分离版：92 项（静态页 + JSON 接口 + CSRF + 认证）
```

`check_pages.py` 会逐页请求 12 个模板 URL、校验导航/页脚文案、跑通登录（数字验证码 + 正确/错误密码）、
注册（字母+数字验证码 + 邮箱验证码 + 重名拒绝）与忘记密码（发码 / 冷却 / 错码 / 旧密码失效）流程，
确认 static 资源可解析、核对演示数据条数。

`check_api.py` 覆盖 13 个 `/app/` 静态页与资源、`/api/site|home|articles|gallery|search|about` 的字段与分页、
验证码写入 session、登录/退出/注册/重置全链路（含 400/404/429 分支），以及「无 CSRF token 的 POST 被 403、
带 token 通过」的安全断言。当前两套自检均 **全部通过**。自检时邮件走内存后端，不会真发信。

---

## 7. 常见改动

**数据库切换**：默认连远程 MySQL（`120.55.12.171:3306` / 库 `blog_home`）。
连接参数都可以用环境变量覆盖：`BLOG_DB_NAME`、`BLOG_DB_USER`、`BLOG_DB_PASSWORD`、
`BLOG_DB_HOST`、`BLOG_DB_PORT`。想临时改用本地 SQLite，启动前设 `BLOG_DB=sqlite` 即可。
驱动用 `pymysql`（`home/__init__.py` 里先补齐版本声明再注册成 MySQLdb，Django 5.2 才不会误判版本）。

**新增栏目**：后台「栏目」里加一条（slug 用英文），首页筛选条、左侧栏目导航、页脚会自动出现；
模板版 `/category/<slug>/`、分离版 `/app/category.html?slug=` 都立即可用。若想进主菜单，
改模板版 `base.html` 与分离版 `frontend/assets/js/ui.js` 的 `navLink` 列表。

**改分离版**：页面结构在 `frontend/*.html`，公共导航/页脚/侧栏在 `ui.js`，页面逻辑在 `app.js`，
接口返回字段改了要同步 `ui.js` / `app.js`；改完跑 `python tools/check_api.py`。

**换配色**：只改 `style.css` 顶部的 `:root` 变量（`--brand` / `--accent` / `--paper` / `--ink`）。

**换封面**：两种方式——① 后台文章编辑页「封面图片」直接上传（推荐，存 `media/covers/`）；
② 把图片放进 `home/static/img/`，在「封面路径」字段填 `img/xxx.jpg`。

**后台传图 / 图片格式**：文章封面与图库照片都支持 JPG / JPEG / PNG / GIF / WebP / BMP / SVG / AVIF，
上传后存到 `media/`，接口和模板统一返回 `/media/...` 地址；内置占位图仍是 `/static/img/...`。
`home/models.py` 的 `resolve_image_url()` 负责区分这两类地址，新增图片来源时改它一处即可。
图库照片的 `created_at` 现在可留空（默认当前时间），后台直接上传图片不用再手动填时间。

**后台密码框**：`/admin/` 添加用户、修改密码页面的密码输入框右侧有「显示 / 隐藏」按钮；
数据库里存的是密码哈希，不能反查明文，后台列表也不会、也不应该展示原始密码。

---

## 8. 已知边界

- 页脚订阅表单仍只是前端演示，不会真的发订阅邮件（注册验证码走的是另一套 `send_mail`）。
- 注册/重置邮箱验证默认走真实 SMTP（QQ 邮箱），验证码会真的发出；本地想离线调试再设
  `EMAIL_BACKEND=console`。授权码建议改由环境变量注入，避免泄露。
- 没有评论、点赞功能；忘记密码走 `/app/password-reset.html`（模板版 `/accounts/password-reset/`）。
- 搜索为 `icontains`（MySQL 上是 LIKE）简单匹配，数据量大时建议接全文检索。
- 分离版用 `django.views.static.serve` 托管 `frontend/`（依赖 DEBUG），仅限本地演示；
  生产应让 Nginx 直接托管 `frontend/`，`/api/` 反代到 Gunicorn，并开启 `SESSION_COOKIE_SECURE`、`CSRF_COOKIE_SECURE`。
- 账号枚举、重置后旧会话未强制失效等边界与模板版相同（见前文）。
