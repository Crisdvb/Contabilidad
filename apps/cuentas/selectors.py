"""Consultas de solo lectura del plan de cuentas."""

from django.db.models import Q

from .models import Cuenta


def cuentas_imputables(empresa):
    """Cuentas activas que aceptan movimientos (las que pueden usarse en un asiento)."""
    return (
        Cuenta.objects.de_empresa(empresa)
        .filter(activa=True, acepta_movimientos=True)
        .order_by("codigo")
    )


def descendientes_ids(cuenta):
    """IDs de todas las cuentas descendientes de ``cuenta``."""
    hijos = {}
    pares = Cuenta.objects.de_empresa(cuenta.empresa).values_list("id", "padre_id")
    for id_, padre_id in pares:
        hijos.setdefault(padre_id, []).append(id_)
    resultado, pendientes = set(), [cuenta.pk]
    while pendientes:
        for hijo in hijos.get(pendientes.pop(), []):
            if hijo not in resultado:
                resultado.add(hijo)
                pendientes.append(hijo)
    return resultado


def cuentas_padre_posibles(empresa, cuenta=None):
    """Cuentas que pueden ser padre: activas y no imputables.

    Al editar, se excluye la propia cuenta y sus descendientes (evita ciclos), se
    limita al mismo tipo y se conserva el padre actual aunque esté inactivo.
    """
    condicion = Q(activa=True, acepta_movimientos=False)
    if cuenta is not None and cuenta.pk:
        condicion |= Q(pk=cuenta.padre_id)
    qs = Cuenta.objects.de_empresa(empresa).filter(condicion)
    if cuenta is not None and cuenta.pk:
        qs = qs.exclude(pk__in={cuenta.pk} | descendientes_ids(cuenta)).filter(tipo=cuenta.tipo)
    return qs.order_by("codigo")
