from django.conf import settings
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateRangeField, RangeOperators
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.db.models import F, Func, Q

from apps.core.models import EmpresaScopedModel, TimeStampedModel

rif_validator = RegexValidator(
    regex=r"^[JGVECP]-\d{8}-\d$",
    message="Formato de RIF inválido. Ejemplo: J-12345678-9",
)


class Empresa(TimeStampedModel):
    rif = models.CharField("RIF", max_length=12, unique=True, validators=[rif_validator])
    razon_social = models.CharField("razón social", max_length=200)
    nombre_comercial = models.CharField("nombre comercial", max_length=200, blank=True)
    domicilio_fiscal = models.TextField("domicilio fiscal", blank=True)
    telefono = models.CharField("teléfono", max_length=30, blank=True)
    email = models.EmailField("correo electrónico", blank=True)
    moneda_funcional = models.CharField("moneda funcional", max_length=3, default="VES")
    mes_inicio_ejercicio = models.PositiveSmallIntegerField(
        "mes de inicio del ejercicio",
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(12)],
    )
    activa = models.BooleanField("activa", default=True)

    class Meta:
        db_table = "empresa"
        verbose_name = "empresa"
        verbose_name_plural = "empresas"
        ordering = ["razon_social"]

    def __str__(self):
        return f"{self.razon_social} ({self.rif})"


class UsuarioEmpresa(TimeStampedModel):
    """Membresía de un usuario en una empresa, con su rol."""

    class Rol(models.TextChoices):
        ADMIN = "ADMIN", "Administrador"
        CONTADOR = "CONTADOR", "Contador"
        CONSULTA = "CONSULTA", "Solo consulta"

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="membresias",
        verbose_name="usuario",
    )
    empresa = models.ForeignKey(
        Empresa,
        on_delete=models.CASCADE,
        related_name="membresias",
        verbose_name="empresa",
    )
    rol = models.CharField("rol", max_length=10, choices=Rol.choices, default=Rol.CONSULTA)

    class Meta:
        db_table = "usuario_empresa"
        verbose_name = "usuario de empresa"
        verbose_name_plural = "usuarios de empresa"
        constraints = [
            models.UniqueConstraint(
                fields=["usuario", "empresa"], name="usuario_empresa_unico"
            ),
        ]

    def __str__(self):
        return f"{self.usuario} @ {self.empresa.rif} ({self.get_rol_display()})"


class Periodo(EmpresaScopedModel, TimeStampedModel):
    """Período contable mensual de una empresa (abierto o cerrado)."""

    class Estado(models.TextChoices):
        ABIERTO = "ABIERTO", "Abierto"
        CERRADO = "CERRADO", "Cerrado"

    anio = models.PositiveSmallIntegerField("año")
    mes = models.PositiveSmallIntegerField(
        "mes", validators=[MinValueValidator(1), MaxValueValidator(12)]
    )
    fecha_inicio = models.DateField("fecha de inicio")
    fecha_fin = models.DateField("fecha de fin")
    estado = models.CharField(
        "estado", max_length=10, choices=Estado.choices, default=Estado.ABIERTO
    )
    cerrado_en = models.DateTimeField("cerrado en", null=True, blank=True)
    cerrado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="cerrado por",
    )

    class Meta:
        db_table = "periodo"
        verbose_name = "período"
        verbose_name_plural = "períodos"
        ordering = ["empresa", "-anio", "-mes"]
        constraints = [
            models.UniqueConstraint(
                fields=["empresa", "anio", "mes"], name="periodo_unico_por_empresa"
            ),
            models.CheckConstraint(
                condition=Q(mes__gte=1) & Q(mes__lte=12), name="periodo_mes_valido"
            ),
            models.CheckConstraint(
                condition=Q(fecha_inicio__lte=F("fecha_fin")),
                name="periodo_fechas_coherentes",
            ),
            # Impide períodos con fechas solapadas dentro de la misma empresa.
            # Requiere la extensión btree_gist (ver migración 0001).
            ExclusionConstraint(
                name="periodo_sin_solapes_por_empresa",
                expressions=[
                    ("empresa", RangeOperators.EQUAL),
                    (
                        Func(
                            F("fecha_inicio"),
                            F("fecha_fin"),
                            function="daterange",
                            template="%(function)s(%(expressions)s, '[]')",
                            output_field=DateRangeField(),
                        ),
                        RangeOperators.OVERLAPS,
                    ),
                ],
            ),
        ]

    def __str__(self):
        return f"{self.anio}-{self.mes:02d}"

    @property
    def esta_abierto(self):
        return self.estado == self.Estado.ABIERTO
