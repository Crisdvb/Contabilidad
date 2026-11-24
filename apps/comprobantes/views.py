from decimal import Decimal

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.views import View
from django.views.generic import ListView, TemplateView

from apps.core.exceptions import ErrorContable
from apps.core.mixins import EmpresaEscrituraMixin, EmpresaRequiredMixin

from .forms import (
    AnulacionForm,
    ComprobanteForm,
    DetalleFormSet,
    DetalleFormSetEdicion,
    FiltroComprobanteForm,
)
from .models import Comprobante
from .selectors import comprobantes_de_empresa, filtrar_comprobantes
from .services import (
    actualizar_borrador,
    anular,
    contabilizar,
    crear_comprobante,
    eliminar_borrador,
    totales_de_comprobante,
)


class ComprobanteEmpresaMixin:
    """Obtiene el comprobante restringido a la empresa activa (otra empresa => 404)."""

    def get_comprobante(self):
        return get_object_or_404(
            Comprobante.objects.de_empresa(self.request.empresa).select_related("periodo"),
            pk=self.kwargs["pk"],
        )


class ComprobanteListView(EmpresaRequiredMixin, ListView):
    template_name = "comprobantes/comprobante_list.html"
    context_object_name = "comprobantes"
    paginate_by = 25

    def get_filtro(self):
        return FiltroComprobanteForm(self.request.GET or None)

    def get_queryset(self):
        qs = comprobantes_de_empresa(self.request.empresa)
        filtro = self.get_filtro()
        if filtro.is_valid():
            qs = filtrar_comprobantes(qs, **filtro.cleaned_data)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["filtro"] = self.get_filtro()
        params = self.request.GET.copy()
        params.pop("page", None)
        ctx["querystring"] = params.urlencode()
        return ctx


class ComprobanteDetailView(EmpresaRequiredMixin, ComprobanteEmpresaMixin, TemplateView):
    template_name = "comprobantes/comprobante_detail.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        comprobante = self.get_comprobante()
        total_debe, total_haber = totales_de_comprobante(comprobante)
        ctx.update(
            comprobante=comprobante,
            detalles=comprobante.detalles.select_related("cuenta").order_by("id"),
            total_debe=total_debe,
            total_haber=total_haber,
            cuadra=total_debe == total_haber,
        )
        return ctx


class ComprobanteFormBase(EmpresaEscrituraMixin, TemplateView):
    """Lógica común de alta y edición: cabecera + formset de líneas."""

    template_name = "comprobantes/comprobante_form.html"
    comprobante = None  # None al crear

    def formset_class(self):
        return DetalleFormSet if self.comprobante is None else DetalleFormSetEdicion

    def initial_lineas(self):
        if self.comprobante is None:
            return None
        return [
            {
                "cuenta": d.cuenta_id,
                "debe": d.debe or None,
                "haber": d.haber or None,
                "glosa": d.glosa,
            }
            for d in self.comprobante.detalles.order_by("id")
        ]

    def build_forms(self):
        data = self.request.POST if self.request.method == "POST" else None
        form = ComprobanteForm(data, comprobante=self.comprobante)
        formset = self.formset_class()(
            data, empresa=self.request.empresa, initial=self.initial_lineas(), prefix="lineas"
        )
        return form, formset

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        if "form" not in ctx:
            ctx["form"], ctx["formset"] = self.build_forms()
        formset = ctx["formset"]
        ctx["comprobante"] = self.comprobante
        ctx["titulo"] = self.titulo()
        debe, haber = formset.totales() if formset.is_bound and formset.is_valid() else (None, None)
        ctx["total_debe"] = debe if debe is not None else Decimal("0.00")
        ctx["total_haber"] = haber if haber is not None else Decimal("0.00")
        return ctx

    def guardar(self, form, formset):
        raise NotImplementedError

    def post(self, request, *args, **kwargs):
        form, formset = self.build_forms()
        # Se validan ambos para mostrar todos los errores a la vez.
        validos = form.is_valid() & formset.is_valid()
        if validos:
            try:
                comprobante = self.guardar(form, formset)
            except ErrorContable as exc:
                form.add_error(None, str(exc))
            else:
                messages.success(request, f"{comprobante} guardado como borrador.")
                return redirect("comprobantes:detalle", pk=comprobante.pk)
        return self.render_to_response(self.get_context_data(form=form, formset=formset))


