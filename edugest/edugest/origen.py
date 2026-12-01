"""
Acceso a la API solo a través del frontend (Vercel).

En producción el navegador no llama directo a Render: llama a /api/ en el dominio de Vercel y
Vercel reenvía la petición a Render agregando la cabecera secreta `X-Edugest-Proxy` (ver
frontend/vercel.json). Así el firewall de Vercel (por ejemplo, «solo Ecuador») también protege
la API, porque quien intente entrar directo a Render no tiene la clave.

- Con PROXY_SECRET vacío (desarrollo, pruebas) no se exige nada.
- /api/health/ queda libre: lo usan el chequeo de salud de Render y los monitores.
- El panel de administración de Django no está bajo /api/ y no se ve afectado.
"""

import hmac

from django.conf import settings
from django.http import JsonResponse

from .sistema import PREFIJO_API, RUTA_SALUD

CABECERA = "HTTP_X_EDUGEST_PROXY"
# Marca que deja el middleware en request.META para que ip_cliente sepa que hubo un salto más.
VIA_PROXY = "edugest.via_proxy"


def clave_valida(request):
    """True si la petición trae la clave del proxy (comparación en tiempo constante)."""
    esperada = settings.PROXY_SECRET
    recibida = request.META.get(CABECERA, "")
    return bool(esperada) and hmac.compare_digest(recibida.encode(), esperada.encode())


class SoloProxyMiddleware:
    """Rechaza con 403 las peticiones a la API que no llegan a través del proxy de Vercel."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if clave_valida(request):
            request.META[VIA_PROXY] = True
        elif (
            settings.PROXY_SECRET
            and request.path.startswith(PREFIJO_API)
            and request.path != RUTA_SALUD
        ):
            return JsonResponse(
                {
                    "code": "acceso_directo",
                    "detail": "El acceso a la API solo está permitido desde el aplicativo.",
                },
                status=403,
            )
        respuesta = self.get_response(request)
        # Las respuestas de la API son por usuario: el CDN no debe guardarlas en caché.
        if request.path.startswith(PREFIJO_API) and not respuesta.has_header("Cache-Control"):
            respuesta["Cache-Control"] = "private, no-store"
        return respuesta
