"""Consultas de solo lectura de comprobantes."""

from django.db.models import Q

from .models import Comprobante


def comprobantes_de_empresa(empresa):
    """Comprobantes de la empresa (los totales están guardados en la cabecera)."""
    return (
        Comprobante.objects.de_empresa(empresa)
        .select_related("periodo")
        .order_by("-fecha", "-id")
    )


def filtrar_comprobantes(qs, *, q=None, estado=None, periodo=None):
    if periodo is not None:
        qs = qs.filter(periodo=periodo)
    if q:
        qs = qs.filter(Q(descripcion__icontains=q) | Q(numero__icontains=q.replace(" ", "").replace("-", "")))
    if estado:
        qs = qs.filter(estado=estado)
    return qs
