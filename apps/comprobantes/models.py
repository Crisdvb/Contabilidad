"""Comprobantes contables.

Las tablas replican la estructura de SQL Server (``Contab.Comprobante`` y
``Contab.ComprobanteDetalle``): los nombres de columna (``db_column``) son los
originales para facilitar la migración de datos. Los atributos de Python usan
snake_case. Diferencias deliberadas respecto a SQL Server:

* Clave primaria simple ``id`` (Django 5.2 no admite FK hacia claves compuestas);
  la clave original se conserva como restricción única.
* ``ComprobanteDetalle`` agrega la columna ``comprobante_id`` (FK a ``id``); la
  columna original ``ConsecutivoComprobante`` guarda el ``Consecutivo`` del padre.
* Las fechas de negocio son ``date`` (en SQL Server eran ``smalldatetime``).
"""

from decimal import Decimal

from django.db import models
from django.db.models import Q

from apps.core.models import EmpresaQuerySet

MONTO = {"max_digits": 30, "decimal_places": 5}


class Comprobante(models.Model):
    """Cabecera de un comprobante (tabla ``Comprobante``)."""

    class Estado(models.TextChoices):
        BORRADOR = "B", "Borrador"
        CONTABILIZADO = "C", "Contabilizado"
        ANULADO = "A", "Anulado"

    empresa = models.ForeignKey(
        "empresas.Empresa", on_delete=models.PROTECT, related_name="comprobantes",
        db_column="ConsecutivoCompania", verbose_name="compañía",
    )
    periodo = models.ForeignKey(
        "empresas.Periodo", on_delete=models.PROTECT, related_name="comprobantes",
        db_column="ConsecutivoPeriodo", verbose_name="período",
    )
    consecutivo = models.IntegerField("consecutivo", db_column="Consecutivo")
    numero = models.CharField("número", max_length=8, db_column="Numero")
    estado = models.CharField(
        "status", max_length=1, choices=Estado.choices, default=Estado.CONTABILIZADO,
        db_column="StatusComprobante",
    )
    fecha = models.DateField("fecha", null=True, blank=True, db_column="Fecha")
    descripcion = models.CharField(
        "descripción", max_length=160, null=True, blank=True, db_column="Descripcion"
    )
    total_debe = models.DecimalField(
        "total debe", null=True, blank=True, db_column="TotalDebe", **MONTO
    )
    total_haber = models.DecimalField(
        "total haber", null=True, blank=True, db_column="TotalHaber", **MONTO
    )
    tipo_asiento_modificable = models.CharField(
        max_length=1, default="S", db_column="TipoAsientoModificable"
    )
    generado_por = models.IntegerField(null=True, blank=True, db_column="GeneradoPor")
    consecutivo_lote = models.IntegerField(null=True, blank=True, db_column="ConsecutivoLote")
    no_documento_origen = models.CharField(
        max_length=40, null=True, blank=True, db_column="NoDocumentoOrigen"
    )
    consecutivo_doc_origen = models.IntegerField(
        null=True, blank=True, db_column="ConsecutivoDocOrigen"
    )
    fue_modificado = models.CharField(max_length=1, default="N", db_column="FueModificado")
    viene_de_conversion_info2000 = models.CharField(
        max_length=1, default="N", db_column="VieneDeConversionINFO2000"
    )
    es_comprobante_niif = models.CharField(
        max_length=1, default="N", db_column="EsComprobanteNiif"
    )
    nombre_operador = models.CharField(
        max_length=20, null=True, blank=True, db_column="NombreOperador"
    )
    fecha_ultima_modificacion = models.DateTimeField(
        null=True, blank=True, db_column="FechaUltimaModificacion"
    )
    fld_time_stamp = models.DateTimeField(auto_now=True, db_column="fldTimeStamp")

    objects = EmpresaQuerySet.as_manager()

    class Meta:
        db_table = "Comprobante"
        verbose_name = "comprobante"
        verbose_name_plural = "comprobantes"
        ordering = ["-fecha", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["empresa", "periodo", "consecutivo"], name="comprobante_pk_sqlserver"
            ),
        ]
        indexes = [
            models.Index(fields=["empresa", "fecha"], name="comprobante_empresa_fecha_idx"),
            models.Index(fields=["empresa", "estado"], name="comprobante_empresa_estado_idx"),
        ]

    def __str__(self):
        return self.numero_formateado

    @property
    def numero_formateado(self):
        """``01 - 000001`` como en la ventana original."""
        if len(self.numero) > 2:
            return f"{self.numero[:2]} - {self.numero[2:]}"
        return self.numero

    @property
    def prefijo_numero(self):
        return self.numero[:2]

    @property
    def correlativo_numero(self):
        return self.numero[2:]


