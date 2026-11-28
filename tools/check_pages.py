"""页面自检脚本：逐页请求、登录注册流程、静态资源解析。

在 blog 项目根目录执行：
    python tools/check_pages.py
退出码 0 表示全部通过，1 表示有失败项。
"""
import os
import sys
import time

import django

# 从 tools/ 目录运行也能找到项目根
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
os.chdir(ROOT)

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'blog.settings')
django.setup()

from django.conf import settings  # noqa: E402
settings.ALLOWED_HOSTS = list(settings.ALLOWED_HOSTS) + ['testserver']
# 自检不真的发邮件，改用内存后端（邮件落在 mail.outbox 里方便断言）
settings.EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'

from django.contrib.auth import get_user_model  # noqa: E402
from django.contrib.staticfiles import finders  # noqa: E402
from django.core import mail  # noqa: E402
from django.test import Client  # noqa: E402

User = get_user_model()
failures = []
checks = 0


def check(name, condition, detail=''):
    global checks
    checks += 1
    if condition:
        print('  OK   ' + name)
    else:
        failures.append(name + ((' — ' + detail) if detail else ''))
        print('  FAIL ' + name + ((' — ' + detail) if detail else ''))


def main():
    client = Client()

    pages = [
        ('首页', '/', ['最新文章', '栏目导航', '热门阅读', '© 2026', 'data-carousel', 'carousel-slide']),
        ('图片', '/gallery/', ['图片', 'lightbox']),
        ('简介', '/about/', ['你好，我是匡', '时间线']),
        ('新闻', '/news/', ['新闻', '共 ']),
        ('文化', '/culture/', ['文化', '共 ']),
        ('栏目(影像)', '/category/image/', ['影像']),
        ('文章详情', '/article/morning-city-three-walks/', ['镜头里的城市', '标签', '同类文章']),
        ('搜索', '/search/?q=%E6%91%84%E5%BD%B1', ['搜索', '摄影']),
        ('登录页', '/accounts/login/', ['欢迎回来', 'csrfmiddlewaretoken', '记住我', '数字验证码', 'captchaImg', '忘记密码']),
        ('注册页', '/accounts/register/', ['创建账号', 'csrfmiddlewaretoken', '确认密码', '字母+数字验证码']),
        ('重置密码页', '/accounts/password-reset/', ['重置密码', '注册邮箱', '确认新密码', '字母+数字验证码', 'captchaImg']),
        ('未登录跳转', '/accounts/profile/', []),
    ]

    print('\n[1] 逐页渲染')
    for label, url, needles in pages:
        response = client.get(url)
        body = response.content.decode('utf-8', 'ignore')
        expect_status = 302 if url == '/accounts/profile/' else 200
        check(f'{label} {url} -> HTTP {expect_status}', response.status_code == expect_status,
              f'实际 {response.status_code}')
        for needle in needles:
            check(f'{label} 包含「{needle}」', needle in body)

    print('\n[2] 导航与页脚')
    home = client.get('/').content.decode('utf-8', 'ignore')
    for item in ['首页', '图片', '简介', '新闻', '文化', '登录', '注册']:
        check(f'导航包含「{item}」', item in home)
    for item in ['快速导航', '热门标签', '订阅更新', 'Powered by Django']:
        check(f'页脚包含「{item}」', item in home)

    print('\n[3] 登录验证码')
    client.get('/accounts/login/')
    code = client.session.get('login_captcha')
    check('登录页生成验证码并写入 session', bool(code) and len(code) == 4, str(code))

    response = client.get('/accounts/captcha/')
    check('验证码接口 HTTP 200', response.status_code == 200, f'实际 {response.status_code}')
    check('验证码是 PNG', response['Content-Type'] == 'image/png'
          and response.content.startswith(b'\x89PNG'), response['Content-Type'])
    check('验证码响应禁止缓存', 'no-store' in response.get('Cache-Control', ''))
    check('验证码图片有实际像素内容', len(response.content) > 1000, f'{len(response.content)} bytes')

    previous = code
    client.get('/accounts/captcha/?refresh=1')
    refreshed = client.session.get('login_captcha')
    check('刷新后验证码变化', bool(refreshed) and refreshed != previous,
          f'{previous} -> {refreshed}')

    print('\n[4] 登录流程')
    wrong = '0000' if refreshed != '0000' else '1111'
    response = client.post('/accounts/login/', {
        'username': 'admin', 'password': 'admin123456', 'captcha': wrong, 'remember': 'on',
    })
    check('错误验证码不能登录', '_auth_user_id' not in client.session)
    check('页面提示验证码不正确', '验证码不正确' in response.content.decode('utf-8', 'ignore'))

    fresh = client.session.get('login_captcha')
    check('失败后自动换新验证码', bool(fresh) and fresh != refreshed, str(fresh))

    response = client.post('/accounts/login/', {
        'username': 'admin', 'password': 'admin123456', 'captcha': fresh, 'remember': 'on',
    })
    check('正确验证码 + 正确密码 -> 302', response.status_code == 302, f'实际 {response.status_code}')
    check('登录后 session 有 auth id', '_auth_user_id' in client.session)
    check('登录成功后验证码作废', 'login_captcha' not in client.session)

    response = client.get('/accounts/profile/')
    profile_html = response.content.decode('utf-8', 'ignore')
    check('登录后访问个人中心 -> 200', response.status_code == 200, f'实际 {response.status_code}')
    check('个人中心含修改密码入口', '修改密码' in profile_html)
    check('个人中心不再内嵌改密表单', 'passwordChangeForm' not in profile_html)

    response = client.get('/accounts/password-change/')
    password_html = response.content.decode('utf-8', 'ignore')
    check('独立改密页 -> 200', response.status_code == 200, f'实际 {response.status_code}')
    check('独立改密页含表单', 'id="passwordChangeForm"' in password_html)
    check('独立改密页含当前密码', '当前密码' in password_html)
    check('独立改密页含确认新密码', '确认新密码' in password_html)

    client.post('/accounts/logout/')
    check('退出登录 -> session 清空', '_auth_user_id' not in client.session)

    client.get('/accounts/login/')
    code = client.session.get('login_captcha')
    response = client.post('/accounts/login/', {
        'username': 'admin', 'password': 'wrong-pass', 'captcha': code,
    })
    check('错误密码不通过', '_auth_user_id' not in client.session)
    check('错误密码页面有提示', '用户名或密码不正确' in response.content.decode('utf-8', 'ignore'))

    print('\n[5] 注册流程（邮箱验证码 + 字母+数字验证码）')
    username = 'tester%d' % int(time.time())
    email = username + '@example.com'

    response = client.get('/accounts/register/')
    page = response.content.decode('utf-8', 'ignore')
    check('注册页含字母+数字验证码字段', '字母+数字验证码' in page and 'captchaImg' in page)
    check('注册页提示邮箱需为英文', '仅支持英文' in page)
    check('注册页验证码图片指向注册接口', '/accounts/captcha/register/' in page)

    register_captcha = client.session.get('register_captcha')
    allowed = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
    check('注册页生成 4 位字母+数字验证码',
          bool(register_captcha) and len(register_captcha) == 4
          and all(ch in allowed for ch in register_captcha), str(register_captcha))

    login_code = client.session.get('login_captcha')
    client.get('/accounts/captcha/register/?refresh=1')
    check('注册验证码可刷新', client.session.get('register_captcha') != register_captcha)
    check('刷新注册验证码不影响登录验证码',
          client.session.get('login_captcha') == login_code)
    register_captcha = client.session.get('register_captcha')

    response = client.get('/accounts/captcha/register/')
    check('注册验证码接口返回 PNG', response.status_code == 200
          and response['Content-Type'] == 'image/png'
          and response.content.startswith(b'\x89PNG'))

    response = client.post('/accounts/register/code/', {'email': '中文邮箱@example.com'})
    check('中文邮箱获取验证码被拒 -> 400', response.status_code == 400,
          f'实际 {response.status_code}')

    response = client.post('/accounts/register/code/', {'email': 'not-an-email'})
    check('邮箱格式错误不发码 -> 400', response.status_code == 400, f'实际 {response.status_code}')

    existing_email = User.objects.exclude(email='').values_list('email', flat=True).first()
    if existing_email:
        response = client.post('/accounts/register/code/', {'email': existing_email})
        check('已注册邮箱不发码 -> 400', response.status_code == 400, f'实际 {response.status_code}')

    if hasattr(mail, 'outbox'):
        mail.outbox.clear()
    response = client.post('/accounts/register/code/', {'email': email})
    check('给新邮箱发码 -> 200', response.status_code == 200, f'实际 {response.status_code}')
    payload = response.json()
    check('接口返回成功标记', payload.get('ok') is True, str(payload))
    code = client.session.get('register_email_code')
    check('session 生成 6 位验证码', bool(code) and len(code) == 6, str(code))
    check('邮箱验证码是纯数字', bool(code) and code.isdigit(), str(code))
    check('验证码出现在邮件正文',
          bool(mail.outbox) and code in mail.outbox[-1].body,
          str(len(mail.outbox)))

    response = client.post('/accounts/register/code/', {'email': email})
    check('60 秒内重复获取被限流 -> 429', response.status_code == 429, f'实际 {response.status_code}')

    # 模拟前端 fetch：带 X-CSRFToken 头（真实浏览器会这样发）
    csrf_client = Client(enforce_csrf_checks=True)
    csrf_client.get('/accounts/register/')
    csrf_cookie = csrf_client.cookies.get('csrftoken')
    csrf_email = 'csrf%d@example.com' % int(time.time())
    response = csrf_client.post(
        '/accounts/register/code/',
        {'email': csrf_email},
        HTTP_X_CSRFTOKEN=csrf_cookie.value if csrf_cookie else '',
        HTTP_X_REQUESTED_WITH='XMLHttpRequest',
    )
    check('带 CSRF 头的前端请求可发码 -> 200', response.status_code == 200,
          f'实际 {response.status_code}')

    base_form = {
        'username': username,
        'email': email,
        'password1': 'abc12345',
        'password2': 'abc12345',
        'agree': 'on',
    }

    captcha = client.session.get('register_captcha')
    response = client.post('/accounts/register/', dict(base_form))
    check('缺验证码注册失败', not User.objects.filter(username=username).exists())
    page = response.content.decode('utf-8', 'ignore')
    check('页面提示请输入邮箱验证码', '请输入邮箱验证码' in page)
    check('页面提示请输入字母+数字验证码', '请输入字母+数字验证码' in page)

    captcha = client.session.get('register_captcha')
    bad_captcha = 'AAAA' if captcha != 'AAAA' else 'BBBB'
    response = client.post('/accounts/register/', dict(base_form, captcha=bad_captcha))
    check('错误字母+数字验证码注册失败', not User.objects.filter(username=username).exists())
    check('页面提示验证码不正确',
          '验证码不正确' in response.content.decode('utf-8', 'ignore'))

    captcha = client.session.get('register_captcha')
    wrong = '000000' if code != '000000' else '111111'
    response = client.post('/accounts/register/', dict(base_form, email_code=wrong, captcha=captcha))
    check('错误邮箱验证码注册失败', not User.objects.filter(username=username).exists())
    check('页面提示验证码不正确', '验证码不正确' in response.content.decode('utf-8', 'ignore'))

    captcha = client.session.get('register_captcha')
    response = client.post('/accounts/register/', dict(base_form, email_code=code, captcha=captcha))
    check('正确验证码注册成功 -> 302', response.status_code == 302, f'实际 {response.status_code}')
    check('数据库里有新用户', User.objects.filter(username=username).exists())
    check('注册后自动登录', '_auth_user_id' in client.session)
    check('注册成功后邮箱验证码作废', 'register_email_code' not in client.session)
    check('注册成功后字母+数字验证码作废', 'register_captcha' not in client.session)

    other = Client()
    other_email = 'other%d@example.com' % int(time.time())
    other.get('/accounts/register/')
    other.post('/accounts/register/code/', {'email': other_email})
    other_code = other.session.get('register_email_code')
    other_captcha = other.session.get('register_captcha')
    response = other.post('/accounts/register/', {
        'username': username,
        'email': other_email,
        'email_code': other_code,
        'captcha': other_captcha,
        'password1': 'abc12345',
        'password2': 'abc12345',
        'agree': 'on',
    })
    check('重名注册被拒绝', User.objects.filter(username=username).count() == 1)
    check('重名页面有提示', '已经被占用' in response.content.decode('utf-8', 'ignore'))

    User.objects.filter(username=username).delete()

    print('\n[6] 忘记密码 / 重置密码流程')
    reset_name = 'reset%d' % int(time.time())
    reset_email = reset_name + '@example.com'
    reset_user = User.objects.create_user(username=reset_name, email=reset_email, password='abc12345')

    response = client.get('/accounts/password-reset/')
    page = response.content.decode('utf-8', 'ignore')
    check('重置页含注册邮箱字段', '注册邮箱' in page and 'id_email' in page)
    check('重置页验证码图片指向重置接口', '/accounts/captcha/reset/' in page)
    check('重置页提示邮箱需为英文', '仅支持英文' in page)

    reset_captcha = client.session.get('reset_captcha')
    check('重置页生成 4 位字母+数字验证码',
          bool(reset_captcha) and len(reset_captcha) == 4
          and all(ch in allowed for ch in reset_captcha), str(reset_captcha))

    login_code_before = client.session.get('login_captcha')
    client.get('/accounts/captcha/reset/?refresh=1')
    check('重置验证码可刷新', client.session.get('reset_captcha') != reset_captcha)
    check('刷新重置验证码不影响登录验证码',
          client.session.get('login_captcha') == login_code_before)
    reset_captcha = client.session.get('reset_captcha')

    response = client.get('/accounts/captcha/reset/')
    check('重置验证码接口返回 PNG', response.status_code == 200
          and response['Content-Type'] == 'image/png'
          and response.content.startswith(b'\x89PNG'))

    response = client.post('/accounts/password-reset/code/', {'email': '中文邮箱@example.com'})
    check('重置：中文邮箱被拒 -> 400', response.status_code == 400, f'实际 {response.status_code}')

    response = client.post('/accounts/password-reset/code/', {'email': 'nobody-never@example.com'})
    check('重置：未注册邮箱不发码 -> 400', response.status_code == 400, f'实际 {response.status_code}')
    payload = response.json()
    check('重置：未注册邮箱给出提示', '还没有注册' in (payload.get('message') or ''), str(payload))

    if hasattr(mail, 'outbox'):
        mail.outbox.clear()
    response = client.post('/accounts/password-reset/code/', {'email': reset_email})
    check('重置：给已注册邮箱发码 -> 200', response.status_code == 200, f'实际 {response.status_code}')
    reset_code = client.session.get('reset_email_code')
    check('重置：session 生成 6 位验证码', bool(reset_code) and len(reset_code) == 6, str(reset_code))
    check('重置：验证码是纯数字', bool(reset_code) and reset_code.isdigit(), str(reset_code))
    check('重置：验证码出现在邮件正文',
          bool(mail.outbox) and reset_code in mail.outbox[-1].body, str(len(mail.outbox)))
    check('重置：邮件标题区分注册',
          bool(mail.outbox) and '重置' in mail.outbox[-1].subject, mail.outbox[-1].subject if mail.outbox else '')
    check('重置：验证码与注册命名空间隔离', 'register_email_code' not in client.session)

    response = client.post('/accounts/password-reset/code/', {'email': reset_email})
    check('重置：冷却期内重复发码 -> 429', response.status_code == 429, f'实际 {response.status_code}')

    reset_captcha = client.session.get('reset_captcha')
    response = client.post('/accounts/password-reset/', {
        'email': reset_email,
        'email_code': reset_code,
        'password1': 'newpass123',
        'password2': 'newpass123',
        'captcha': 'AAAA' if reset_captcha != 'AAAA' else 'BBBB',
    })
    check('重置：错误验证码不生效', reset_user.password and
          User.objects.get(pk=reset_user.pk).check_password('abc12345'))
    check('重置：错误验证码页面有提示',
          '验证码不正确' in response.content.decode('utf-8', 'ignore'))

    reset_captcha = client.session.get('reset_captcha')
    wrong_code = '000000' if reset_code != '000000' else '111111'
    response = client.post('/accounts/password-reset/', {
        'email': reset_email,
        'email_code': wrong_code,
        'password1': 'newpass123',
        'password2': 'newpass123',
        'captcha': reset_captcha,
    })
    check('重置：错误邮箱验证码不生效',
          User.objects.get(pk=reset_user.pk).check_password('abc12345'))
    check('重置：错误邮箱验证码页面有提示',
          '验证码不正确' in response.content.decode('utf-8', 'ignore'))

    response = client.post('/accounts/password-reset/', {
        'email': reset_email,
        'email_code': reset_code,
        'password1': 'newpass123',
        'password2': 'newpass456',
        'captcha': client.session.get('reset_captcha'),
    })
    check('重置：两次密码不一致不生效',
          User.objects.get(pk=reset_user.pk).check_password('abc12345'))
    check('重置：提示两次输入不一致',
          '不一致' in response.content.decode('utf-8', 'ignore'))

    response = client.post('/accounts/password-reset/', {
        'email': reset_email,
        'email_code': reset_code,
        'password1': 'newpass123',
        'password2': 'newpass123',
        'captcha': client.session.get('reset_captcha'),
    })
    check('重置：正确信息 -> 302', response.status_code == 302, f'实际 {response.status_code}')
    reset_user.refresh_from_db()
    check('重置：新密码生效', reset_user.check_password('newpass123'))
    check('重置：旧密码失效', not reset_user.check_password('abc12345'))
    check('重置成功：邮箱验证码作废', 'reset_email_code' not in client.session)
    check('重置成功：图形验证码作废', 'reset_captcha' not in client.session)

    client.get('/accounts/login/')
    login_captcha = client.session.get('login_captcha')
    response = client.post('/accounts/login/', {
        'username': reset_name, 'password': 'newpass123', 'captcha': login_captcha,
    })
    check('重置后可用新密码登录 -> 302', response.status_code == 302, f'实际 {response.status_code}')
    client.post('/accounts/logout/')

    User.objects.filter(pk=reset_user.pk).delete()

    print('\n[7] 静态资源')
    for path in ['css/style.css', 'js/main.js', 'img/cover-1.svg', 'img/photo-1.svg', 'img/favicon.svg']:
        found = finders.find(path)
        check(f'static 可解析 {path}', bool(found), str(found or '未找到'))

    print('\n[8] 数据完整性')
    from home.models import Article, Category, Photo
    check('文章 12 篇', Article.objects.count() == 12, str(Article.objects.count()))
    check('栏目 5 个', Category.objects.count() == 5, str(Category.objects.count()))
    check('照片至少 9 张', Photo.objects.count() >= 9, str(Photo.objects.count()))
    article = Article.objects.first()
    check('文章封面可被 static 找到', bool(finders.find(article.cover)), article.cover)

    print('\n合计 %d 项检查，失败 %d 项' % (checks, len(failures)))
    for item in failures:
        print('  - ' + item)
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main())
