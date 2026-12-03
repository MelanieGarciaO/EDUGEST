"""
Configuración del proyecto EduGest (carpeta del proyecto: config/).

Todas las variables sensibles o dependientes del entorno se leen desde el
archivo .env ubicado junto a manage.py. Ver .env.example.
"""

from datetime import timedelta
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------------------
# Variables de entorno
# ---------------------------------------------------------------------------
env = environ.Env()
environ.Env.read_env(BASE_DIR / ".env")

# ---------------------------------------------------------------------------
# Núcleo
# ---------------------------------------------------------------------------
SECRET_KEY = env(
    "SECRET_KEY"
)  # Sin valor por defecto: si falta, el proyecto no arranca.
DEBUG = env.bool("DEBUG", default=False)
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])

# Ruta del panel de administración de Django (cámbiala en producción).
ADMIN_URL = env("ADMIN_URL", default="admin/")

# Modo mantenimiento: con True, la API responde 503 y el frontend muestra la pantalla de
# mantenimiento. MAINTENANCE_UNTIL es un texto libre opcional (p. ej. "hoy a las 18:00").
MAINTENANCE_MODE = env.bool("MAINTENANCE_MODE", default=False)
MAINTENANCE_MESSAGE = env(
    "MAINTENANCE_MESSAGE",
    default="Estamos realizando mejoras en EduGest. Volveremos a estar disponibles en breve.",
)
MAINTENANCE_UNTIL = env("MAINTENANCE_UNTIL", default="")
MAINTENANCE_RETRY_SECONDS = env.int("MAINTENANCE_RETRY_SECONDS", default=60)

# Datos legales que muestran la política de privacidad y los términos de uso.
# Al cambiar LEGAL_VERSION, todos los usuarios deben volver a aceptarlos al iniciar sesión.
LEGAL_VERSION = env("LEGAL_VERSION", default="1.0")
LEGAL_VIGENTE_DESDE = env("LEGAL_VIGENTE_DESDE", default="2026-10-21")
INSTITUCION_NOMBRE = env("INSTITUCION_NOMBRE", default="")
INSTITUCION_CIUDAD = env("INSTITUCION_CIUDAD", default="")
INSTITUCION_CORREO_PRIVACIDAD = env("INSTITUCION_CORREO_PRIVACIDAD", default="")
DATOS_PLAZO_CONSERVACION = env("DATOS_PLAZO_CONSERVACION", default="")

# Grados de EGB habilitados (1 a 10). Por defecto, EGB Media: de 5.º (Quinto) a 7.º (Séptimo).
GRADO_MINIMO_HABILITADO = env.int("GRADO_MINIMO_HABILITADO", default=5)
GRADO_MAXIMO_HABILITADO = env.int("GRADO_MAXIMO_HABILITADO", default=7)

# Asignaturas habilitadas (nombres separados por coma; vacío = todas). Otras asignaturas pueden
# existir en la base de datos, pero el aplicativo no las muestra (ver apps/academic/asignaturas.py).
ASIGNATURAS_HABILITADAS = env.list(
    "ASIGNATURAS_HABILITADAS", default=["Lengua y Literatura", "Matemática"]
)

# ---------------------------------------------------------------------------
# Aplicaciones
# ---------------------------------------------------------------------------
DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]

THIRD_PARTY_APPS = [
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",  # Permite invalidar refresh tokens (logout real).
    "corsheaders",
]

