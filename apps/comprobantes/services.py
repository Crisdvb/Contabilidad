"""Lógica contable de comprobantes.

Flujo: ``crear_comprobante`` (borrador) -> ``contabilizar`` -> ``anular``.
Un comprobante contabilizado o anulado es inmutable. Nada se borra.
"""

from datetime import date
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.core.exceptions import (
    ComprobanteInmutable,
    ComprobanteInvalido,
    ComprobanteNoCuadrado,
    PermisoDenegado,
)
from apps.cuentas.services import validar_cuenta_imputable
from apps.empresas.models import UsuarioEmpresa
from apps.empresas.selectors import rol_en_empresa
from apps.empresas.services import obtener_periodo_abierto

from .models import Comprobante, Correlativo, DetalleComprobante

CENTAVOS = Decimal("0.01")
ROLES_ESCRITURA = {UsuarioEmpresa.Rol.ADMIN, UsuarioEmpresa.Rol.CONTADOR}


def _validar_permiso_escritura(usuario, empresa):
    if usuario.is_superuser:
        return
    if rol_en_empresa(usuario, empresa) not in ROLES_ESCRITURA:
        raise PermisoDenegado("No tiene permisos para operar comprobantes en esta empresa.")


def _a_decimal(valor, campo):
    try:
        monto = Decimal(str(valor if valor not in (None, "") else 0))
    except InvalidOperation:
        raise ComprobanteInvalido(f"Monto inválido en {campo}: {valor!r}.")
    if not monto.is_finite():
        raise ComprobanteInvalido(f"Monto inválido en {campo}: {valor!r}.")
    if monto != monto.quantize(CENTAVOS):
        raise ComprobanteInvalido(f"El {campo} admite como máximo 2 decimales.")
    return monto.quantize(CENTAVOS)


def _normalizar_detalles(empresa, detalles):
    """Valida cada línea y devuelve una lista de dicts normalizados."""
    normalizados = []
    for i, linea in enumerate(detalles, start=1):
        cuenta = linea.get("cuenta")
        if cuenta is None:
            raise ComprobanteInvalido(f"Línea {i}: falta la cuenta.")
        validar_cuenta_imputable(cuenta, empresa)
        debe = _a_decimal(linea.get("debe"), f"debe (línea {i})")
        haber = _a_decimal(linea.get("haber"), f"haber (línea {i})")
        if debe < 0 or haber < 0:
            raise ComprobanteInvalido(f"Línea {i}: los montos no pueden ser negativos.")
        if (debe > 0) == (haber > 0):
            raise ComprobanteInvalido(
                f"Línea {i}: debe indicar un monto en el debe o en el haber, pero no en ambos."
            )
        normalizados.append(
            {"cuenta": cuenta, "debe": debe, "haber": haber, "glosa": linea.get("glosa", "")}
        )
    return normalizados


def totales(detalles):
    """Suma de debe y haber de una lista de dicts o de objetos con esos atributos."""

    def valor(d, campo):
        return d[campo] if isinstance(d, dict) else getattr(d, campo)

    total_debe = sum((valor(d, "debe") for d in detalles), Decimal("0.00"))
    total_haber = sum((valor(d, "haber") for d in detalles), Decimal("0.00"))
    return total_debe, total_haber


def validar_cuadratura(detalles):
    """Exige al menos 2 líneas y debe == haber."""
    if len(detalles) < 2:
        raise ComprobanteInvalido("El comprobante debe tener al menos dos líneas.")
    total_debe, total_haber = totales(detalles)
    if total_debe != total_haber:
        raise ComprobanteNoCuadrado(
            f"El comprobante no cuadra: debe {total_debe} ≠ haber {total_haber}."
        )
    if total_debe <= 0:
        raise ComprobanteInvalido("El comprobante no puede tener importe cero.")


def _validar_editable(comprobante):
    if comprobante.estado != Comprobante.Estado.BORRADOR:
        raise ComprobanteInmutable(
            f"El comprobante está {comprobante.get_estado_display().lower()} y no puede modificarse."
        )


@transaction.atomic
def crear_comprobante(*, empresa, usuario, tipo, fecha: date, glosa, detalles) -> Comprobante:
    """Crea un comprobante en BORRADOR. La fecha debe caer en un período abierto.

    ``detalles``: iterable de dicts ``{"cuenta", "debe", "haber", "glosa"}``.
    La cuadratura se exige al contabilizar, no al guardar el borrador.
    """
    _validar_permiso_escritura(usuario, empresa)
    if tipo not in Comprobante.Tipo.values:
        raise ComprobanteInvalido(f"Tipo de comprobante inválido: {tipo}.")
    glosa = (glosa or "").strip()
    if not glosa:
        raise ComprobanteInvalido("La glosa es obligatoria.")

    periodo = obtener_periodo_abierto(empresa, fecha)
    lineas = _normalizar_detalles(empresa, detalles)

    comprobante = Comprobante.objects.create(
        empresa=empresa,
        periodo=periodo,
        tipo=tipo,
        anio=periodo.anio,
        fecha=fecha,
        glosa=glosa,
        creado_por=usuario,
    )
    DetalleComprobante.objects.bulk_create(
        [DetalleComprobante(comprobante=comprobante, **linea) for linea in lineas]
    )
    return comprobante



