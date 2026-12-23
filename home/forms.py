"""登录 / 注册表单（含中文校验提示）。"""
import hmac
import re

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm
from django.core.exceptions import ValidationError
from django.core.validators import validate_email

from .captcha import CODE_SPECS, REGISTER_SESSION_KEY, RESET_SESSION_KEY, SESSION_KEY
from .email_code import CODE_LENGTH as EMAIL_CODE_LENGTH, verify as verify_email_code

User = get_user_model()

USERNAME_RE = re.compile(r'^[\w\u4e00-\u9fff]{3,20}$')
# 邮箱只允许英文（ASCII）：字母、数字与常见符号，域名逐段点分
ASCII_EMAIL_RE = re.compile(
    r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}$"
)
LOGIN_CAPTCHA_ATTRS = {
    'class': 'field-input field-input--captcha',
    'placeholder': '输入右侧 %d 位数字' % CODE_SPECS[SESSION_KEY]['length'],
    'inputmode': 'numeric',
    'pattern': '[0-9]*',
    'autocomplete': 'off',
    'maxlength': str(CODE_SPECS[SESSION_KEY]['length']),
    'id': 'id_captcha',
    'data-captcha-mode': 'digits',
}
REGISTER_CAPTCHA_ATTRS = {
    'class': 'field-input field-input--captcha',
    'placeholder': '输入右侧 %d 位字母/数字' % CODE_SPECS[REGISTER_SESSION_KEY]['length'],
    'autocomplete': 'off',
    'autocapitalize': 'characters',
    'spellcheck': 'false',
    'maxlength': str(CODE_SPECS[REGISTER_SESSION_KEY]['length']),
    'id': 'id_captcha',
    'data-captcha-mode': 'alnum',
}


def _check_captcha(form, session_key):
    """按 session 键对应的规则校验图形验证码，返回规范化后的值。"""
    spec = CODE_SPECS[session_key]
    length = spec['length']
    value = (form.cleaned_data.get('captcha') or '').replace(' ', '').strip()
    expected = form.request.session.get(session_key) if form.request else None

    if not value:
        raise forms.ValidationError('请输入%s。' % spec['name'])
    if not expected:
        raise forms.ValidationError('验证码已失效，请点击图片换一张后重试。')
    if len(value) != length:
        raise forms.ValidationError(
            '验证码为 %d 位%s。' % (length, '数字' if spec['mode'] == 'digits' else '字母或数字')
        )

    if spec['mode'] == 'digits':
        if not value.isdigit():
            raise forms.ValidationError('验证码只能填数字。')
        normalized = value
    else:
        normalized = value.upper()
        if not re.fullmatch(r'[A-Z0-9]+', normalized):
            raise forms.ValidationError('验证码只能包含字母和数字。')

    if not hmac.compare_digest(normalized, expected.upper()):
        raise forms.ValidationError('验证码不正确，请重新输入。')
    return normalized


def _check_ascii_email(value):
    """邮箱必须是英文（ASCII）地址，返回小写后的值。"""
    value = value.strip()
    if not value.isascii():
        raise forms.ValidationError('邮箱只能使用英文、数字和常见符号，不能包含中文或全角字符。')
    value = value.lower()
    if not ASCII_EMAIL_RE.match(value):
        raise forms.ValidationError('邮箱格式不正确，请使用英文地址，例如 name@example.com。')
    return value


def _check_password(value):
    """密码规则：8-32 位，必须同时含字母和数字。"""
    if not re.search(r'[A-Za-z]', value) or not re.search(r'\d', value):
        raise forms.ValidationError('密码需要同时包含字母和数字。')
    if value.isdigit():
        raise forms.ValidationError('密码不能是纯数字。')
    return value