LOCAL_APPS = [
    "apps.security",  # Primer módulo: usuarios, roles y autenticación.
    "apps.academic",  # Grados, paralelos, asignaturas, estudiantes.
    "apps.activities",  # Actividades + procesamiento PLN.
    "apps.grades",  # Calificaciones y desempeño.
    "apps.reinforcement",  # Dificultades y planes de refuerzo.
    "apps.notifications",
    "apps.reports",  # Reportes descargables (PDF / Excel) por rol.
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

# Modelo de usuario propio (debe definirse ANTES de la primera migración).
AUTH_USER_MODEL = "security.User"

# ---------------------------------------------------------------------------
# Middleware
# ---------------------------------------------------------------------------
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",  # Antes de CommonMiddleware.
    # API solo a través del proxy de Vercel (si PROXY_SECRET está definido).
    "edugest.origen.SoloProxyMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    # Después de CORS: así la respuesta de mantenimiento también lleva las cabeceras CORS.
    "edugest.sistema.MaintenanceMiddleware",
    "edugest.sistema.ApiErrorMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "edugest.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "edugest.wsgi.application"

# ---------------------------------------------------------------------------
# Base de datos (PostgreSQL)
# ---------------------------------------------------------------------------
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("DB_NAME"),
        "USER": env("DB_USER"),
        "PASSWORD": env("DB_PASSWORD"),
        "HOST": env("DB_HOST", default="localhost"),
        "PORT": env("DB_PORT", default="5432"),
        # 0 = cerrar la conexión en cada petición (seguro con poolers como el de Supabase).
        "CONN_MAX_AGE": env.int("DB_CONN_MAX_AGE", default=0),
        # En servicios en la nube usa DB_SSLMODE=require.
        "OPTIONS": {"sslmode": env("DB_SSLMODE", default="prefer")},
    }
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------------------
# Contraseñas
# ---------------------------------------------------------------------------
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",  # Preferido.
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",  # Respaldo para hashes antiguos.
]

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 10},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# ---------------------------------------------------------------------------
# Django REST Framework
# ---------------------------------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    # Seguro por defecto: todo endpoint exige autenticación salvo que se indique lo contrario.
    "DEFAULT_PERMISSION_CLASSES": ("rest_framework.permissions.IsAuthenticated",),
    "DEFAULT_RENDERER_CLASSES": ("rest_framework.renderers.JSONRenderer",),
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "EXCEPTION_HANDLER": "edugest.sistema.api_exception_handler",
    "PAGE_SIZE": 20,
    # Identifican al cliente por su IP real aunque la app esté detrás del proxy de Render.
    "DEFAULT_THROTTLE_CLASSES": (
        "apps.security.throttles.AnonPorIP",
        "apps.security.throttles.UsuarioPorIP",
    ),
    "DEFAULT_THROTTLE_RATES": {
        "anon": "60/min",
        "user": "300/min",
        "login": "5/min",  # Intentos de inicio de sesión por IP (LoginPorIP).
    },
}

# Intentos FALLIDOS de inicio de sesión por cuenta (sin importar la IP): al llegar al máximo,
# esa cuenta no puede intentar ingresar durante LOGIN_BLOQUEO_MINUTOS. Un ingreso correcto
# reinicia el conteo.
LOGIN_FALLOS_MAX = env.int("LOGIN_FALLOS_MAX", default=10)
LOGIN_BLOQUEO_MINUTOS = env.int("LOGIN_BLOQUEO_MINUTOS", default=15)

# Contadores de intentos (login, recuperación, límites de IA) en la base de datos: no se
# pierden cuando Render reinicia el servicio y se comparten entre procesos. La tabla la crea
# edugest/rls.py después de cada `migrate` (no hace falta ejecutar createcachetable a mano).
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.db.DatabaseCache",
        "LOCATION": "edugest_cache",
    }
}

# La API rechaza (403) a quien no aceptó la versión vigente de los términos, además de la
# pantalla del frontend. Solo las pruebas lo desactivan (edugest/test_settings.py).
TERMINOS_OBLIGATORIOS_API = True

# ---------------------------------------------------------------------------
# JWT
# ---------------------------------------------------------------------------
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(
        minutes=env.int("JWT_ACCESS_MINUTES", default=30)
    ),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=env.int("JWT_REFRESH_DAYS", default=1)),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "ALGORITHM": "HS256",
    "SIGNING_KEY": SECRET_KEY,
    "AUTH_HEADER_TYPES": ("Bearer",),
}

# ---------------------------------------------------------------------------
# CORS / CSRF (frontend React en otro origen)
# ---------------------------------------------------------------------------
CORS_ALLOWED_ORIGINS = env.list(
    "CORS_ALLOWED_ORIGINS",
    default=["http://localhost:3000", "http://localhost:5173"],
)
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[])
# Permite al frontend leer el nombre de los archivos descargados (reportes, plantillas).
CORS_EXPOSE_HEADERS = ["Content-Disposition"]

# ---------------------------------------------------------------------------
# Seguridad HTTP
# ---------------------------------------------------------------------------
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
SECURE_REFERRER_POLICY = "same-origin"

# Actívalos en producción (HTTPS) desde el .env.
SECURE_SSL_REDIRECT = env.bool("SECURE_SSL_REDIRECT", default=False)
SESSION_COOKIE_SECURE = env.bool("SESSION_COOKIE_SECURE", default=not DEBUG)
CSRF_COOKIE_SECURE = env.bool("CSRF_COOKIE_SECURE", default=not DEBUG)
SECURE_HSTS_SECONDS = env.int("SECURE_HSTS_SECONDS", default=0)
SECURE_HSTS_INCLUDE_SUBDOMAINS = SECURE_HSTS_SECONDS > 0
SECURE_HSTS_PRELOAD = False

