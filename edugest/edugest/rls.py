"""
RLS en Supabase: la API automática de Supabase (Data API) expone las tablas del esquema
public. EduGest no la usa (Django se conecta directo como dueño de las tablas, y el dueño
no está sujeto a RLS), así que se activa RLS sin políticas: esa API no ve ni cambia nada.
Se aplica tras cada `migrate`, también a las tablas nuevas. En otras bases no hace nada.

También crea, tras cada `migrate`, la tabla de la caché en base de datos (CACHES en
settings.py), para no depender de ejecutar `createcachetable` a mano.
"""

from django.core.management import call_command
from django.db import connections


def crear_tabla_cache(using="default", **kwargs):
    """Crea la tabla de CACHES si no existe (si ya existe, no hace nada)."""
    call_command("createcachetable", database=using, verbosity=0)


def activar_rls(using="default", **kwargs):
    conexion = connections[using]
    if conexion.vendor != "postgresql":
        return
    with conexion.cursor() as cursor:
        cursor.execute(
            "SELECT format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', tablename) "
            "FROM pg_tables WHERE schemaname = 'public' AND NOT rowsecurity"
        )
        for (sentencia,) in cursor.fetchall():
            cursor.execute(sentencia)
