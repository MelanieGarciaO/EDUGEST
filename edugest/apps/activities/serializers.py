from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import serializers

from apps.academic import selectors as academic_selectors
from apps.academic.asignaturas import exigir_habilitada
from apps.academic.models import Asignatura, Paralelo
from apps.grades import scale
from apps.security.models import Role

from . import clock
from .models import SIN_HORA, Actividad, Extraccion
from .signals import actividad_modificada, actividad_publicada

MAX_MATERIALES = 20
MAX_TEXTO = 2000
MIN_DESCRIPCION = 5
# Una fecha más lejana casi siempre es un error de tipeo (2062 en vez de 2026).
MAX_DIAS_ENTREGA = 365


# ---------------------------------------------------------------------------
# Campos con alcance por docente
# ---------------------------------------------------------------------------
class ParaleloDelDocenteField(serializers.PrimaryKeyRelatedField):
    """Solo acepta paralelos donde el docente autenticado tiene una asignación activa."""

    def __init__(self, **kwargs):
        kwargs.setdefault("queryset", Paralelo.objects.none())
        kwargs.setdefault(
            "error_messages",
            {"does_not_exist": "No impartes clases en ese paralelo o no existe."},
        )
        super().__init__(**kwargs)

    def get_queryset(self):
        user = self.context["request"].user
        return Paralelo.objects.filter(
            is_active=True, asignaciones__docente=user, asignaciones__is_active=True
        ).distinct()


class ExtraccionDelDocenteField(serializers.PrimaryKeyRelatedField):
    """Solo acepta extracciones propias que aún no se han convertido en actividad."""

    def __init__(self, **kwargs):
        kwargs.setdefault("queryset", Extraccion.objects.none())
        kwargs.setdefault(
            "error_messages",
            {"does_not_exist": "La extracción no existe o ya fue utilizada."},
        )
        super().__init__(**kwargs)

    def get_queryset(self):
        user = self.context["request"].user
        return Extraccion.objects.filter(docente=user, actividad__isnull=True)


# ---------------------------------------------------------------------------
# Utilidades de validación
# ---------------------------------------------------------------------------
def limpiar_materiales(valores):
    """Recorta espacios, descarta vacíos y elimina repetidos conservando el orden."""
    limpios, vistos = [], set()
    for valor in valores:
        item = " ".join(valor.split())
        if item and item.lower() not in vistos:
            vistos.add(item.lower())
            limpios.append(item)
    return limpios


def validar_fecha_futura(valor):
    hoy = timezone.localdate()
    if valor < hoy:
        raise serializers.ValidationError("La fecha de entrega no puede ser anterior a hoy.")
    limite = hoy + timedelta(days=MAX_DIAS_ENTREGA)
    if valor > limite:
        raise serializers.ValidationError(
            f"La fecha de entrega no puede ser posterior al {limite:%d/%m/%Y} (un año desde hoy). Revisa el año."
        )
    return valor


def descripcion_field(**kwargs):
    return serializers.CharField(
        min_length=MIN_DESCRIPCION,
        max_length=MAX_TEXTO,
        error_messages={"min_length": f"Describe la actividad con al menos {MIN_DESCRIPCION} caracteres."},
        **kwargs,
    )


def validar_hora_no_pasada(fecha, hora):
    """Si la entrega es hoy y se fija una hora, esa hora no puede haber pasado ya."""
    if hora != SIN_HORA and fecha == timezone.localdate() and hora <= clock.hora_actual():
        raise serializers.ValidationError({"hora_entrega": "La hora de entrega de hoy ya pasó."})


def hora_field(**kwargs):
    """Hora opcional: vacía o nula equivale a 00:00 (sin hora específica)."""
    return serializers.TimeField(required=False, allow_null=True, **kwargs)


def materiales_field():
    return serializers.ListField(
        child=serializers.CharField(max_length=100, allow_blank=True),
        required=False,
        max_length=MAX_MATERIALES,
    )


