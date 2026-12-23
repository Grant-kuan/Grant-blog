"""商城顾客账号并回博客 auth_user：登录 / 注册 / 改密统一走博客账号。

- Customer 增加 user（一对一）字段，用户名 / 邮箱 / 密码改以 auth_user 为准；
- 旧 Customer 按用户名迁入 auth_user（保留密码哈希、邮箱、注册时间），
  同名博客账号已存在时直接复用，不再重复建号；
- 删除 Customer 上的 username / email / password 旧字段；
- 订单 / 购物车 / 地址 / 评价的外键仍指向 Customer，数据保持不动。
"""
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def forwards(apps, schema_editor):
    User = apps.get_model('auth', 'User')
    Customer = apps.get_model('mall', 'Customer')

    for customer in Customer.objects.all().order_by('pk'):
        username = (customer.username or '').strip()
        email = (customer.email or '').strip()
        if not username:
            username = f'malluser{customer.pk}'

        user = User.objects.filter(username=username).first()
        if user is None:
            user = User(username=username)
            # 两边都是 Django 的 make_password 产物，哈希可直接沿用
            user.password = customer.password or ''
            user.email = email
            user.date_joined = customer.created_at
            user.save(using=schema_editor.connection.alias)
        elif email and not user.email:
            user.email = email
            user.save(using=schema_editor.connection.alias, update_fields=['email'])

        customer.user = user
        customer.save(using=schema_editor.connection.alias, update_fields=['user'])


def backwards(apps, schema_editor):
    # 回滚：把用户名 / 邮箱 / 密码从 user 写回 Customer 旧字段，账号不删除
    Customer = apps.get_model('mall', 'Customer')
    for customer in Customer.objects.all():
        customer.username = customer.user.username
        customer.email = customer.user.email or ''
        customer.password = customer.user.password
        customer.save(using=schema_editor.connection.alias,
                      update_fields=['username', 'email', 'password'])


class Migration(migrations.Migration):
    dependencies = [
        ('mall', '0021_order_alipay_trade_no'),
    ]

    operations = [
        migrations.AddField(
            model_name='customer',
            name='user',
            field=models.OneToOneField(
                blank=True, null=True, on_delete=django.db.models.deletion.CASCADE,
                related_name='mall_customer', to='auth.user', verbose_name='博客账号',
            ),
        ),
        migrations.RunPython(forwards, backwards),
        migrations.AlterField(
            model_name='customer',
            name='user',
            field=models.OneToOneField(
                on_delete=django.db.models.deletion.CASCADE,
                related_name='mall_customer', to=settings.AUTH_USER_MODEL,
                verbose_name='博客账号',
            ),
        ),
        migrations.RemoveField(model_name='customer', name='password'),
        migrations.RemoveField(model_name='customer', name='email'),
        migrations.RemoveField(model_name='customer', name='username'),
    ]