class DetalleComprobante(models.Model):
    """Línea de un comprobante (tabla ``ComprobanteDetalle``)."""

    empresa = models.ForeignKey(
        "empresas.Empresa", on_delete=models.PROTECT, related_name="+",
        db_column="ConsecutivoCompania", verbose_name="compañía",
    )
    periodo = models.ForeignKey(
        "empresas.Periodo", on_delete=models.PROTECT, related_name="+",
        db_column="ConsecutivoPeriodo", verbose_name="período",
    )
    # Columna original ConsecutivoComprobante: guarda Comprobante.consecutivo.
    consecutivo_comprobante = models.IntegerField(db_column="ConsecutivoComprobante")
    # Columna adicional para la relación de Django (FK a Comprobante.id).
    comprobante = models.ForeignKey(
        Comprobante, on_delete=models.CASCADE, related_name="detalles",
        verbose_name="comprobante",
    )
    consecutivo = models.IntegerField("consecutivo", db_column="Consecutivo")
    fecha_comprobante = models.DateField(null=True, blank=True, db_column="FechaComprobante")
    cuenta = models.ForeignKey(
        "cuentas.Cuenta", on_delete=models.PROTECT, related_name="detalles",
        null=True, blank=True, db_column="ConsecutivoCuenta", verbose_name="cuenta",
    )
    monto_debe = models.DecimalField(
        "debe", null=True, blank=True, db_column="MontoDebe", **MONTO
    )
    monto_haber = models.DecimalField(
        "haber", null=True, blank=True, db_column="MontoHaber", **MONTO
    )
    descripcion = models.CharField(
        "descripción", max_length=160, null=True, blank=True, db_column="Descripcion"
    )
    fecha_de_referencia = models.DateField(null=True, blank=True, db_column="FechaDeReferencia")
    numero_referencia = models.CharField(
        max_length=20, null=True, blank=True, db_column="NumeroReferencia"
    )
    consecutivo_centro_de_costos = models.IntegerField(
        null=True, blank=True, db_column="ConsecutivoCentroDeCostos"
    )
    consecutivo_auxiliar = models.IntegerField(
        null=True, blank=True, db_column="ConsecutivoAuxiliar"
    )
    conciliado_sn = models.CharField(max_length=1, default="N", db_column="ConciliadoSN")
    fecha_en_que_se_concilio = models.DateField(
        null=True, blank=True, db_column="FechaEnQueSeConcilio"
    )
    consecutivo_conciliacion_contable = models.IntegerField(
        null=True, blank=True, db_column="ConsecutivoConciliacionContable"
    )
    contabilizado = models.CharField(max_length=1, default="N", db_column="Contabilizado")
    afecta_efectivo = models.CharField(max_length=1, default="N", db_column="AfectaEfectivo")
    es_asiento_de_activo_fijo = models.CharField(
        max_length=1, default="N", db_column="EsAsientoDeActivoFijo"
    )
    tipo_de_asiento = models.CharField(max_length=1, default="N", db_column="TipoDeAsiento")
    es_asiento_diferencia_cambiaria = models.BooleanField(
        default=False, db_column="EsAsientoDiferenciaCambiaria"
    )
    tasa_de_cambio = models.DecimalField(
        default=Decimal("1"), db_column="TasaDeCambio", **MONTO
    )
    fld_time_stamp = models.DateTimeField(auto_now=True, db_column="fldTimeStamp")

    class Meta:
        db_table = "ComprobanteDetalle"
        verbose_name = "detalle de comprobante"
        verbose_name_plural = "detalles de comprobante"
        ordering = ["comprobante_id", "consecutivo"]
        constraints = [
            models.UniqueConstraint(
                fields=["empresa", "periodo", "consecutivo_comprobante", "consecutivo"],
                name="comprobantedetalle_pk_sqlserver",
            ),
            models.CheckConstraint(
                condition=(
                    Q(monto_debe__gte=0)
                    & Q(monto_haber__gte=0)
                    & (
                        (Q(monto_debe__gt=0) & Q(monto_haber=0))
                        | (Q(monto_debe=0) & Q(monto_haber__gt=0))
                    )
                ),
                name="detalle_un_solo_lado_positivo",
            ),
        ]

    def __str__(self):
        return f"{self.cuenta_id} D:{self.monto_debe} H:{self.monto_haber}"

