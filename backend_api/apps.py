from django.apps import AppConfig


class BackendApiConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "backend_api"
    verbose_name = "后端API"

    def ready(self):
        from . import signals

        return signals

