"""Lógica contable de comprobantes.

Flujo: ``crear_comprobante`` inserta el comprobante ya contabilizado (estado ``C``)
y ``anular`` lo pasa a ``A``. No hay borradores ni edición: un comprobante
insertado es inmutable y nada se borra.
"""

from datetime import date
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.db.models import Max, Sum
from django.utils import timezone

from apps.core.exceptions import (
    ComprobanteInmutable,
    ComprobanteInvalido,
    ComprobanteNoCuadrado,
    PermisoDenegado,
)
from apps.cuentas.services import validar_cuenta_imputable
from apps.empresas.models import Periodo, UsuarioEmpresa
from apps.empresas.selectors import rol_en_empresa
from apps.empresas.services import obtener_periodo_abierto

from .models import Comprobante, DetalleComprobante

DECIMALES = Decimal("0.00001")  # decimal(30,5), como en SQL Server
ROLES_ESCRITURA = {UsuarioEmpresa.Rol.ADMIN, UsuarioEmpresa.Rol.CONTADOR}
PREFIJO_POR_DEFECTO = "01"
CAMPOS_OPCIONALES_LINEA = (
    "fecha_de_referencia",
    "numero_referencia",
    "consecutivo_centro_de_costos",
    "consecutivo_auxiliar",
    "es_asiento_diferencia_cambiaria",
)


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
    if monto != monto.quantize(DECIMALES):
        raise ComprobanteInvalido(f"El {campo} admite como máximo 5 decimales.")
    return monto.quantize(DECIMALES)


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
        descripcion = (linea.get("descripcion") or "")[:160]
        datos = {"cuenta": cuenta, "debe": debe, "haber": haber, "descripcion": descripcion}
        for campo in CAMPOS_OPCIONALES_LINEA:
            if linea.get(campo) not in (None, ""):
                datos[campo] = linea[campo]
        if linea.get("tasa_de_cambio") not in (None, ""):
            datos["tasa_de_cambio"] = _a_decimal(linea["tasa_de_cambio"], f"tasa (línea {i})")
        normalizados.append(datos)
    return normalizados


def totales(detalles):
    """Suma de debe y haber de una lista de dicts (``debe``/``haber``) o de detalles."""

    def valor(d, campo):
        if isinstance(d, dict):
            return d[campo]
        return getattr(d, "monto_" + campo)

    total_debe = sum((valor(d, "debe") or Decimal(0) for d in detalles), Decimal(0))
    total_haber = sum((valor(d, "haber") or Decimal(0) for d in detalles), Decimal(0))
    return total_debe, total_haber


def validar_cuadratura(detalles):
    """Exige al menos 2 líneas y debe == haber."""
    if len(detalles) < 2:
        raise ComprobanteInvalido("El comprobante debe tener al menos dos líneas.")
    total_debe, total_haber = totales(detalles)
    if total_debe != total_haber:
        raise ComprobanteNoCuadrado(
            f"El comprobante no cuadra: debe {total_debe:.2f} ≠ haber {total_haber:.2f}."
        )
    if total_debe <= 0:
        raise ComprobanteInvalido("El comprobante no puede tener importe cero.")


def _siguiente_consecutivo(periodo) -> int:
    """Siguiente ``Consecutivo`` de la empresa y el período.

    Se bloquea la fila del período para que dos inserciones simultáneas no
    obtengan el mismo número.
    """
    Periodo.objects.select_for_update().get(pk=periodo.pk)
    ultimo = Comprobante.objects.filter(
        empresa_id=periodo.empresa_id, periodo=periodo
    ).aggregate(m=Max("consecutivo"))["m"]
    return (ultimo or 0) + 1


def _crear_detalle(empresa, periodo, comprobante, fecha, n, linea):
    extras = {
        k: v for k, v in linea.items() if k in CAMPOS_OPCIONALES_LINEA or k == "tasa_de_cambio"
    }
    return DetalleComprobante(
        empresa=empresa,
        periodo=periodo,
        comprobante=comprobante,
        consecutivo_comprobante=comprobante.consecutivo,
        consecutivo=n,
        fecha_comprobante=fecha,
        cuenta=linea["cuenta"],
        monto_debe=linea["debe"],
        monto_haber=linea["haber"],
        descripcion=linea["descripcion"],
        contabilizado="S",
        **extras,
    )