def destinatarios_de_evaluacion(asignacion):
    """
    Estudiantes a los que irá una evaluación de refuerzo en esa asignación. Si no hay
    ninguno, la evaluación no se puede publicar.
    """
    from apps.reinforcement.selectors import estudiantes_para_evaluacion

    estudiantes = list(estudiantes_para_evaluacion(asignacion.paralelo_id, asignacion.asignatura_id))
    if not estudiantes:
        raise serializers.ValidationError({
            "es_evaluacion_refuerzo": (
                f"Ningún estudiante de {asignacion.paralelo.nombre_completo} tiene un plan de refuerzo de "
                f"{asignacion.asignatura.nombre} completado y pendiente de evaluación. La evaluación de "
                "refuerzo es solo para quienes cumplieron el 100 % de su plan."
            )
        })
    return estudiantes


# ---------------------------------------------------------------------------
# Lectura
# ---------------------------------------------------------------------------
class ActividadSerializer(serializers.ModelSerializer):
    asignatura = serializers.IntegerField(source="asignacion.asignatura_id", read_only=True)
    asignatura_nombre = serializers.CharField(source="asignacion.asignatura.nombre", read_only=True)
    paralelo = serializers.IntegerField(source="asignacion.paralelo_id", read_only=True)
    paralelo_nombre = serializers.CharField(
        source="asignacion.paralelo.nombre_completo", read_only=True
    )
    docente = serializers.IntegerField(source="asignacion.docente_id", read_only=True)
    docente_nombre = serializers.CharField(source="asignacion.docente.full_name", read_only=True)
    vigencia = serializers.SerializerMethodField()
    notas = serializers.SerializerMethodField()
    adjuntos = serializers.SerializerMethodField()
    destinatarios = serializers.SerializerMethodField()

    class Meta:
        model = Actividad
        fields = (
            "id",
            "asignatura",
            "asignatura_nombre",
            "paralelo",
            "paralelo_nombre",
            "docente",
            "docente_nombre",
            "descripcion",
            "fecha_entrega",
            "hora_entrega",
            "materiales",
            "tema",
            "es_evaluacion_refuerzo",
            "destinatarios",
            "modalidad_entrega",
            "adjuntos",
            "estado",
            "vigencia",
            "created_at",
            "updated_at",
            "cancelada_en",
            "notas",
        )
        read_only_fields = fields

    def get_vigencia(self, obj):
        return obj.vigencia()

    def get_destinatarios(self, obj):
        """
        Evaluación de refuerzo: a quién va dirigida. El representante solo ve a sus
        estudiantes; en una actividad normal la lista va vacía (es para todo el paralelo).
        """
        if not obj.es_evaluacion_refuerzo:
            return []
        qs = obj.destinatarios.all()
        request = self.context.get("request")
        if request and request.user.role == Role.REPRESENTANTE:
            qs = qs.filter(representante=request.user)
        return [
            {"id": e.id, "nombre": e.full_name}
            for e in sorted(qs, key=lambda e: (e.last_name, e.first_name))
        ]

    def get_adjuntos(self, obj):
        """PDF del docente (instrucciones, rúbrica, taller). Se descargan por la API."""
        return [
            {"id": a.id, "nombre": a.nombre, "tamano": a.tamano, "created_at": a.created_at}
            for a in obj.adjuntos.all()
        ]

    def get_notas(self, obj):
        """
        Notas de la actividad que puede ver el representante (solo de sus estudiantes).
        Para otros roles es None: el docente las consulta en «Calificar».
        La vista las precarga en `notas_representante` para evitar una consulta por fila.
        """
        notas = getattr(obj, "notas_representante", None)
        if notas is None:
            return None
        return [
            {
                "estudiante": c.estudiante_id,
                "estudiante_nombre": c.estudiante.full_name,
                "tema_nombre": c.tema.nombre,
                "valor": str(c.valor),
                "observacion": c.observacion,
                "nivel": scale.nivel_cualitativo(c.valor),
                "nivel_nombre": scale.nombre_nivel(scale.nivel_cualitativo(c.valor)),
                "fecha": c.updated_at,
            }
            for c in notas
        ]


# ---------------------------------------------------------------------------
# Vista previa (PLN)
# ---------------------------------------------------------------------------
class PrevisualizarSerializer(serializers.Serializer):
    paralelo = ParaleloDelDocenteField()
    texto = serializers.CharField(min_length=3, max_length=MAX_TEXTO)


