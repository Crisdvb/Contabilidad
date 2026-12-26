"""Lógica de negocio de empresas y períodos contables."""

import calendar
from datetime import date

from django.db import transaction
from django.utils import timezone

from apps.core.exceptions import ErrorContable, PeriodoCerrado, PeriodoInexistente, PermisoDenegado

from .models import Empresa, Periodo, UsuarioEmpresa


def _validar_rol(usuario, empresa, roles):
    if usuario.is_superuser:
        return
    from .selectors import rol_en_empresa

    if rol_en_empresa(usuario, empresa) not in roles:
        raise PermisoDenegado("No tiene permisos para realizar esta operación.")


@transaction.atomic
def crear_ejercicio(empresa: Empresa, anio: int) -> list[Periodo]:
    """Crea los 12 períodos mensuales del ejercicio que inicia en ``anio``.

    El ejercicio comienza en ``empresa.mes_inicio_ejercicio`` del año ``anio``.
    Es idempotente: los períodos que ya existen no se duplican.
    """
    creados = []
    mes = empresa.mes_inicio_ejercicio
    anio_actual = anio
    for _ in range(12):
        ultimo_dia = calendar.monthrange(anio_actual, mes)[1]
        periodo, creado = Periodo.objects.get_or_create(
            empresa=empresa,
            anio=anio_actual,
            mes=mes,
            defaults={
                "fecha_inicio": date(anio_actual, mes, 1),
                "fecha_fin": date(anio_actual, mes, ultimo_dia),
            },
        )
        if creado:
            creados.append(periodo)
        mes += 1
        if mes > 12:
            mes = 1
            anio_actual += 1
    return creados


def obtener_periodo(empresa: Empresa, fecha: date) -> Periodo:
    """Período de la empresa que contiene ``fecha`` (esté abierto o cerrado)."""
    periodo = Periodo.objects.de_empresa(empresa).filter(
        fecha_inicio__lte=fecha, fecha_fin__gte=fecha
    ).first()
    if periodo is None:
        raise PeriodoInexistente(
            f"No existe un período contable para la fecha {fecha:%d/%m/%Y}."
        )
    return periodo


def obtener_periodo_abierto(empresa: Empresa, fecha: date) -> Periodo:
    """Período que contiene ``fecha``; falla si no existe o está cerrado."""
    periodo = obtener_periodo(empresa, fecha)
    if not periodo.esta_abierto:
        raise PeriodoCerrado(f"El período {periodo} está cerrado.")
    return periodo


@transaction.atomic
def cerrar_periodo(periodo: Periodo, usuario) -> Periodo:
    """Cierra un período. Requiere rol ADMIN o CONTADOR."""
    periodo = Periodo.objects.select_for_update().get(pk=periodo.pk)
    _validar_rol(
        usuario, periodo.empresa, {UsuarioEmpresa.Rol.ADMIN, UsuarioEmpresa.Rol.CONTADOR}
    )
    if not periodo.esta_abierto:
        raise ErrorContable(f"El período {periodo} ya está cerrado.")

    from apps.comprobantes.models import Comprobante

    # Los comprobantes migrados desde SQL Server pueden venir en borrador (estado B).
    if Comprobante.objects.filter(
        periodo=periodo, estado=Comprobante.Estado.BORRADOR
    ).exists():
        raise ErrorContable(
            f"No se puede cerrar el período {periodo}: tiene comprobantes en borrador."
        )

    periodo.estado = Periodo.Estado.CERRADO
    periodo.cerrado_en = timezone.now()
    periodo.cerrado_por = usuario
    periodo.save(update_fields=["estado", "cerrado_en", "cerrado_por", "actualizado_en"])
    return periodo


@transaction.atomic
def reabrir_periodo(periodo: Periodo, usuario) -> Periodo:
    """Reabre un período cerrado. Requiere rol ADMIN."""
    periodo = Periodo.objects.select_for_update().get(pk=periodo.pk)
    _validar_rol(usuario, periodo.empresa, {UsuarioEmpresa.Rol.ADMIN})
    if periodo.esta_abierto:
        raise ErrorContable(f"El período {periodo} ya está abierto.")

    periodo.estado = Periodo.Estado.ABIERTO
    periodo.cerrado_en = None
    periodo.cerrado_por = None
    periodo.save(update_fields=["estado", "cerrado_en", "cerrado_por", "actualizado_en"])
    return periodo
