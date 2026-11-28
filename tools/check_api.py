"""前后端分离自检：静态前端页面 + JSON API + CSRF + 认证全链路。

在 blog 项目根目录执行：
    python tools/check_api.py
退出码 0 表示全部通过。
"""
import json
import os
import sys
import time

import django

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
os.chdir(ROOT)

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'blog.settings')
django.setup()

from django.conf import settings  # noqa: E402
settings.ALLOWED_HOSTS = list(settings.ALLOWED_HOSTS) + ['testserver']
settings.EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'

from django.contrib.auth import get_user_model  # noqa: E402
from django.core import mail  # noqa: E402
from django.test import Client  # noqa: E402
from home.models import CarouselImage, CarouselSlide  # noqa: E402

User = get_user_model()
checks = 0
failures = []


def check(name, condition, detail=''):
    global checks
    checks += 1
    if condition:
        print('  OK   ' + name)
    else:
        failures.append(name + ((' — ' + detail) if detail else ''))
        print('  FAIL ' + name + ((' — ' + detail) if detail else ''))


def body_of(response):
    """静态文件走 FileResponse，得读 streaming_content。"""
    if getattr(response, 'streaming_content', None) is not None:
        return b''.join(response.streaming_content).decode('utf-8', 'ignore')
    return response.content.decode('utf-8', 'ignore')


def post_json(client, path, payload, **extra):
    return client.post(path, data=json.dumps(payload),
                       content_type='application/json', **extra)


