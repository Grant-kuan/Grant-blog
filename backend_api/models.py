import secrets
import uuid

from django.contrib.auth import get_user_model
from django.db import models
from django.utils import timezone

User = get_user_model()


def generate_id():
    return uuid.uuid4().hex


def generate_token():
    return secrets.token_hex(32)


class Account(models.Model):
    """记账本账号资料。

    统一后端使用 Django 默认用户模型 ``auth_user`` 保存密码 / 权限；
    本模型作为一对一扩展资料，挂在 ``auth_user`` 上，保存手机号、昵称、
    微信 openid / unionid 与旧密码哈希（迁移兜底）。
    """

    id = models.CharField(primary_key=True, max_length=32, default=generate_id, editable=False)
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="account",
        verbose_name="博客账号",
    )
    phone = models.CharField("手机号", max_length=11, unique=True, null=True, blank=True)
    nickname = models.CharField("昵称", max_length=32, blank=True, default="")
    openid = models.CharField("微信 openid", max_length=64, unique=True, null=True, blank=True)
    unionid = models.CharField("微信 unionid", max_length=64, blank=True, default="")
    created_at = models.DateTimeField("注册时间", default=timezone.now)
    legacy_salt = models.CharField(max_length=128, blank=True)
    legacy_password_hash = models.CharField(max_length=256, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "记账本账号"
        verbose_name_plural = "记账本账号"

    def __str__(self):
        return self.phone or self.user.username


class ApiToken(models.Model):
    key = models.CharField(primary_key=True, max_length=128, default=generate_token)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="api_tokens")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "API 令牌"
        verbose_name_plural = "API 令牌"


class FinanceSnapshot(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="finance_snapshot",
        verbose_name="用户",
    )
    data = models.JSONField("前端数据", default=dict)
    updated_at = models.DateTimeField("更新时间", auto_now=True, db_index=True)

    class Meta:
        verbose_name = "数据存储"
        verbose_name_plural = "数据存储"


class FrontendUser(models.Model):
    id = models.CharField(primary_key=True, max_length=64, default=generate_id)
    phone = models.CharField("手机号", max_length=11, unique=True)
    auth_type = models.CharField(
        "账号类型",
        max_length=16,
        default="password",
        choices=(("password", "个人"), ("wechat", "微信")),
    )
    created_at = models.DateTimeField("注册时间", default=timezone.now)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "注册用户"
        verbose_name_plural = "注册用户"

    def __str__(self):
        return self.phone


class BackendSettings(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    primary_user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="主账号",
    )

    class Meta:
        verbose_name = "后端设置"
        verbose_name_plural = "后端设置"



class EmailVerifyRecord(models.Model):
    """邮箱绑定 / 换绑验证码（服务端存储，供 Token 鉴权的 App / H5 使用）。

    Web 侧仍沿用 ``home.email_code`` 的 session 态；本表不依赖会话，
    按邮箱 + 用途（purpose）记录验证码、过期时间与试错次数。
    """

    PURPOSE_BIND = "bind"
    PURPOSE_CHANGE = "change"
    PURPOSES = (
        (PURPOSE_BIND, "绑定邮箱"),
        (PURPOSE_CHANGE, "更换邮箱"),
    )

    email = models.CharField("邮箱", max_length=191, db_index=True)
    purpose = models.CharField("用途", max_length=16, default=PURPOSE_BIND, choices=PURPOSES)
    code = models.CharField("验证码", max_length=6)
    expire_at = models.DateTimeField("过期时间")
    attempts = models.PositiveSmallIntegerField("试错次数", default=0)
    consumed = models.BooleanField("已使用", default=False)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        verbose_name = "邮箱验证码"
        verbose_name_plural = "邮箱验证码"
        ordering = ["-created_at"]


class CaptchaChallenge(models.Model):
    """图形验证码挑战（服务端存储，供 Token 鉴权的 App / H5 / 小程序使用）。

    会话态 Web 侧仍沿用 ``home.captcha`` 的 session 码；本表不依赖会话，
    发码时生成挑战 ID 与验证码，登录时按挑战 ID 校验并一次性作废。
    """

    PURPOSE_LOGIN = "login"
    PURPOSES = ((PURPOSE_LOGIN, "登录"),)

    challenge_id = models.CharField(
        primary_key=True, max_length=40, default=generate_id, editable=False
    )
    purpose = models.CharField(
        "用途", max_length=16, default=PURPOSE_LOGIN, choices=PURPOSES
    )
    code = models.CharField("验证码", max_length=6)
    expire_at = models.DateTimeField("过期时间")
    consumed = models.BooleanField("已使用", default=False)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    @property
    def is_expired(self):
        return timezone.now() >= self.expire_at

    class Meta:
        verbose_name = "图形验证码挑战"
        verbose_name_plural = "图形验证码挑战"
        ordering = ["-created_at"]