class LoginForm(AuthenticationForm):
    """登录表单：用户名 + 密码 + 记住我。"""

    username = forms.CharField(
        label='用户名',
        widget=forms.TextInput(attrs={
            'class': 'field-input',
            'placeholder': '请输入用户名或邮箱',
            'autocomplete': 'username',
            'autofocus': True,
        }),
    )
    password = forms.CharField(
        label='密码',
        widget=forms.PasswordInput(attrs={
            'class': 'field-input',
            'placeholder': '请输入密码',
            'autocomplete': 'current-password',
            'id': 'id_password',
        }),
    )
    remember = forms.BooleanField(
        label='记住我（7 天内免登录）',
        required=False,
        widget=forms.CheckboxInput(attrs={'class': 'field-check'}),
    )
    captcha = forms.CharField(
        label='数字验证码',
        max_length=CODE_SPECS[SESSION_KEY]['length'],
        widget=forms.TextInput(attrs=dict(LOGIN_CAPTCHA_ATTRS)),
        error_messages={'required': '请输入数字验证码。'},
    )

    error_messages = {
        'invalid_login': '用户名或密码不正确，请重新输入。',
        'inactive': '该账号已被停用，请联系管理员。',
    }

    def clean_captcha(self):
        """与 session 中的验证码比对（纯数字）。"""
        return _check_captcha(self, SESSION_KEY)

    def clean_username(self):
        # 允许用邮箱登录
        value = self.cleaned_data.get('username', '').strip()
        if '@' in value:
            try:
                validate_email(value)
            except ValidationError:
                raise forms.ValidationError('邮箱格式不正确。')
            user = User.objects.filter(email__iexact=value).first()
            if user:
                return user.get_username()
        return value


class RegisterForm(forms.Form):
    """注册表单：用户名 / 邮箱 / 邮箱验证码 / 密码 / 确认密码 / 协议。"""

    def __init__(self, request=None, *args, **kwargs):
        self.request = request
        super().__init__(*args, **kwargs)

    username = forms.CharField(
        label='用户名',
        min_length=3,
        max_length=20,
        widget=forms.TextInput(attrs={
            'class': 'field-input',
            'placeholder': '3-20 位字母、数字、下划线或中文',
            'autocomplete': 'username',
            'autofocus': True,
        }),
    )
    email = forms.EmailField(
        label='邮箱（选填，用于找回/重置密码）',
        required=False,
        widget=forms.EmailInput(attrs={
            'class': 'field-input',
            'placeholder': 'name@example.com（选填）',
            'autocomplete': 'email',
            'inputmode': 'email',
            'autocapitalize': 'off',
            'spellcheck': 'false',
        }),
    )
    email_code = forms.CharField(
        label='邮箱验证码',
        required=False,
        max_length=EMAIL_CODE_LENGTH,
        widget=forms.TextInput(attrs={
            'class': 'field-input field-input--code',
            'placeholder': '选填邮箱后填写 %d 位数字' % EMAIL_CODE_LENGTH,
            'inputmode': 'numeric',
            'pattern': '[/]*',
            'autocomplete': 'one-time-code',
            'maxlength': str(EMAIL_CODE_LENGTH),
            'id': 'id_email_code',
        }),
    )
    captcha = forms.CharField(
        label='字母+数字验证码',
        max_length=CODE_SPECS[REGISTER_SESSION_KEY]['length'],
        widget=forms.TextInput(attrs=dict(REGISTER_CAPTCHA_ATTRS)),
        error_messages={'required': '请输入字母+数字验证码。'},
    )
    password1 = forms.CharField(
        label='密码',
        min_length=8,
        max_length=32,
        widget=forms.PasswordInput(attrs={
            'class': 'field-input',
            'placeholder': '至少 8 位，建议字母 + 数字组合',
            'autocomplete': 'new-password',
            'id': 'id_password1',
        }),
    )
    password2 = forms.CharField(
        label='确认密码',
        widget=forms.PasswordInput(attrs={
            'class': 'field-input',
            'placeholder': '请再次输入密码',
            'autocomplete': 'new-password',
            'id': 'id_password2',
        }),
    )
    agree = forms.BooleanField(
        label='我已阅读并同意《用户协议》和《隐私政策》',
        error_messages={'required': '请先阅读并勾选同意用户协议。'},
        widget=forms.CheckboxInput(attrs={'class': 'field-check'}),
    )

    def clean_username(self):
        value = self.cleaned_data['username'].strip()
        if not USERNAME_RE.match(value):
            raise forms.ValidationError('用户名只能包含中文、字母、数字和下划线，长度 3-20 位。')
        if User.objects.filter(username__iexact=value).exists():
            raise forms.ValidationError('这个用户名已经被占用，换一个试试。')
        return value

    def clean_email(self):
        value = (self.cleaned_data.get('email') or '').strip()
        if not value:
            return ''
        value = _check_ascii_email(value)
        if User.objects.filter(email__iexact=value).exists():
            raise forms.ValidationError('该邮箱已注册，可以直接登录。')
        return value

    def clean_captcha(self):
        """注册页的字母+数字验证码（与登录页各用各的 session 键）。"""
        return _check_captcha(self, REGISTER_SESSION_KEY)

    def clean_email_code(self):
        value = (self.cleaned_data.get('email_code') or '').strip()
        email = (self.cleaned_data.get('email') or '').strip()
        if not email:
            return ''
        if not value:
            raise forms.ValidationError('填写了邮箱后，请输入邮箱验证码，或留空邮箱。')
        if not self.request:
            raise forms.ValidationError('验证码校验失败，请刷新页面后重试。')
        ok, message = verify_email_code(self.request, email, value)
        if not ok:
            raise forms.ValidationError(message)
        return value

    def clean_password1(self):
        return _check_password(self.cleaned_data['password1'])

    def clean(self):
        cleaned = super().clean()
        p1 = cleaned.get('password1')
        p2 = cleaned.get('password2')
        if p1 and p2 and p1 != p2:
            self.add_error('password2', '两次输入的密码不一致。')
        return cleaned

    def save(self):
        user = User.objects.create_user(
            username=self.cleaned_data['username'],
            email=self.cleaned_data.get('email') or '',
            password=self.cleaned_data['password1'],
        )
        return user


