from django.contrib.auth.forms import AdminPasswordChangeForm

from .models import ApiToken


class AccountAdminPasswordChangeForm(AdminPasswordChangeForm):
    """管理员在后台改密码后，吊销该账号已签发的 API 令牌。"""

    def save(self, commit=True):
        user = super().save(commit=commit)
        if commit:
            ApiToken.objects.filter(user=user).delete()
        return user
