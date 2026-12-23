"""后台 staff 与前端顾客账号分离迁移。

- 新建独立的 Customer 表；
- 把非后台账号（普通注册用户）连同密码哈希、手机、头像迁入 Customer；
- 订单 / 购物车 / 地址的外键由 auth_user 改挂 Customer；
- 后台 staff / 超管留下的前端测试购物车、地址、订单清理；
- 删除旧的 UserProfile 模型。
"""
import django.db.models.deletion
from django.db import migrations, models


def _resolve(customer_by_username, user_id):
    from django.contrib.auth import get_user_model
    User = get_user_model()
    user = User.objects.filter(pk=user_id).first()
    if user is None:
        return None
    return customer_by_username.get(user.username)


def forwards(apps, schema_editor):
    User = apps.get_model('auth', 'User')
    Customer = apps.get_model('mall', 'Customer')
    Order = apps.get_model('mall', 'Order')
    CartItem = apps.get_model('mall', 'CartItem')
    Address = apps.get_model('mall', 'Address')
    UserProfile = apps.get_model('mall', 'UserProfile')

    customer_by_username = {}
    for u in User.objects.filter(is_staff=False, is_superuser=False):
        profile = UserProfile.objects.filter(user=u).first()
        customer = Customer(
            username=u.username,
            email=(u.email or '').strip(),
            password=u.password,
            phone=(profile.phone if profile else '') or '',
            avatar=profile.avatar if profile else None,
        )
        customer.created_at = u.date_joined
        customer.save(using=schema_editor.connection.alias)
        customer_by_username[u.username] = customer

    staff_ids = set(
        User.objects.filter(is_staff=True).values_list('pk', flat=True)
    ) | set(
        User.objects.filter(is_superuser=True).values_list('pk', flat=True)
    )

    for order in Order.objects.all():
        if order.user_id in staff_ids:
            order.delete()
            continue
        customer = _resolve(customer_by_username, order.user_id)
        if customer is None:
            order.delete()
            continue
        order.customer = customer
        order.save(update_fields=['customer'])

    for item in CartItem.objects.all():
        if item.user_id in staff_ids:
            item.delete()
            continue
        customer = _resolve(customer_by_username, item.user_id)
        if customer is None:
            item.delete()
            continue
        item.customer = customer
        item.save(update_fields=['customer'])

    for addr in Address.objects.all():
        if addr.user_id in staff_ids:
            addr.delete()
            continue
        customer = _resolve(customer_by_username, addr.user_id)
        if customer is None:
            addr.delete()
            continue
        addr.customer = customer
        addr.save(update_fields=['customer'])


def backwards(apps, schema_editor):
    # 账号分离后不自动回滚顾客数据到 auth_user
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('mall', '0010_order_status_seen'),
    ]

    operations = [
        migrations.CreateModel(
            name='Customer',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('username', models.CharField(max_length=100, unique=True, verbose_name='用户名')),
                ('email', models.CharField(blank=True, default='', max_length=191, verbose_name='邮箱')),
                ('password', models.CharField(max_length=200, verbose_name='密码')),
                ('phone', models.CharField(blank=True, default='', max_length=11, verbose_name='手机号')),
                ('avatar', models.ImageField(blank=True, null=True, upload_to='avatar/', verbose_name='头像')),
                ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='注册时间')),
            ],
            options={
                'verbose_name': '商城顾客',
                'verbose_name_plural': '商城顾客',
                'db_table': 'tb_customer',
                'ordering': ['-created_at'],
            },
        ),
        migrations.AddField(
            model_name='order',
            name='customer',
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.PROTECT,
                related_name='orders', to='mall.customer', verbose_name='下单顾客',
            ),
        ),
        migrations.AddField(
            model_name='cartitem',
            name='customer',
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.CASCADE,
                related_name='cart_items', to='mall.customer', verbose_name='所属顾客',
            ),
        ),
        migrations.AddField(
            model_name='address',
            name='customer',
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.CASCADE,
                related_name='addresses', to='mall.customer', verbose_name='所属顾客',
            ),
        ),
        migrations.AlterUniqueTogether(
            name='cartitem',
            unique_together={('customer', 'product')},
        ),
        migrations.RunPython(forwards, backwards),
        migrations.AlterField(
            model_name='order',
            name='customer',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name='orders', to='mall.customer', verbose_name='下单顾客',
            ),
        ),
        migrations.AlterField(
            model_name='cartitem',
            name='customer',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name='cart_items', to='mall.customer', verbose_name='所属顾客',
            ),
        ),
        migrations.AlterField(
            model_name='address',
            name='customer',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name='addresses', to='mall.customer', verbose_name='所属顾客',
            ),
        ),
        migrations.RemoveField(model_name='order', name='user'),
        migrations.RemoveField(model_name='cartitem', name='user'),
        migrations.RemoveField(model_name='address', name='user'),
        migrations.DeleteModel(name='UserProfile'),
    ]
