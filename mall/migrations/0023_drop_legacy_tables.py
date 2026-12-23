"""清理早期版本遗留、当前代码已无模型引用的废弃数据表。

- tb_message：旧留言表（已被 tb_contact_message 取代）；
- tb_footer_link / tb_nav_menu：旧友情链接 / 导航菜单表；
- tb_site_setting：旧站点配置表。

四张表在现有 models.py 中均无对应模型，代码里也没有引用；
数据已在迁移前备份。反向迁移不重建（遗留结构，不可逆操作）。
"""
from django.db import migrations


def forwards(apps, schema_editor):
    legacy_tables = ['tb_message', 'tb_footer_link', 'tb_nav_menu', 'tb_site_setting']
    with schema_editor.connection.cursor() as cursor:
        cursor.execute("SHOW TABLES")
        existing = {r[0] for r in cursor.fetchall()}
        for table in legacy_tables:
            if table in existing:
                cursor.execute("DROP TABLE `%s`" % table)


def backwards(apps, schema_editor):
    # 遗留表结构不重建；如需恢复请使用迁移前的备份数据。
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('mall', '0022_customer_unify_user'),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
