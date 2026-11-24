"""Consultas de solo lectura de comprobantes."""

from django.db.models import Q, Sum

from .models import Comprobante


def comprobantes_de_empresa(empresa):
    """Comprobantes de la empresa con totales de debe/haber calculados en BD."""
    return (
        Comprobante.objects.de_empresa(empresa)
        .select_related("periodo")
        .annotate(total_debe=Sum("detalles__debe"), total_haber=Sum("detalles__haber"))
        .order_by("-fecha", "-id")
    )


def filtrar_comprobantes(qs, *, q=None, tipo=None, estado=None, desde=None, hasta=None):
    if q:
        filtro = Q(glosa__icontains=q)
        if q.isdigit():
            filtro |= Q(numero=int(q))
        qs = qs.filter(filtro)
    if tipo:
        qs = qs.filter(tipo=tipo)
    if estado:
        qs = qs.filter(estado=estado)
    if desde:
        qs = qs.filter(fecha__gte=desde)
    if hasta:
        qs = qs.filter(fecha__lte=hasta)
    return qs
