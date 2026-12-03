from django.apps import AppConfig


class SecurityConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.security"
    label = "security"
    verbose_name = "Seguridad"

    def ready(self):
        from django.db.models.signals import post_migrate

        from edugest.rls import activar_rls, crear_tabla_cache

        # Primero la tabla de la caché, para que activar_rls también la proteja.
        post_migrate.connect(crear_tabla_cache, sender=self, dispatch_uid="edugest-tabla-cache")
        post_migrate.connect(activar_rls, sender=self, dispatch_uid="edugest-activar-rls")