class PasswordResetForm(forms.Form):
    """忘记密码：注册邮箱 + 邮箱验证码 + 新密码 + 字母+数字验证码。"""

    def __init__(self, request=None, *args, **kwargs):
        self.request = request
        self.user = None
        super().__init__(*args, **kwargs)

    email = forms.EmailField(
        label='注册邮箱',
        widget=forms.EmailInput(attrs={
            'class': 'field-input',
            'placeholder': 'name@example.com',
            'autocomplete': 'email',
            'inputmode': 'email',
            'autocapitalize': 'off',
            'spellcheck': 'false',
            'autofocus': True,
        }),
    )
    email_code = forms.CharField(
        label='邮箱验证码',
        max_length=EMAIL_CODE_LENGTH,
        widget=forms.TextInput(attrs={
            'class': 'field-input field-input--code',
            'placeholder': '请输入 %d 位数字' % EMAIL_CODE_LENGTH,
            'inputmode': 'numeric',
            'pattern': '[0-9]*',
            'autocomplete': 'one-time-code',
            'maxlength': str(EMAIL_CODE_LENGTH),
            'id': 'id_email_code',
        }),
        error_messages={'required': '请输入邮箱验证码。'},
    )
    password1 = forms.CharField(
        label='新密码',
        min_length=8,
        max_length=32,
        widget=forms.PasswordInput(attrs={
            'class': 'field-input',
            'placeholder': '至少 8 位，需含字母和数字',
            'autocomplete': 'new-password',
            'id': 'id_password1',
        }),
    )
    password2 = forms.CharField(
        label='确认新密码',
        widget=forms.PasswordInput(attrs={
            'class': 'field-input',
            'placeholder': '请再次输入新密码',
            'autocomplete': 'new-password',
            'id': 'id_password2',
        }),
    )
    captcha = forms.CharField(
        label='字母+数字验证码',
        max_length=CODE_SPECS[RESET_SESSION_KEY]['length'],
        widget=forms.TextInput(attrs=dict(REGISTER_CAPTCHA_ATTRS)),
        error_messages={'required': '请输入字母+数字验证码。'},
    )

    def clean_email(self):
        value = _check_ascii_email(self.cleaned_data['email'])
        user = User.objects.filter(email__iexact=value).first()
        if not user:
            raise forms.ValidationError('该邮箱还没有注册，请检查拼写，或先创建一个账号。')
        self.user = user
        return value

    def clean_email_code(self):
        value = (self.cleaned_data.get('email_code') or '').strip()
        email = self.cleaned_data.get('email')
        if not email:
            raise forms.ValidationError('请先填写注册邮箱，再获取验证码。')
        if not value:
            raise forms.ValidationError('请输入邮箱验证码。')
        if not self.request:
            raise forms.ValidationError('验证码校验失败，请刷新页面后重试。')
        ok, message = verify_email_code(self.request, email, value, prefix='reset')
        if not ok:
            raise forms.ValidationError(message)
        return value

    def clean_captcha(self):
        return _check_captcha(self, RESET_SESSION_KEY)

    def clean_password1(self):
        return _check_password(self.cleaned_data['password1'])

    def clean(self):
        cleaned = super().clean()
        p1 = cleaned.get('password1')
        p2 = cleaned.get('password2')
        if p1 and p2 and p1 != p2:
            self.add_error('password2', '两次输入的新密码不一致。')
        return cleaned

    def save(self):
        self.user.set_password(self.cleaned_data['password1'])
        self.user.save(update_fields=['password'])
        return self.user