# Si el despliegue está detrás de un proxy que termina HTTPS (Render, Nginx, etc.).
# También define cómo se obtiene la IP real del cliente (ver apps/security/red.py).
BEHIND_PROXY = env.bool("BEHIND_PROXY", default=False)
# Clave que Vercel agrega en la cabecera X-Edugest-Proxy al reenviar /api/ a Render.
# Vacía: la API acepta peticiones directas (desarrollo). Ver edugest/origen.py.
PROXY_SECRET = env("PROXY_SECRET", default="")
if BEHIND_PROXY:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# ---------------------------------------------------------------------------
# Internacionalización
# ---------------------------------------------------------------------------
LANGUAGE_CODE = "es-ec"
TIME_ZONE = "America/Guayaquil"
USE_I18N = True
USE_TZ = True

# ---------------------------------------------------------------------------
# Archivos estáticos
# ---------------------------------------------------------------------------
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"
    },
}

# ---------------------------------------------------------------------------
# Evidencias de refuerzo (fotos que sube el representante)
# ---------------------------------------------------------------------------
# Con credenciales de Supabase Storage (API compatible con S3) se guardan en un bucket
# PRIVADO; sin ellas, en una carpeta local que NO se publica (fuera de MEDIA_ROOT).
# Las fotos nunca se sirven por URL pública: el backend las entrega solo a quien puede
# ver el plan (ver reinforcement/views.py).
SUPABASE_S3_KEY_ID = env("SUPABASE_S3_KEY_ID", default="")
if SUPABASE_S3_KEY_ID:
    STORAGES["evidencias"] = {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "bucket_name": env("SUPABASE_S3_BUCKET", default="edugest"),
            "endpoint_url": env("SUPABASE_S3_URL"),
            "region_name": env("SUPABASE_S3_REGION"),
            "access_key": SUPABASE_S3_KEY_ID,
            "secret_key": env("SUPABASE_S3_SECRET"),
            "location": "evidencias",
            "addressing_style": "path",
            "signature_version": "s3v4",
            "default_acl": None,
            "file_overwrite": False,
            "querystring_auth": True,
            "querystring_expire": 300,
        },
    }
else:
    STORAGES["evidencias"] = {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
        "OPTIONS": {"location": BASE_DIR / "privado" / "evidencias"},
    }

EVIDENCIA_MAX_MB = env.int("EVIDENCIA_MAX_MB", default=8)
EVIDENCIAS_POR_ACTIVIDAD = env.int("EVIDENCIAS_POR_ACTIVIDAD", default=3)
EVIDENCIA_AUDIO_MAX_MB = env.int("EVIDENCIA_AUDIO_MAX_MB", default=5)  # ~5 min de voz

# Archivos de actividades: PDF del docente y entregas del representante (imágenes o PDF).
ADJUNTO_MAX_MB = env.int("ADJUNTO_MAX_MB", default=10)
ADJUNTOS_POR_ACTIVIDAD = env.int("ADJUNTOS_POR_ACTIVIDAD", default=5)
ENTREGA_MAX_MB = env.int("ENTREGA_MAX_MB", default=10)
ARCHIVOS_POR_ENTREGA = env.int("ARCHIVOS_POR_ENTREGA", default=5)

# Lectura de la indicación docente desde PDF o imagen (apps/activities/lectura_archivos.py).
# El OCR usa Tesseract instalado en el sistema; en Windows indica la ruta en TESSERACT_CMD.
PLN_ARCHIVO_MAX_MB = env.int("PLN_ARCHIVO_MAX_MB", default=10)
PLN_ARCHIVO_MAX_PAGINAS = env.int("PLN_ARCHIVO_MAX_PAGINAS", default=5)
PLN_OCR_IDIOMA = env("PLN_OCR_IDIOMA", default="spa")
PLN_OCR_TIMEOUT = env.int("PLN_OCR_TIMEOUT", default=30)
# Lectura de imágenes y PDF escaneados con IA (Gemini) antes del OCR; si se desactiva o falla,
# se usa Tesseract. Límite propio por docente y hora (aparte del de generación con IA).
PLN_LECTURA_IA = env.bool("PLN_LECTURA_IA", default=True)
PLN_LECTURA_IA_POR_HORA = env.int("PLN_LECTURA_IA_POR_HORA", default=20)
TESSERACT_CMD = env("TESSERACT_CMD", default="")