def main():
    client = Client()

    print('\n[1] 静态前端页面（/app/）')
    pages = [
        ('首页', '/app/', ['data-page="index"', 'assets/js/app.js']),
        ('首页显式', '/app/index.html', ['匡·博客']),
        ('图库', '/app/gallery.html', ['data-page="gallery"']),
        ('简介', '/app/about.html', ['data-page="about"']),
        ('新闻', '/app/news.html', ['data-category="news"']),
        ('文化', '/app/culture.html', ['data-category="culture"']),
        ('栏目', '/app/category.html', ['data-page="list"']),
        ('文章', '/app/article.html', ['data-page="article"']),
        ('搜索', '/app/search.html', ['data-page="search"']),
        ('登录', '/app/login.html', ['id="loginForm"', 'id="captchaImg"']),
        ('注册', '/app/register.html', ['id="registerForm"', '/api/auth/register/code/']),
        ('重置', '/app/password-reset.html', ['id="resetForm"',
                                          '/api/auth/password-reset/code/']),
        ('个人中心', '/app/profile.html', ['data-page="profile"']),
        ('修改密码', '/app/password-change.html', ['data-page="password-change"',
                                              'id="passwordChangeForm"']),
    ]
    for label, url, needles in pages:
        response = client.get(url)
        body = body_of(response)
        check('%s %s -> 200' % (label, url), response.status_code == 200,
              '实际 %d' % response.status_code)
        for needle in needles:
            check('%s 含「%s」' % (label, needle), needle in body)

    response = client.get('/app/assets/css/style.css')
    check('前端样式可访问', response.status_code == 200
          and len(body_of(response)) > 10000, str(response.status_code))
    response = client.get('/app/assets/js/app.js')
    check('前端脚本可访问', response.status_code == 200
          and 'renderIndex' in body_of(response))

    print('\n[2] 站点与内容接口')
    response = client.get('/api/site/')
    check('GET /api/site/ -> 200', response.status_code == 200, str(response.status_code))
    site = response.json()
    check('site 返回 5 个栏目', len(site.get('categories', [])) == 5,
          str(len(site.get('categories', []))))
    check('site 返回热门文章 5 篇', len(site.get('hot_articles', [])) == 5)
    check('site 返回标签云', len(site.get('tags', [])) > 0)
    check('site 统计文章 12 篇', site.get('stats', {}).get('articles') == 12,
          str(site.get('stats')))
    check('site 下发 csrftoken', 'csrftoken' in response.cookies or
          'csrftoken' in client.cookies, str(client.cookies.keys()))

    existing_banner_count = CarouselImage.objects.filter(slide__is_active=True).count()
    demo_banner = CarouselSlide.objects.create(
        title='自检轮播图', order=1,
    )
    CarouselImage.objects.bulk_create([
        CarouselImage(slide=demo_banner, image='img/cover-1.svg', order=1),
        CarouselImage(slide=demo_banner, image='img/cover-2.svg', order=2),
    ])
    try:
        response = client.get('/api/home/')
        home = response.json()
        check('GET /api/home/ -> 200', response.status_code == 200)
        check('首页返回推荐位', home.get('featured') is not None)
        check('首页轮播返回文章', len(home.get('carousel', [])) > 0,
              str(len(home.get('carousel', []))))
        check('轮播文章含封面和链接', all(a.get('cover') and a.get('url') for a in home['carousel']))
        check('首页下发后台轮播图片', len(home.get('banners', [])) == existing_banner_count + 2,
              str(len(home.get('banners', []))))

        demo = [b for b in home.get('banners', [])
                if b.get('title') == '自检轮播图']
        check('自检轮播两张图进入同一轮播单元', len(demo) == 2, str(len(demo)))
        check('每张轮播图均有标题和图片地址', all(
            b.get('title') and b.get('image') for b in home.get('banners', [])))
        check('首页返回 6 篇/页', len(home.get('articles', [])) == 6,
              str(len(home.get('articles', []))))
        check('首页分页信息齐全', {'number', 'total_pages', 'has_next'} <= set(home['page']))
        check('文章含封面 URL', bool(home['articles'][0]['cover']))
    finally:
        demo_banner.delete()

    response = client.get('/api/articles/?category=news')
    news = response.json()
    check('栏目接口返回 news 信息', news.get('category', {}).get('slug') == 'news')
    check('栏目接口文章均属 news', all(a['category']['slug'] == 'news'
                                     for a in news['articles']))

    response = client.get('/api/articles/morning-city-three-walks/')
    detail = response.json()
    check('文章详情接口 -> 200', response.status_code == 200)
    check('详情含正文 HTML', '<p>' in detail['article']['content_html'])
    check('详情含作者', detail['article']['author'])
    check('详情含同类文章', len(detail['related']) > 0)
    check('阅读量自增', detail['article']['views'] > 0)

    response = client.get('/api/articles/no-such-article/')
    check('不存在的文章 -> 404', response.status_code == 404, str(response.status_code))

    response = client.get('/api/gallery/')
    gallery = gallery_json = response.json()
    check('图库接口 -> 200', response.status_code == 200)
    check('图库至少 9 张照片', gallery.get('total') >= 9, str(gallery.get('total')))
    check('图库图片有 URL', bool(gallery['photos'][0]['image']))

    response = client.get('/api/search/?q=%E6%91%8A%E5%BD%A7')
    check('搜索接口 -> 200', response.status_code == 200)
    response = client.get('/api/search/?q=%E6%91%94%E9%BD%A7')  # 无结果也不报错
    check('搜索无结果 -> 200', response.status_code == 200)

    response = client.get('/api/about/')
    check('关于接口返回统计', response.json()['site']['stats']['photos'] >= 9)

    print('\n[3] 验证码与登录接口')
    client.get('/api/captcha/?kind=login')
    code = client.session.get('login_captcha')
    check('验证码接口写入 session', bool(code) and len(code) == 4, str(code))
    response = client.get('/api/captcha/?kind=login')
    check('验证码返回 PNG', response['Content-Type'] == 'image/png'
          and response.content.startswith(b'\x89PNG'))
    check('验证码禁止缓存', 'no-store' in response.get('Cache-Control', ''))

    new_code = client.session.get('login_captcha')
    wrong = '0000' if new_code != '0000' else '1111'
    response = post_json(client, '/api/auth/login/', {
        'username': 'admin', 'password': 'admin123456', 'captcha': wrong,
    })
    check('错误验证码 -> 400', response.status_code == 400, str(response.status_code))
    check('错误验证码不建立会话', '_auth_user_id' not in client.session)
    check('错误验证码返回字段错误', 'captcha' in response.json().get('errors', {}))

    fresh = client.session.get('login_captcha')
    response = post_json(client, '/api/auth/login/', {
        'username': 'admin', 'password': 'admin123456', 'captcha': fresh,
    })
    check('正确登录 -> 200', response.status_code == 200, str(response.status_code))
    check('登录后 session 有 auth id', '_auth_user_id' in client.session)
    check('登录接口返回跳转地址', response.json().get('redirect', '').endswith('index.html'))

    response = client.get('/api/me/')
    me = response.json()
    check('me 显示已登录', me.get('authenticated') is True)
    check('me 返回用户名', me.get('user', {}).get('username') == 'admin')

    response = post_json(client, '/api/auth/logout/', {})
    check('退出 -> 200', response.status_code == 200)
    check('退出后 me 未登录', client.get('/api/me/').json().get('authenticated') is False)

    print('\n[4] 注册接口（邮箱码 + 图形码）')
    username = 'apitest%d' % int(time.time())
    email = username + '@example.com'
    client.get('/app/register.html')
    client.get('/api/captcha/?kind=register')

    response = post_json(client, '/api/auth/register/code/', {'email': '中文邮箱@example.com'})
    check('中文邮箱发码 -> 400', response.status_code == 400)
    response = post_json(client, '/api/auth/register/code/', {'email': 'admin@example.com'})
    check('已注册邮箱发码 -> 400', response.status_code == 400)

    if hasattr(mail, 'outbox'):
        mail.outbox.clear()
    response = post_json(client, '/api/auth/register/code/', {'email': email})
    check('新邮箱发码 -> 200', response.status_code == 200)
    payload = response.json()
    check('发码返回冷却秒数', payload.get('cooldown') == 30)
    code = client.session.get('register_email_code')
    check('session 生成 6 位数字码', bool(code) and code.isdigit() and len(code) == 6)
    check('邮件正文含验证码', bool(mail.outbox) and code in mail.outbox[-1].body)
    response = post_json(client, '/api/auth/register/code/', {'email': email})
    check('30 秒内重复发码 -> 429', response.status_code == 429)

    captcha = client.session.get('register_captcha')
    response = post_json(client, '/api/auth/register/', {
        'username': username, 'email': email, 'email_code': code,
        'password1': 'abc12345', 'password2': 'abc12345',
        'captcha': 'AAAA' if captcha != 'AAAA' else 'BBBB', 'agree': 'on',
    })
    check('错误图形码注册 -> 400', response.status_code == 400)
    check('错误图形码未建用户', not User.objects.filter(username=username).exists())

    captcha = client.session.get('register_captcha')
    response = post_json(client, '/api/auth/register/', {
        'username': username, 'email': email, 'email_code': code,
        'password1': 'abc12345', 'password2': 'abc12345',
        'captcha': captcha, 'agree': 'on',
    })
    check('正确信息注册 -> 200', response.status_code == 200, str(response.status_code))
    check('注册成功建立用户', User.objects.filter(username=username).exists())
    check('注册后自动登录', '_auth_user_id' in client.session)
    client.post('/api/auth/logout/')
    User.objects.filter(username=username).delete()

    print('\n[5] 重置密码接口')
    reset_name = 'apireset%d' % int(time.time())
    reset_email = reset_name + '@example.com'
    reset_user = User.objects.create_user(username=reset_name, email=reset_email,
                                          password='abc12345')
    client.get('/app/password-reset.html')
    client.get('/api/captcha/?kind=reset')

    response = post_json(client, '/api/auth/password-reset/code/',
                         {'email': 'nobody@example.com'})
    check('重置：未注册邮箱 -> 400', response.status_code == 400)
    response = post_json(client, '/api/auth/password-reset/code/',
                         {'email': reset_email})
    check('重置：已注册邮箱发码 -> 200', response.status_code == 200)
    reset_code = client.session.get('reset_email_code')
    check('重置：独立 session 命名空间', bool(reset_code) and len(reset_code) == 6)
    check('重置：不影响注册命名空间', 'register_email_code' not in client.session)

    captcha = client.session.get('reset_captcha')
    response = post_json(client, '/api/auth/password-reset/', {
        'email': reset_email, 'email_code': reset_code,
        'password1': 'newpass123', 'password2': 'newpass123',
        'captcha': captcha,
    })
    check('重置：正确信息 -> 200', response.status_code == 200, str(response.status_code))
    reset_user.refresh_from_db()
    check('重置：新密码生效', reset_user.check_password('newpass123'))
    check('重置：旧密码失效', not reset_user.check_password('abc12345'))
    check('重置：跳转登录页', response.json().get('redirect', '').endswith('login.html'))
    User.objects.filter(pk=reset_user.pk).delete()

    print('\n[6] CSRF 防护')
    csrf_client = Client(enforce_csrf_checks=True)
    csrf_client.get('/api/csrf/')
    token = csrf_client.cookies.get('csrftoken')
    response = csrf_client.post('/api/auth/logout/', data='{}',
                                content_type='application/json')
    check('无 CSRF token 的 POST -> 403', response.status_code == 403,
          str(response.status_code))
    csrf_client.get('/api/captcha/?kind=login')
    captcha = csrf_client.session.get('login_captcha')
    response = csrf_client.post('/api/auth/login/',
                                data=json.dumps({'username': 'admin',
                                                 'password': 'admin123456',
                                                 'captcha': captcha}),
                                content_type='application/json',
                                HTTP_X_CSRFTOKEN=token.value if token else '')
    check('带 CSRF token 的登录 -> 200', response.status_code == 200,
          str(response.status_code))

    print('\n合计 %d 项检查，失败 %d 项' % (checks, len(failures)))
    for item in failures:
        print('  - ' + item)
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main())
