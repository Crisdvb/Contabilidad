from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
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
def lista_periodos(request):
    if request.empresa is None:
        return redirect("empresas:seleccionar")
    periodos = periodos_de_empresa(request.empresa)
    return render(request, "empresas/periodos.html", {"periodos": periodos})