class PasswordChangeForm(forms.Form):
    """个人中心修改密码：当前密码 + 新密码 + 确认新密码。"""

    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    old_password = forms.CharField(
        label='当前密码',
        widget=forms.PasswordInput(attrs={
            'class': 'field-input',
            'placeholder': '请输入当前密码',
            'autocomplete': 'current-password',
            'id': 'id_old_password',
        }),
        error_messages={'required': '请输入当前密码。'},
    )
    password1 = forms.CharField(
        label='新密码',
        widget=forms.PasswordInput(attrs={
            'class': 'field-input',
            'placeholder': '至少 8 位，需含字母和数字',
            'autocomplete': 'new-password',
            'id': 'id_password1',
        }),
    )
    password2 = forms.CharField(
        label='确认新密码',
        widget=forms.PasswordInput(attrs={
            'class': 'field-input',
            'placeholder': '请再次输入新密码',
            'autocomplete': 'new-password',
            'id': 'id_password2',
        }),
    )

    def clean_old_password(self):
        value = self.cleaned_data.get('old_password') or ''
        if not value:
            raise forms.ValidationError('请输入当前密码。')
        if not self.user.check_password(value):
            raise forms.ValidationError('当前密码不正确。')
        return value

    def clean_password1(self):
        value = self.cleaned_data['password1']
        if len(value) < 8:
            raise forms.ValidationError('密码至少 8 位。')
        if len(value) > 32:
            raise forms.ValidationError('密码最多 32 位。')
        return _check_password(value)

    def clean(self):
        cleaned = super().clean()
        old = cleaned.get('old_password')
        p1 = cleaned.get('password1')
        p2 = cleaned.get('password2')
        if p1 and old and p1 == old:
            self.add_error('password1', '新密码不能与当前密码相同。')
        if p1 and p2 and p1 != p2:
            self.add_error('password2', '两次输入的新密码不一致。')
        return cleaned

    def save(self):
        self.user.set_password(self.cleaned_data['password1'])
        self.user.save(update_fields=['password'])
        return self.user
