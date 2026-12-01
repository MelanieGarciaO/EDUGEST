"""La API solo acepta peticiones que llegan por el proxy de Vercel (cabecera X-Edugest-Proxy)."""

from django.test import RequestFactory, SimpleTestCase, override_settings

from edugest.origen import SoloProxyMiddleware, clave_valida

from .red import ip_cliente

CLAVE = "clave-de-prueba-123"


def _ok(request):
    from django.http import JsonResponse

    return JsonResponse({"ok": True})


@override_settings(PROXY_SECRET=CLAVE, BEHIND_PROXY=True)
class SoloProxyTests(SimpleTestCase):
    def setUp(self):
        self.rf = RequestFactory()
        self.mw = SoloProxyMiddleware(_ok)

    def test_sin_clave_se_rechaza(self):
        r = self.mw(self.rf.get("/api/academic/grados/"))
        self.assertEqual(r.status_code, 403)
        self.assertIn(b"acceso_directo", r.content)

    def test_clave_incorrecta_se_rechaza(self):
        r = self.mw(self.rf.get("/api/academic/grados/", HTTP_X_EDUGEST_PROXY="otra"))
        self.assertEqual(r.status_code, 403)

    def test_con_clave_pasa_y_no_se_guarda_en_cache(self):
        r = self.mw(self.rf.post("/api/security/auth/login/", HTTP_X_EDUGEST_PROXY=CLAVE))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Cache-Control"], "private, no-store")

    def test_salud_y_admin_quedan_libres(self):
        self.assertEqual(self.mw(self.rf.get("/api/health/")).status_code, 200)
        self.assertEqual(self.mw(self.rf.get("/panel/")).status_code, 200)

    @override_settings(PROXY_SECRET="")
    def test_sin_clave_configurada_no_se_exige(self):
        self.assertEqual(self.mw(self.rf.get("/api/academic/grados/")).status_code, 200)
        self.assertFalse(clave_valida(self.rf.get("/", HTTP_X_EDUGEST_PROXY="")))

    def test_ip_real_del_visitante_tras_vercel(self):
        # Vercel escribe la IP del visitante y Render agrega al final la IP de Vercel.
        req = self.rf.get(
            "/api/x/", HTTP_X_EDUGEST_PROXY=CLAVE, HTTP_X_FORWARDED_FOR="190.152.10.20, 76.76.21.9"
        )
        self.mw(req)
        self.assertEqual(ip_cliente(req), "190.152.10.20")

    def test_sin_proxy_se_mantiene_la_regla_anterior(self):
        req = self.rf.get("/api/health/", HTTP_X_FORWARDED_FOR="1.2.3.4, 190.152.10.20")
        self.assertEqual(ip_cliente(req), "190.152.10.20")