class ComprobanteCreateView(ComprobanteFormBase):
    def titulo(self):
        return "Nuevo comprobante"

    def guardar(self, form, formset):
        d = form.cleaned_data
        return crear_comprobante(
            empresa=self.request.empresa,
            usuario=self.request.user,
            tipo=d["tipo"],
            fecha=d["fecha"],
            glosa=d["glosa"],
            detalles=formset.lineas(),
        )


class ComprobanteUpdateView(ComprobanteEmpresaMixin, ComprobanteFormBase):
    def cargar_borrador(self):
        """Carga el comprobante (404 si es de otra empresa). False si no es borrador.

        Se invoca desde get/post, es decir, después de que el mixin de escritura
        haya validado empresa activa y rol.
        """
        self.comprobante = self.get_comprobante()
        if not self.comprobante.es_borrador:
            messages.error(self.request, "Solo se pueden editar comprobantes en borrador.")
            return False
        return True

    def get(self, request, *args, **kwargs):
        if not self.cargar_borrador():
            return redirect("comprobantes:detalle", pk=self.comprobante.pk)
        return super().get(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        if not self.cargar_borrador():
            return redirect("comprobantes:detalle", pk=self.comprobante.pk)
        return super().post(request, *args, **kwargs)

    def titulo(self):
        return f"Editar {self.comprobante}"

    def guardar(self, form, formset):
        d = form.cleaned_data
        return actualizar_borrador(
            self.comprobante,
            usuario=self.request.user,
            tipo=d["tipo"],
            fecha=d["fecha"],
            glosa=d["glosa"],
            detalles=formset.lineas(),
        )


class ComprobanteContabilizarView(EmpresaEscrituraMixin, ComprobanteEmpresaMixin, View):
    http_method_names = ["post"]

    def post(self, request, *args, **kwargs):
        comprobante = self.get_comprobante()
        try:
            comprobante = contabilizar(comprobante, request.user)
        except ErrorContable as exc:
            messages.error(request, str(exc))
        else:
            messages.success(request, f"{comprobante} contabilizado.")
        return redirect("comprobantes:detalle", pk=comprobante.pk)


class ComprobanteAnularView(EmpresaEscrituraMixin, ComprobanteEmpresaMixin, TemplateView):
    template_name = "comprobantes/comprobante_anular.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["comprobante"] = self.get_comprobante()
        ctx.setdefault("form", AnulacionForm())
        return ctx

    def post(self, request, *args, **kwargs):
        comprobante = self.get_comprobante()
        form = AnulacionForm(request.POST)
        if form.is_valid():
            try:
                comprobante = anular(comprobante, request.user, form.cleaned_data["motivo"])
            except ErrorContable as exc:
                form.add_error(None, str(exc))
            else:
                messages.success(request, f"{comprobante} anulado.")
                return redirect("comprobantes:detalle", pk=comprobante.pk)
        return self.render_to_response(self.get_context_data(form=form))


class ComprobanteDeleteView(EmpresaEscrituraMixin, ComprobanteEmpresaMixin, TemplateView):
    """Confirmación (GET) y eliminación (POST). Solo borradores."""

    template_name = "comprobantes/comprobante_confirm_delete.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["comprobante"] = self.get_comprobante()
        return ctx

    def post(self, request, *args, **kwargs):
        comprobante = self.get_comprobante()
        try:
            eliminar_borrador(comprobante, request.user)
        except ErrorContable as exc:
            messages.error(request, str(exc))
            return redirect("comprobantes:detalle", pk=comprobante.pk)
        messages.success(request, "Borrador eliminado.")
        return redirect("comprobantes:lista")

