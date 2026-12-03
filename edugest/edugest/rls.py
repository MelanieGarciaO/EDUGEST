"""
RLS en Supabase: la API automática de Supabase (Data API) expone las tablas del esquema
public. EduGest no la usa (Django se conecta directo como dueño de las tablas, y el dueño
no está sujeto a RLS), así que se activa RLS sin políticas: esa API no ve ni cambia nada.
Se aplica tras cada `migrate`, también a las tablas nuevas. En otras bases no hace nada.
"""

from django.db import connections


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