@transaction.atomic
def crear_comprobante(
    *, empresa, usuario, fecha: date, descripcion, detalles,
    prefijo=PREFIJO_POR_DEFECTO, no_documento_origen=None,
) -> Comprobante:
    """Inserta un comprobante contabilizado con sus líneas.

    La fecha debe caer en un período abierto y el asiento debe cuadrar. Si algo
    falla no se guarda nada. ``detalles``: dicts con ``cuenta``, ``debe``,
    ``haber`` y, opcionalmente, ``descripcion``, ``fecha_de_referencia``,
    ``numero_referencia``, ``consecutivo_centro_de_costos``,
    ``consecutivo_auxiliar``, ``es_asiento_diferencia_cambiaria`` y ``tasa_de_cambio``.
    """
    _validar_permiso_escritura(usuario, empresa)
    descripcion = (descripcion or "").strip()
    if not descripcion:
        raise ComprobanteInvalido("La descripción es obligatoria.")
    if len(descripcion) > 160:
        raise ComprobanteInvalido("La descripción admite como máximo 160 caracteres.")
    prefijo = str(prefijo or "").strip()
    if len(prefijo) != 2 or not prefijo.isdigit():
        raise ComprobanteInvalido("El prefijo del número debe tener 2 dígitos.")

    periodo = obtener_periodo_abierto(empresa, fecha)
    lineas = _normalizar_detalles(empresa, detalles)
    validar_cuadratura(lineas)
    total_debe, total_haber = totales(lineas)

    consecutivo = _siguiente_consecutivo(periodo)
    if consecutivo > 999999:
        raise ComprobanteInvalido("Se agotó el correlativo del período (999999).")

    comprobante = Comprobante.objects.create(
        empresa=empresa,
        periodo=periodo,
        consecutivo=consecutivo,
        numero=f"{prefijo}{consecutivo:06d}",
        estado=Comprobante.Estado.CONTABILIZADO,
        fecha=fecha,
        descripcion=descripcion,
        total_debe=total_debe,
        total_haber=total_haber,
        generado_por=usuario.pk,
        no_documento_origen=no_documento_origen,
        nombre_operador=usuario.get_username()[:20],
        fecha_ultima_modificacion=timezone.now(),
    )
    DetalleComprobante.objects.bulk_create(
        [
            _crear_detalle(empresa, periodo, comprobante, fecha, n, linea)
            for n, linea in enumerate(lineas, start=1)
        ]
    )
    return comprobante


@transaction.atomic
def anular(comprobante: Comprobante, usuario) -> Comprobante:
    """Anula un comprobante contabilizado (no lo borra). Exige período abierto."""
    comprobante = Comprobante.objects.select_for_update().get(pk=comprobante.pk)
    _validar_permiso_escritura(usuario, comprobante.empresa)
    if comprobante.estado == Comprobante.Estado.ANULADO:
        raise ComprobanteInmutable("El comprobante ya está anulado.")
    if comprobante.estado != Comprobante.Estado.CONTABILIZADO:
        raise ComprobanteInvalido("Solo se pueden anular comprobantes contabilizados.")
    obtener_periodo_abierto(comprobante.empresa, comprobante.fecha)

    comprobante.estado = Comprobante.Estado.ANULADO
    comprobante.fue_modificado = "S"
    comprobante.nombre_operador = usuario.get_username()[:20]
    comprobante.fecha_ultima_modificacion = timezone.now()
    comprobante.save()
    return comprobante


def totales_de_comprobante(comprobante: Comprobante):
    """(total_debe, total_haber) calculados en base de datos."""
    agregado = comprobante.detalles.aggregate(d=Sum("monto_debe"), h=Sum("monto_haber"))
    return agregado["d"] or Decimal("0"), agregado["h"] or Decimal("0")

