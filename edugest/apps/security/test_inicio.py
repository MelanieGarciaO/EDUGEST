"""La raíz del backend presenta la API en JSON en lugar de un 404."""

from django.test import TestCase, override_settings


@override_settings(FRONTEND_URL="https://edugest-kappa.vercel.app", INSTITUCION_NOMBRE="Escuela de prueba")
class InicioTests(TestCase):
    def test_raiz_responde_json(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        datos = r.json()
        self.assertEqual(datos["nombre"], "EduGest API")
        self.assertEqual(datos["estado"], "en línea")
        self.assertEqual(datos["aplicacion"], "https://edugest-kappa.vercel.app")
        self.assertTrue(datos["salud"].endswith("/api/health/"))
        self.assertEqual(datos["institucion"], "Escuela de prueba")
        self.assertIn("Educación General Básica", r.content.decode())  # tildes legibles

    def test_no_expone_configuracion(self):
        texto = self.client.get("/").content.decode()
        for dato in ("admin", "DEBUG", "SECRET", "supabase", "gemini"):
            self.assertNotIn(dato.lower(), texto.lower())

    @override_settings(MAINTENANCE_MODE=True)
    def test_en_mantenimiento(self):
        self.assertEqual(self.client.get("/").json()["estado"], "mantenimiento")

    @override_settings(PROXY_SECRET="clave")
    def test_publica_aunque_la_api_exija_el_proxy(self):
        self.assertEqual(self.client.get("/").status_code, 200)

    def test_solo_lectura(self):
        self.assertEqual(self.client.post("/").status_code, 405)
