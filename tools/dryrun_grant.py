import os, sys, django
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "blog.settings")
django.setup()

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission

U = get_user_model()
for u in U.objects.filter(is_staff=True):
    print(f"user={u.username} email={u.email} super={u.is_superuser} active={u.is_active}")

kuang = U.objects.filter(username="kuang").first()
if kuang:
    print("\n=== kuang current direct perms ===")
    for p in kuang.user_permissions.all():
        print(" ", p.content_type.app_label, p.codename)

    # 拟授予：home + mall 业务模型的 view/add/change/delete
    target = Permission.objects.filter(content_type__app_label__in=["home", "mall"])
    grant = [p for p in target if p.codename in ("view", "add", "change", "delete") or p.codename.startswith(("view_", "add_", "change_", "delete_"))]
    existing = set(kuang.user_permissions.values_list("id", flat=True))
    missing = [p for p in grant if p.id not in existing]
    print(f"\n=== 拟补齐权限 {len(missing)} 条（home/mall 业务模型）===")
    for p in sorted(missing, key=lambda x: (x.content_type.app_label, x.codename)):
        print(" ", p.content_type.app_label, p.codename)
