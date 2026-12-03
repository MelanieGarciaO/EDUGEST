from django.apps import AppConfig


class SecurityConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.security"
    label = "security"
    verbose_name = "Seguridad"

    def ready(self):
        from django.db.models.signals import post_migrate

        from edugest.rls import activar_rls

        post_migrate.connect(activar_rls, sender=self, dispatch_uid="edugest-activar-rls")
