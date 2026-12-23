from django.contrib import admin

print("=== registered admin models ===")
for a in admin.site._registry.values():
    m = getattr(a, "model", None)
    if m is not None:
        print(m._meta.app_label, m.__name__)
    else:
        print("(no model)", a.__class__.__name__)
