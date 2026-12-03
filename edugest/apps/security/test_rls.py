"""RLS activado en todas las tablas de public (Supabase Data API sin acceso)."""

from django.db import connection
from django.test import TestCase

from apps.academic.models import Grado
from edugest.rls import activar_rls


def tablas_sin_rls():
    with connection.cursor() as cursor:
        cursor.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'public' AND NOT rowsecurity")
        return [fila[0] for fila in cursor.fetchall()]


class RLSTests(TestCase):
    def test_tras_migrate_ninguna_tabla_queda_sin_rls(self):
        self.assertEqual(tablas_sin_rls(), [])

    def test_tabla_nueva_queda_protegida(self):
        with connection.cursor() as cursor:
            cursor.execute("CREATE TABLE public.tabla_prueba_rls (id int)")
        self.assertEqual(tablas_sin_rls(), ["tabla_prueba_rls"])
        activar_rls()
        self.assertEqual(tablas_sin_rls(), [])

    def test_la_app_sigue_leyendo_y_escribiendo(self):
        # Django se conecta como dueño de las tablas: RLS sin políticas no le afecta.
        Grado.objects.create(nombre="Prueba RLS", orden=99)
        self.assertTrue(Grado.objects.filter(nombre="Prueba RLS").exists())
