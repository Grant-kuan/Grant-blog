import os, sys, django
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "blog.settings")
django.setup()
from django.db import connection

LEGACY = ["0009_message_board", "0010_message_user"]
cur = connection.cursor()
cur.execute(
    "select name from django_migrations where app='home' and name in (%s, %s)",
    LEGACY,
)
before = [r[0] for r in cur.fetchall()]
print("legacy records before:", before)

cur.execute(
    "delete from django_migrations where app='home' and name in (%s, %s)",
    LEGACY,
)
print("deleted rows:", cur.rowcount)

cur.execute(
    "select name from django_migrations where app='home' order by name"
)
print("home migrations after:", [r[0] for r in cur.fetchall()])
