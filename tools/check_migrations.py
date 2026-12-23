import os, sys, django
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "blog.settings")
django.setup()
from django.db import connection
cur = connection.cursor()
for app in ("home", "mall"):
    cur.execute("select name from django_migrations where app=%s order by name", [app])
    rows = [r[0] for r in cur.fetchall()]
    print(f"=== {app} ({len(rows)}) ===")
    for r in rows:
        print(r)
