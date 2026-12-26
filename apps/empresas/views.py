from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .selectors import empresas_de_usuario, periodos_de_empresa


@login_required
def seleccionar_empresa(request):
    empresas = empresas_de_usuario(request.user)
    return render(request, "empresas/seleccionar.html", {"empresas": empresas})


@login_required
@require_POST
def activar_empresa(request, pk):
    empresa = next((e for e in empresas_de_usuario(request.user) if e.pk == pk), None)
    if empresa is None:
        messages.error(request, "No tiene acceso a esa empresa.")
        return redirect("empresas:seleccionar")
    request.session[settings.EMPRESA_SESSION_KEY] = empresa.pk
    messages.success(request, f"Empresa activa: {empresa.razon_social}.")
    return redirect("home")


@login_required
@require_POST
def activar_periodo(request):
    """Guarda en sesión el período del selector (id o ``todos``)."""
    if request.empresa is None:
        return redirect("empresas:seleccionar")
    valor = request.POST.get("periodo", "todos")
    if valor != "todos":
        if not (valor.isdigit() and periodos_de_empresa(request.empresa).filter(pk=int(valor)).exists()):
            messages.error(request, "Período inválido.")
            return redirect("comprobantes:lista")
        valor = int(valor)
    request.session[settings.PERIODO_SESSION_KEY] = valor
    destino = request.POST.get("next", "")
    if not url_has_allowed_host_and_scheme(destino, allowed_hosts={request.get_host()}):
        destino = reverse("comprobantes:lista")
    return redirect(destino)


@login_required
def lista_periodos(request):
    if request.empresa is None:
        return redirect("empresas:seleccionar")
    periodos = periodos_de_empresa(request.empresa)
    return render(request, "empresas/periodos.html", {"periodos": periodos})
