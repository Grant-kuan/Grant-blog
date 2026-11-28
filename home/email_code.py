"""邮箱验证码：生成、发送、校验、冷却。

验证码存在 session 里，和邮箱地址绑定，10 分钟内有效；
同一会话 30 秒内只能发一次，最多错 5 次就作废。

按用途分命名空间（prefix）：
- register：注册验证
- reset：忘记密码 / 重置密码
两者互不覆盖，各自独立冷却与试错次数。
"""
import hmac
import logging
import secrets
import time

from django.conf import settings
from django.core.mail import send_mail

logger = logging.getLogger(__name__)

CODE_LENGTH = 6
CODE_TTL = 10 * 60          # 有效期（秒）
COOLDOWN = 30               # 同一会话两次发送的最小间隔（秒）
MAX_ATTEMPTS = 5            # 最多可试错次数

# 兼容旧引用（注册用途的 session 键）
SESSION_CODE = 'register_email_code'
SESSION_TARGET = 'register_email_target'
SESSION_EXPIRE = 'register_email_expire'
SESSION_LAST = 'register_email_last'
SESSION_ATTEMPTS = 'register_email_attempts'


def _keys(prefix):
    return {
        'code': '%s_email_code' % prefix,
        'target': '%s_email_target' % prefix,
        'expire': '%s_email_expire' % prefix,
        'last': '%s_email_last' % prefix,
        'attempts': '%s_email_attempts' % prefix,
    }


def new_code(length=CODE_LENGTH):
    """纯数字验证码，用 secrets 保证不可预测。"""
    return ''.join(secrets.choice('0123456789') for _ in range(length))


def cooldown_left(request, prefix='register'):
    """距离下次可发送还剩几秒。"""
    last = request.session.get(_keys(prefix)['last']) or 0
    return max(int(COOLDOWN - (time.time() - last)), 0)


def issue(request, email, prefix='register'):
    """生成验证码并写入 session（尚未发送）。"""
    keys = _keys(prefix)
    code = new_code()
    request.session[keys['code']] = code
    request.session[keys['target']] = email
    request.session[keys['expire']] = int(time.time()) + CODE_TTL
    request.session[keys['last']] = int(time.time())
    request.session[keys['attempts']] = 0
    return code


def clear(request, prefix='register'):
    """作废当前验证码。"""
    for key in _keys(prefix).values():
        request.session.pop(key, None)


def verify(request, email, code, prefix='register'):
    """校验验证码，返回 (是否通过, 错误提示)。"""
    keys = _keys(prefix)
    stored = request.session.get(keys['code'])
    target = request.session.get(keys['target'])
    expire = request.session.get(keys['expire']) or 0

    if not stored:
        return False, '请先点击「获取验证码」，把验证码发到邮箱。'
    if target != email:
        return False, '验证码和当前填写的邮箱不一致，请重新获取。'
    if time.time() > expire:
        clear(request, prefix)
        return False, '验证码已过期，请重新获取。'

    attempts = int(request.session.get(keys['attempts']) or 0) + 1
    if attempts > MAX_ATTEMPTS:
        clear(request, prefix)
        return False, '验证码错误次数过多，请重新获取。'
    request.session[keys['attempts']] = attempts

    if len(code) != CODE_LENGTH or not code.isdigit():
        return False, '验证码为 %d 位数字。' % CODE_LENGTH
    if not hmac.compare_digest(code, stored):
        return False, '验证码不正确，请重新输入。'
    return True, ''


def send_code(email, code, purpose='register'):
    """发送验证码邮件；使用 settings 中配置的邮件后端。"""
    if purpose == 'reset':
        subject = '【匡·博客】重置密码验证码'
        action = '重置「匡·博客」的登录密码'
    else:
        subject = '【匡·博客】注册验证码'
        action = '注册「匡·博客」'

    body = (
        '你好：\n\n'
        '你正在%s，本次的邮箱验证码是：%s\n'
        '验证码 %d 分钟内有效，请勿转发给他人。\n\n'
        '如果这不是你本人的操作，忽略这封邮件即可。\n'
        '—— 匡·博客'
    ) % (action, code, CODE_TTL // 60)
    from_email = getattr(settings, 'DEFAULT_FROM_EMAIL', None)

    try:
        send_mail(subject, body, from_email, [email], fail_silently=False)
    except Exception:
        logger.exception('邮箱验证码发送失败：%s', email)
        return False
    return True
