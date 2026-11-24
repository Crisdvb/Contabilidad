from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.core.models import EmpresaScopedModel, TimeStampedModel


class TipoComprobante(models.TextChoices):
    INGRESO = "INGRESO", "Ingreso"
    EGRESO = "EGRESO", "Egreso"
    DIARIO = "DIARIO", "Diario"


class Comprobante(EmpresaScopedModel, TimeStampedModel):
    """Cabecera de un comprobante contable (asiento).

    Ciclo de vida: BORRADOR -> CONTABILIZADO -> ANULADO. El número se asigna
    al contabilizar (``Correlativo``) y es único por empresa, tipo y año.
    Las reglas viven en ``apps.comprobantes.services``.
    """

    Tipo = TipoComprobante

    class Estado(models.TextChoices):
        BORRADOR = "BORRADOR", "Borrador"
        CONTABILIZADO = "CONTABILIZADO", "Contabilizado"
        ANULADO = "ANULADO", "Anulado"

    periodo = models.ForeignKey(
        "empresas.Periodo",
        on_delete=models.PROTECT,
        related_name="comprobantes",
        verbose_name="período",
    )
    tipo = models.CharField("tipo", max_length=10, choices=TipoComprobante.choices)
    anio = models.PositiveSmallIntegerField("año de numeración")
    numero = models.PositiveIntegerField("número", null=True, blank=True)
    fecha = models.DateField("fecha")
    glosa = models.CharField("glosa", max_length=255)
    estado = models.CharField(
        "estado", max_length=15, choices=Estado.choices, default=Estado.BORRADOR
    )
    creado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="creado por",
    )
    contabilizado_en = models.DateTimeField("contabilizado en", null=True, blank=True)
    anulado_en = models.DateTimeField("anulado en", null=True, blank=True)
    motivo_anulacion = models.CharField("motivo de anulación", max_length=255, blank=True)

    class Meta:
        db_table = "comprobante"
        verbose_name = "comprobante"
        verbose_name_plural = "comprobantes"
        ordering = ["-fecha", "-id"]
        constraints = [
            # En PostgreSQL los NULL no colisionan: los borradores sin número no chocan.
            models.UniqueConstraint(
                fields=["empresa", "tipo", "anio", "numero"],
                name="comprobante_numero_unico",
            ),
            models.CheckConstraint(
                condition=Q(estado="BORRADOR") | Q(numero__isnull=False),
                name="comprobante_numero_requerido_si_no_borrador",
            ),
        ]
        indexes = [
            models.Index(fields=["empresa", "fecha"], name="comprobante_empresa_fecha_idx"),
            models.Index(fields=["empresa", "estado"], name="comprobante_empresa_estado_idx"),
        ]

    def __str__(self):
        if self.numero is None:
            return f"{self.get_tipo_display()} (borrador #{self.pk})"
        return f"{self.get_tipo_display()} {self.anio}-{self.numero:06d}"

    @property
    def es_borrador(self):
        return self.estado == self.Estado.BORRADOR


class DetalleComprobante(TimeStampedModel):
    """Línea de un comprobante: un movimiento al debe o al haber de una cuenta."""

    comprobante = models.ForeignKey(
        Comprobante,
        on_delete=models.CASCADE,
        related_name="detalles",
        verbose_name="comprobante",
    )
    cuenta = models.ForeignKey(
        "cuentas.Cuenta",
        on_delete=models.PROTECT,
        related_name="detalles",
        verbose_name="cuenta",
    )
    debe = models.DecimalField("debe", max_digits=18, decimal_places=2, default=0)
    haber = models.DecimalField("haber", max_digits=18, decimal_places=2, default=0)
    glosa = models.CharField("glosa", max_length=255, blank=True)

    class Meta:
        db_table = "detalle_comprobante"
        verbose_name = "detalle de comprobante"
        verbose_name_plural = "detalles de comprobante"
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(debe__gte=0)
                    & Q(haber__gte=0)
                    & ((Q(debe__gt=0) & Q(haber=0)) | (Q(debe=0) & Q(haber__gt=0)))
                ),
                name="detalle_un_solo_lado_positivo",
            ),
        ]

    def __str__(self):
        return f"{self.cuenta.codigo} D:{self.debe} H:{self.haber}"


class Correlativo(EmpresaScopedModel):
    """Último número asignado por empresa, tipo y año (se bloquea con select_for_update)."""

    tipo = models.CharField("tipo", max_length=10, choices=TipoComprobante.choices)
    anio = models.PositiveSmallIntegerField("año")
    ultimo_numero = models.PositiveIntegerField("último número", default=0)

    class Meta:
        db_table = "correlativo"
        verbose_name = "correlativo"
        verbose_name_plural = "correlativos"
        constraints = [
            models.UniqueConstraint(
                fields=["empresa", "tipo", "anio"], name="correlativo_unico"
            ),
        ]

    def __str__(self):
        return f"{self.tipo} {self.anio}: {self.ultimo_numero}"
