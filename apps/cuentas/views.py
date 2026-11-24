from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect
from django.views import View
from django.views.generic import ListView, TemplateView

from apps.core.exceptions import ErrorContable
from apps.core.mixins import EmpresaEscrituraMixin, EmpresaRequiredMixin

from .forms import CuentaForm, FiltroCuentaForm
from .models import Cuenta
from .services import actualizar_cuenta, desactivar_cuenta, eliminar_cuenta


class CuentaEmpresaMixin:
    """Obtiene la cuenta restringida a la empresa activa (otra empresa => 404)."""

    def get_cuenta(self):
        return get_object_or_404(
            Cuenta.objects.de_empresa(self.request.empresa).select_related("padre"),
            pk=self.kwargs["pk"],
        )


class CuentaListView(EmpresaRequiredMixin, ListView):
    template_name = "cuentas/cuenta_list.html"
    context_object_name = "cuentas"
    paginate_by = 50

    def get_filtro(self):
        return FiltroCuentaForm(self.request.GET or None)

    def get_queryset(self):
        qs = Cuenta.objects.de_empresa(self.request.empresa).order_by("codigo")
        filtro = self.get_filtro()
        if filtro.is_valid():
            d = filtro.cleaned_data
            if d["q"]:
                qs = qs.filter(Q(codigo__icontains=d["q"]) | Q(nombre__icontains=d["q"]))
            if d["tipo"]:
                qs = qs.filter(tipo=d["tipo"])
            if d["estado"]:
                qs = qs.filter(activa=d["estado"] == "activas")
            if d["imputable"]:
                qs = qs.filter(acepta_movimientos=d["imputable"] == "si")
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["filtro"] = self.get_filtro()
        params = self.request.GET.copy()
        params.pop("page", None)
        ctx["querystring"] = params.urlencode()
        return ctx


class CuentaDetailView(EmpresaRequiredMixin, CuentaEmpresaMixin, TemplateView):
    template_name = "cuentas/cuenta_detail.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        cuenta = self.get_cuenta()
        ctx.update(
            cuenta=cuenta,
            hijas=cuenta.hijas.order_by("codigo"),
            total_movimientos=cuenta.detalles.count(),
        )
        return ctx


class CuentaCreateView(EmpresaEscrituraMixin, TemplateView):
    template_name = "cuentas/cuenta_form.html"

    def get_form(self):
        padre_id = self.request.GET.get("padre")
        initial = {"padre": padre_id} if padre_id and padre_id.isdigit() else {}
        kwargs = {"empresa": self.request.empresa, "initial": initial}
        if self.request.method == "POST":
            return CuentaForm(self.request.POST, **kwargs)
        return CuentaForm(**kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.setdefault("form", self.get_form())
        ctx["titulo"] = "Nueva cuenta"
        return ctx

    def post(self, request, *args, **kwargs):
        form = self.get_form()
        if form.is_valid():
            try:
                cuenta = form.guardar()
            except ErrorContable as exc:
                form.add_error(None, str(exc))
            else:
                messages.success(request, f"Cuenta {cuenta.codigo} creada.")
                return redirect("cuentas:detalle", pk=cuenta.pk)
        return self.render_to_response(self.get_context_data(form=form))


class CuentaUpdateView(EmpresaEscrituraMixin, CuentaEmpresaMixin, TemplateView):
    template_name = "cuentas/cuenta_form.html"

    def get_form(self, cuenta):
        kwargs = {"empresa": self.request.empresa, "cuenta": cuenta}
        if self.request.method == "POST":
            return CuentaForm(self.request.POST, **kwargs)
        return CuentaForm(**kwargs)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        cuenta = self.get_cuenta()
        ctx.setdefault("form", self.get_form(cuenta))
        ctx.update(cuenta=cuenta, titulo=f"Editar cuenta {cuenta.codigo}")
        return ctx

    def post(self, request, *args, **kwargs):
        cuenta = self.get_cuenta()
        form = self.get_form(cuenta)
        if form.is_valid():
            try:
                cuenta = form.guardar()
            except ErrorContable as exc:
                form.add_error(None, str(exc))
            else:
                messages.success(request, f"Cuenta {cuenta.codigo} actualizada.")
                return redirect("cuentas:detalle", pk=cuenta.pk)
        return self.render_to_response(self.get_context_data(form=form))


class CuentaDeleteView(EmpresaEscrituraMixin, CuentaEmpresaMixin, TemplateView):
    """Confirmación (GET) y eliminación (POST). Solo cuentas sin hijas ni movimientos."""

    template_name = "cuentas/cuenta_confirm_delete.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        cuenta = self.get_cuenta()
        ctx.update(
            cuenta=cuenta,
            tiene_hijas=cuenta.hijas.exists(),
            total_movimientos=cuenta.detalles.count(),
        )
        return ctx

    def post(self, request, *args, **kwargs):
        cuenta = self.get_cuenta()
        try:
            eliminar_cuenta(cuenta)
        except ErrorContable as exc:
            messages.error(request, str(exc))
            return redirect("cuentas:detalle", pk=cuenta.pk)
        messages.success(request, f"Cuenta {cuenta.codigo} eliminada.")
        return redirect("cuentas:lista")


class CuentaToggleActivaView(EmpresaEscrituraMixin, CuentaEmpresaMixin, View):
    """Activa o desactiva una cuenta (solo POST)."""

    http_method_names = ["post"]

    def post(self, request, *args, **kwargs):
        cuenta = self.get_cuenta()
        try:
            if cuenta.activa:
                desactivar_cuenta(cuenta)
                messages.success(request, f"Cuenta {cuenta.codigo} desactivada.")
            else:
                actualizar_cuenta(cuenta, activa=True)
                messages.success(request, f"Cuenta {cuenta.codigo} activada.")
        except ErrorContable as exc:
            messages.error(request, str(exc))
        return redirect("cuentas:detalle", pk=cuenta.pk)

