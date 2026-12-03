"""Los contadores de intentos se guardan en la base de datos (no se pierden al reiniciar)."""

from django.core.cache import caches
from django.db import connection
from django.test import TestCase

from . import recuperacion
from .recuperacion import DemasiadasSolicitudes

CORREO = "docente.ficticio@ejemplo.ec"


class CacheEnBaseDeDatosTests(TestCase):
    def test_la_cache_usa_la_tabla_de_la_base(self):
        self.assertEqual(type(caches["default"]).__name__, "DatabaseCache")
        self.assertIn("edugest_cache", connection.introspection.table_names())

    def test_la_tabla_de_cache_tiene_rls(self):
        with connection.cursor() as cursor:
            cursor.execute("SELECT rowsecurity FROM pg_tables WHERE tablename = 'edugest_cache'")
            self.assertTrue(cursor.fetchone()[0])

    def test_el_contador_de_fallos_queda_en_la_base(self):
        for _ in range(10):
            recuperacion.registrar_fallo_login(CORREO)
        # El contador está en la tabla (no en la memoria del proceso): otro proceso o un
        # reinicio lo leen igual.
        with connection.cursor() as cursor:
            cursor.execute("SELECT count(*) FROM edugest_cache WHERE cache_key LIKE %s", ["%login:fallos:%"])
            self.assertEqual(cursor.fetchone()[0], 1)
        with self.assertRaises(DemasiadasSolicitudes):
            recuperacion.comprobar_bloqueo_login(CORREO)

    def test_un_ingreso_correcto_limpia_el_contador(self):
        recuperacion.registrar_fallo_login(CORREO)
        recuperacion.limpiar_fallos_login(CORREO)
        recuperacion.comprobar_bloqueo_login(CORREO)  # no lanza
