from django.db import models
from django.db.models import F, Q

from apps.core.models import EmpresaScopedModel, TimeStampedModel


class Cuenta(EmpresaScopedModel, TimeStampedModel):
    """Cuenta del plan de cuentas. Jerarquía autorreferenciada por empresa.

    Las reglas de negocio (herencia de tipo, jerarquía, imputabilidad) viven en
    ``apps.cuentas.services``; el modelo solo garantiza la integridad de datos.
    """

    class Tipo(models.TextChoices):
        ACTIVO = "ACTIVO", "Activo"
        PASIVO = "PASIVO", "Pasivo"
        PATRIMONIO = "PATRIMONIO", "Patrimonio"
        INGRESO = "INGRESO", "Ingreso"
        COSTO = "COSTO", "Costo"
        GASTO = "GASTO", "Gasto"

    class Naturaleza(models.TextChoices):
        DEUDORA = "DEUDORA", "Deudora"
        ACREEDORA = "ACREEDORA", "Acreedora"

    codigo = models.CharField("código", max_length=20)
    nombre = models.CharField("nombre", max_length=150)
    padre = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="hijas",
        verbose_name="cuenta padre",
    )
    tipo = models.CharField("tipo", max_length=10, choices=Tipo.choices)
    naturaleza = models.CharField(
        "naturaleza", max_length=10, choices=Naturaleza.choices
    )
    nivel = models.PositiveSmallIntegerField("nivel", default=1, editable=False)
    acepta_movimientos = models.BooleanField(
        "acepta movimientos",
        default=False,
        help_text="Solo las cuentas imputables (hojas) pueden recibir asientos.",
    )
    activa = models.BooleanField("activa", default=True)

    class Meta:
        db_table = "cuenta"
        verbose_name = "cuenta"
        verbose_name_plural = "cuentas"
        ordering = ["empresa", "codigo"]
        constraints = [
            models.UniqueConstraint(
                fields=["empresa", "codigo"], name="cuenta_codigo_unico_por_empresa"
            ),
            models.CheckConstraint(
                condition=~Q(padre=F("id")), name="cuenta_padre_distinto_de_si_misma"
            ),
        ]
        indexes = [
            models.Index(fields=["empresa", "tipo"], name="cuenta_empresa_tipo_idx"),
            models.Index(fields=["empresa", "padre"], name="cuenta_empresa_padre_idx"),
        ]

    def __str__(self):
        return f"{self.codigo} - {self.nombre}"