# Generación de recursos de refuerzo con IA (Google Gemini, clave de Google AI Studio).
# Sin GEMINI_API_KEY la opción aparece deshabilitada y el banco funciona solo en modo manual.
GEMINI_API_KEY = env("GEMINI_API_KEY", default="")
# Principal: Flash-Lite (rápido, lee PDF e imágenes). Si está saturado (503), no responde a
# tiempo (504), agotó su cuota (429) o no existe para la clave (404), se prueban los de respaldo.
GEMINI_MODEL = env("GEMINI_MODEL", default="gemini-3.5-flash-lite")
GEMINI_MODELOS_RESPALDO = env.list("GEMINI_MODELOS_RESPALDO", default=["gemini-3.6-flash", "gemini-3.8-flash"])
# Plazo máximo de respuesta; el SDK también se lo envía a Google (si es corto -> 504).
IA_TIMEOUT_SEGUNDOS = env.int("IA_TIMEOUT_SEGUNDOS", default=150)
# Nivel de razonamiento del modelo (minimal | low | medium | high). Más bajo = más rápido.
IA_NIVEL_RAZONAMIENTO = env("IA_NIVEL_RAZONAMIENTO", default="low")
IA_MAX_RECURSOS_POR_SOLICITUD = env.int("IA_MAX_RECURSOS_POR_SOLICITUD", default=5)
IA_LIMITE_POR_HORA = env.int("IA_LIMITE_POR_HORA", default=10)  # generaciones por usuario
# Material de referencia que el docente adjunta para la IA (diapositivas, guías, fotos).
IA_MATERIAL_MAX_ARCHIVOS = env.int("IA_MATERIAL_MAX_ARCHIVOS", default=3)
IA_MATERIAL_MAX_MB = env.int("IA_MATERIAL_MAX_MB", default=10)  # por archivo
IA_MATERIAL_MAX_PAGINAS = env.int("IA_MATERIAL_MAX_PAGINAS", default=30)  # páginas o diapositivas
IA_MATERIAL_MAX_CARACTERES = env.int("IA_MATERIAL_MAX_CARACTERES", default=15000)  # texto enviado a la IA

# ---------------------------------------------------------------------------
# Correo y notificaciones
# ---------------------------------------------------------------------------
# Desarrollo: los correos se imprimen en la consola. Producción/pruebas reales con Resend:
#   EMAIL_BACKEND=apps.notifications.backends.ResendEmailBackend  y  RESEND_API_KEY=re_...
EMAIL_BACKEND = env("EMAIL_BACKEND", default="django.core.mail.backends.console.EmailBackend")
RESEND_API_KEY = env("RESEND_API_KEY", default="")
RESEND_TIMEOUT_SEGUNDOS = env.int("RESEND_TIMEOUT_SEGUNDOS", default=15)
# Sin dominio verificado en Resend solo se puede usar onboarding@resend.dev, y solo envía
# al correo con el que creaste la cuenta de Resend.
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="EduGest <onboarding@resend.dev>")
EMAIL_HOST = env("EMAIL_HOST", default="")  # solo si se usa SMTP en lugar de Resend
EMAIL_PORT = env.int("EMAIL_PORT", default=587)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = env.bool("EMAIL_USE_TLS", default=True)
# Dirección del frontend: los botones de los correos llevan a ella.
FRONTEND_URL = env("FRONTEND_URL", default="http://localhost:5173")
# Envía los avisos en segundo plano para no retrasar la respuesta (los de seguridad, al momento).
NOTIFICACIONES_ASINCRONAS = env.bool("NOTIFICACIONES_ASINCRONAS", default=True)
# Recuperación de contraseña con código OTP.
RECUPERACION_MINUTOS = env.int("RECUPERACION_MINUTOS", default=10)
RECUPERACION_MAX_INTENTOS = env.int("RECUPERACION_MAX_INTENTOS", default=5)
RECUPERACION_ESPERA_SEGUNDOS = env.int("RECUPERACION_ESPERA_SEGUNDOS", default=60)
# Plazo de la contraseña temporal de bienvenida; al vencer se envía otra al intentar ingresar.
CLAVE_BIENVENIDA_HORAS = env.int("CLAVE_BIENVENIDA_HORAS", default=2)
# Cola de envío de contraseñas temporales (importación masiva de usuarios).
COLA_ACCESOS_ASINCRONA = env.bool("COLA_ACCESOS_ASINCRONA", default=True)
COLA_ACCESOS_PAUSA_SEGUNDOS = env.float("COLA_ACCESOS_PAUSA_SEGUNDOS", default=0.6)  # ~100 correos por minuto
COLA_ACCESOS_MAX_INTENTOS = env.int("COLA_ACCESOS_MAX_INTENTOS", default=3)
COLA_ACCESOS_ESPERA_CUOTA = env.int("COLA_ACCESOS_ESPERA_CUOTA", default=60)  # segundos, si el servicio pide esperar

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "simple": {"format": "[{levelname}] {asctime} {name}: {message}", "style": "{"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "simple"},
    },
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", default="INFO")},
}