class GenerarContenidoSerializer(serializers.Serializer):
    """Datos para que la IA redacte el contenido de la actividad (ejercicios, preguntas, lectura)."""

    paralelo = ParaleloDelDocenteField()
    asignatura = serializers.PrimaryKeyRelatedField(queryset=Asignatura.objects.all())
    texto = serializers.CharField(max_length=MAX_TEXTO)
    tema = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    cantidad = serializers.IntegerField(min_value=1, max_value=15, required=False, allow_null=True)

    def validate_asignatura(self, asignatura):
        return exigir_habilitada(asignatura)

    def validate(self, attrs):
        user = self.context["request"].user
        if not academic_selectors.docente_imparte(user, attrs["paralelo"].id, attrs["asignatura"].id):
            raise serializers.ValidationError({"asignatura": "No impartes esa asignatura en el paralelo elegido."})
        return attrs


# ---------------------------------------------------------------------------
# Publicación
# ---------------------------------------------------------------------------
class ActividadCrearSerializer(serializers.Serializer):
    paralelo = ParaleloDelDocenteField()
    asignatura = serializers.PrimaryKeyRelatedField(
        queryset=Asignatura.objects.filter(is_active=True),
        error_messages={"does_not_exist": "La asignatura no existe o está inactiva."},
    )
    descripcion = descripcion_field()
    fecha_entrega = serializers.DateField(validators=[validar_fecha_futura])
    hora_entrega = hora_field()
    materiales = materiales_field()
    tema = serializers.CharField(max_length=150, required=False, allow_blank=True)
    es_evaluacion_refuerzo = serializers.BooleanField(required=False, default=False)
    modalidad_entrega = serializers.ChoiceField(
        choices=Actividad.ModalidadEntrega.choices,
        required=False,
        default=Actividad.ModalidadEntrega.PRESENCIAL,
    )
    extraccion = ExtraccionDelDocenteField(required=False, allow_null=True)

    def validate_asignatura(self, value):
        return exigir_habilitada(value)

    def validate_materiales(self, value):
        return limpiar_materiales(value)

    def validate_tema(self, value):
        return " ".join(value.split())

    def validate(self, attrs):
        attrs["hora_entrega"] = attrs.get("hora_entrega") or SIN_HORA
        validar_hora_no_pasada(attrs["fecha_entrega"], attrs["hora_entrega"])
        user = self.context["request"].user
        asignacion = academic_selectors.asignaciones_activas_de(
            user, paralelo=attrs["paralelo"], asignatura=attrs["asignatura"]
        ).first()
        if asignacion is None:
            raise serializers.ValidationError(
                {"asignatura": "No impartes esa asignatura en este paralelo."}
            )
        extraccion = attrs.get("extraccion")
        if extraccion is not None and extraccion.paralelo_id != attrs["paralelo"].id:
            raise serializers.ValidationError(
                {"extraccion": "La extracción corresponde a otro paralelo."}
            )
        attrs["asignacion"] = asignacion
        if attrs.get("es_evaluacion_refuerzo"):
            attrs["destinatarios"] = destinatarios_de_evaluacion(asignacion)
        return attrs

    def create(self, validated_data):
        extraccion = validated_data.get("extraccion")
        try:
            with transaction.atomic():
                actividad = Actividad.objects.create(
                    asignacion=validated_data["asignacion"],
                    creada_por=self.context["request"].user,
                    descripcion=validated_data["descripcion"].strip(),
                    fecha_entrega=validated_data["fecha_entrega"],
                    hora_entrega=validated_data["hora_entrega"],
                    materiales=validated_data.get("materiales", []),
                    tema=validated_data.get("tema", ""),
                    es_evaluacion_refuerzo=validated_data.get("es_evaluacion_refuerzo", False),
                    modalidad_entrega=validated_data.get(
                        "modalidad_entrega", Actividad.ModalidadEntrega.PRESENCIAL
                    ),
                    texto_original=extraccion.texto_original if extraccion else "",
                    extraccion=extraccion,
                )
                if validated_data.get("destinatarios"):
                    actividad.destinatarios.set(validated_data["destinatarios"])
        except IntegrityError:
            # Dos publicaciones simultáneas con la misma extracción.
            raise serializers.ValidationError(
                {"extraccion": "La extracción ya fue utilizada."}
            )
        transaction.on_commit(
            lambda: actividad_publicada.send(sender=Actividad, actividad=actividad)
        )
        return actividad

    def to_representation(self, instance):
        return ActividadSerializer(instance, context=self.context).data


