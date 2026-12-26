from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.views.decorators.http import require_GET

from apps.comprobantes.models import Comprobante
from apps.cuentas.models import Cuenta

LIMITE_BUSQUEDA = 6


@login_required
def home(request):
    """La portada es el listado de comprobantes (o el selector si no hay empresa)."""
    if request.empresa is None:
        return redirect("empresas:seleccionar")
    return redirect("comprobantes:lista")


@login_required
@require_GET
def buscar(request):
    """Búsqueda rápida (Ctrl+K) de comprobantes y cuentas de la empresa activa."""
    q = request.GET.get("q", "").strip()[:60]
    if request.empresa is None:
        return JsonResponse({"comprobantes": [], "cuentas": []})

    comprobantes = Comprobante.objects.de_empresa(request.empresa)
    cuentas = Cuenta.objects.de_empresa(request.empresa)
    if q:
        numero = q.replace(" ", "").replace("-", "")
        comprobantes = comprobantes.filter(
            Q(descripcion__icontains=q) | Q(numero__icontains=numero)
        )
        cuentas = cuentas.filter(Q(codigo__icontains=q) | Q(nombre__icontains=q))

    return JsonResponse(
        {
            "comprobantes": [
                {
                    "titulo": c.numero_formateado,
                    "detalle": c.descripcion or "",
                    "estado": c.get_estado_display(),
                    "url": reverse("comprobantes:detalle", args=[c.pk]),
                }
                for c in comprobantes.order_by("-fecha", "-id")[:LIMITE_BUSQUEDA]
            ],
            "cuentas": [
                {
                    "titulo": c.codigo,
                    "detalle": c.nombre,
                    "estado": c.get_naturaleza_display(),
                    "url": reverse("cuentas:detalle", args=[c.pk]),
                }
                for c in cuentas.order_by("codigo")[:LIMITE_BUSQUEDA]
            ],
        }
    )
