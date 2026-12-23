import os, sys, django
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "blog.settings")
django.setup()

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission

U = get_user_model()
print("=== staff users ===")
for u in U.objects.filter(is_staff=True):
    groups = [g.name for g in u.groups.all()]
    direct = [p.codename for p in u.user_permissions.all()]
    print(f"user={u.username} super={u.is_superuser} active={u.is_active} groups={groups} direct_perms={len(direct)}")
    for c in direct:
        print("   direct:", c)

print("=== groups ===")
for g in Group.objects.all():
    perms = [p.codename for p in g.permissions.all()]
    print(f"group={g.name} perms={perms}")

print("=== all permissions by app ===")
for p in Permission.objects.select_related("content_type").order_by("content_type__app_label", "codename"):
    print(f"{p.content_type.app_label}.{p.codename}")