# ---------------------------------------------------------------------------
# Edición
# ---------------------------------------------------------------------------
class ActividadEditarSerializer(serializers.ModelSerializer):
    """Solo se pueden editar estos campos; el paralelo y la asignatura no cambian."""

    descripcion = descripcion_field(required=False)
    fecha_entrega = serializers.DateField(required=False, validators=[validar_fecha_futura])
    hora_entrega = hora_field()
    materiales = materiales_field()
    tema = serializers.CharField(max_length=150, required=False, allow_blank=True)

    class Meta:
        model = Actividad
        fields = (
            "descripcion",
            "fecha_entrega",
            "hora_entrega",
            "materiales",
            "tema",
            "es_evaluacion_refuerzo",
            "modalidad_entrega",
        )

    def validate_materiales(self, value):
        return limpiar_materiales(value)

    def validate_tema(self, value):
        return " ".join(value.split())

    def validate(self, attrs):
        actividad = self.instance
        if (
            attrs.get("modalidad_entrega") == Actividad.ModalidadEntrega.PRESENCIAL
            and actividad.modalidad_entrega == Actividad.ModalidadEntrega.APP
            and actividad.archivos_entrega.exists()
        ):
            raise serializers.ValidationError(
                {"modalidad_entrega": "Ya hay entregas subidas en la app; no se puede cambiar a presencial."}
            )
        if actividad.estado == Actividad.Estado.CANCELADA:
            raise serializers.ValidationError("No se puede editar una actividad cancelada.")
        if actividad.vencida():
            raise serializers.ValidationError(
                "No se puede editar una actividad cuyo plazo de entrega ya venció."
            )
        cambia_evaluacion = (
            "es_evaluacion_refuerzo" in attrs
            and attrs["es_evaluacion_refuerzo"] != actividad.es_evaluacion_refuerzo
        )
        if cambia_evaluacion:
            if actividad.calificaciones.exists():
                raise serializers.ValidationError({
                    "es_evaluacion_refuerzo": "La actividad ya tiene notas: no se puede cambiar si es una evaluación de refuerzo."
                })
            if attrs["es_evaluacion_refuerzo"]:
                attrs["destinatarios"] = destinatarios_de_evaluacion(actividad.asignacion)
        if "hora_entrega" in attrs:
            attrs["hora_entrega"] = attrs["hora_entrega"] or SIN_HORA
        # Se valida el resultado final: la fecha y la hora que quedarían tras la edición.
        validar_hora_no_pasada(
            attrs.get("fecha_entrega", actividad.fecha_entrega),
            attrs.get("hora_entrega", actividad.hora_entrega),
        )
        return attrs

    def update(self, instance, validated_data):
        destinatarios = validated_data.pop("destinatarios", None)
        if "es_evaluacion_refuerzo" in validated_data and validated_data["es_evaluacion_refuerzo"] != instance.es_evaluacion_refuerzo:
            # Activar: solo para quienes completaron su plan. Desactivar: vuelve a ser de todo el paralelo.
            instance.destinatarios.set(destinatarios or [])
        if "descripcion" in validated_data:
            validated_data["descripcion"] = validated_data["descripcion"].strip()
        cambios = [
            campo for campo, valor in validated_data.items() if getattr(instance, campo) != valor
        ]
        if not cambios:
            return instance
        for campo in cambios:
            setattr(instance, campo, validated_data[campo])
        instance.save()
        transaction.on_commit(
            lambda: actividad_modificada.send(
                sender=Actividad, actividad=instance, campos=cambios
            )
        )
        return instance

    def to_representation(self, instance):
        return ActividadSerializer(instance, context=self.context).data
