from django.contrib.auth import get_user_model
from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import Account, ApiToken, FinanceSnapshot, FrontendUser

User = get_user_model()


@receiver(post_delete, sender=User)
def remove_account_associated_data(sender, instance, using, **kwargs):
    """删除博客账号时，连带清理记账本账号资料、令牌、快照与同手机号前端记录。

    注意：Account 外键为 CASCADE，post_delete 触发时 Account 行可能已被级联删除，
    因此手机号优先取 Account 资料，取不到时回退用户名（手机号注册时 username 即手机号）。
    """
    account = Account.objects.using(using).filter(user=instance).first()
    phone = (account.phone if account else "") or instance.username
    Account.objects.using(using).filter(user=instance).delete()
    ApiToken.objects.using(using).filter(user=instance).delete()
    FinanceSnapshot.objects.using(using).filter(user=instance).delete()
    if phone:
        FrontendUser.objects.using(using).filter(phone=phone).delete()