@transaction.atomic
def actualizar_borrador(
    comprobante: Comprobante, *, usuario, fecha: date, glosa, detalles, tipo=None
) -> Comprobante:
    """Reemplaza cabecera y líneas de un borrador (``tipo`` es opcional)."""
    comprobante = Comprobante.objects.select_for_update().get(pk=comprobante.pk)
    _validar_permiso_escritura(usuario, comprobante.empresa)
    _validar_editable(comprobante)
    if tipo is not None:
        if tipo not in Comprobante.Tipo.values:
            raise ComprobanteInvalido(f"Tipo de comprobante inválido: {tipo}.")
        comprobante.tipo = tipo
    glosa = (glosa or "").strip()
    if not glosa:
        raise ComprobanteInvalido("La glosa es obligatoria.")

    periodo = obtener_periodo_abierto(comprobante.empresa, fecha)
    lineas = _normalizar_detalles(comprobante.empresa, detalles)

    comprobante.periodo = periodo
    comprobante.anio = periodo.anio
    comprobante.fecha = fecha
    comprobante.glosa = glosa
    comprobante.save()
    comprobante.detalles.all().delete()
    DetalleComprobante.objects.bulk_create(
        [DetalleComprobante(comprobante=comprobante, **linea) for linea in lineas]
    )
    return comprobante


def _siguiente_numero(empresa, tipo, anio) -> int:
    """Siguiente correlativo, bloqueando la fila para evitar duplicados concurrentes."""
    Correlativo.objects.get_or_create(empresa=empresa, tipo=tipo, anio=anio)
    correlativo = Correlativo.objects.select_for_update().get(
        empresa=empresa, tipo=tipo, anio=anio
    )
    correlativo.ultimo_numero += 1
    correlativo.save(update_fields=["ultimo_numero"])
    return correlativo.ultimo_numero


@transaction.atomic
def contabilizar(comprobante: Comprobante, usuario) -> Comprobante:
    """Contabiliza un borrador: valida todo y le asigna su número correlativo."""
    comprobante = Comprobante.objects.select_for_update().get(pk=comprobante.pk)
    _validar_permiso_escritura(usuario, comprobante.empresa)
    _validar_editable(comprobante)

    # Se revalida el período: pudo cerrarse después de crear el borrador.
    periodo = obtener_periodo_abierto(comprobante.empresa, comprobante.fecha)

    detalles = list(comprobante.detalles.select_related("cuenta"))
    for detalle in detalles:
        validar_cuenta_imputable(detalle.cuenta, comprobante.empresa)
    validar_cuadratura(detalles)

    comprobante.periodo = periodo
    comprobante.anio = periodo.anio
    comprobante.numero = _siguiente_numero(comprobante.empresa, comprobante.tipo, periodo.anio)
    comprobante.estado = Comprobante.Estado.CONTABILIZADO
    comprobante.contabilizado_en = timezone.now()
    comprobante.save()
    return comprobante


@transaction.atomic
def anular(comprobante: Comprobante, usuario, motivo) -> Comprobante:
    """Anula un comprobante contabilizado (no lo borra). Exige período abierto."""
    comprobante = Comprobante.objects.select_for_update().get(pk=comprobante.pk)
    _validar_permiso_escritura(usuario, comprobante.empresa)
    if comprobante.estado != Comprobante.Estado.CONTABILIZADO:
        raise ComprobanteInvalido("Solo se pueden anular comprobantes contabilizados.")
    motivo = (motivo or "").strip()
    if not motivo:
        raise ComprobanteInvalido("El motivo de anulación es obligatorio.")
    obtener_periodo_abierto(comprobante.empresa, comprobante.fecha)

    comprobante.estado = Comprobante.Estado.ANULADO
    comprobante.anulado_en = timezone.now()
    comprobante.motivo_anulacion = motivo
    comprobante.save()
    return comprobante


@transaction.atomic
def eliminar_borrador(comprobante: Comprobante, usuario) -> None:
    """Elimina un borrador (único caso en que se permite borrar)."""
    comprobante = Comprobante.objects.select_for_update().get(pk=comprobante.pk)
    _validar_permiso_escritura(usuario, comprobante.empresa)
    _validar_editable(comprobante)
    comprobante.delete()


def totales_de_comprobante(comprobante: Comprobante):
    """(total_debe, total_haber) calculados en base de datos."""
    agregado = comprobante.detalles.aggregate(d=Sum("debe"), h=Sum("haber"))
    return agregado["d"] or Decimal("0.00"), agregado["h"] or Decimal("0.00")
