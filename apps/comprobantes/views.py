from decimal import Decimal

from django.conf import settings
from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect
from django.views.generic import TemplateView

from apps.core.exceptions import ErrorContable
from apps.core.mixins import EmpresaEscrituraMixin, EmpresaRequiredMixin
from apps.empresas.selectors import periodo_activo

from .forms import ComprobanteForm, DetalleFormSet, FiltroComprobanteForm
from .models import Comprobante
from .selectors import comprobantes_de_empresa, filtrar_comprobantes
from .services import anular, crear_comprobante, totales_de_comprobante

POR_PAGINA = 25
FILTROS_ESTADO = [
    ("", "Todos"),
    ("C", "Contabilizados"),
    ("B", "Borradores"),
    ("A", "Anulados"),
]


class ComprobanteEmpresaMixin:
    """Obtiene el comprobante restringido a la empresa activa (otra empresa => 404)."""

    def get_comprobante(self):
        return get_object_or_404(
            Comprobante.objects.de_empresa(self.request.empresa).select_related("periodo"),
            pk=self.kwargs["pk"],
        )


class WorkspaceView(EmpresaRequiredMixin, TemplateView):
    """Espacio maestro-detalle: lista a la izquierda y panel (inspector/editor) a la derecha.

    Las subclases definen ``panel`` (plantilla parcial del panel derecho) y
    completan el contexto del panel en ``contexto_panel``.
    """

    template_name = "comprobantes/workspace.html"
    panel = "comprobantes/_panel_vacio.html"

    def seleccionado_id(self):
        return self.kwargs.get("pk")

    def contexto_lista(self):
        request = self.request
        filtro = FiltroComprobanteForm(request.GET or None)
        qs = comprobantes_de_empresa(request.empresa)
        periodo = periodo_activo(request.empresa, request.session.get(settings.PERIODO_SESSION_KEY))
        datos = filtro.cleaned_data if filtro.is_valid() else {}
        qs = filtrar_comprobantes(qs, periodo=periodo, **datos)
        page = Paginator(qs, POR_PAGINA).get_page(request.GET.get("page"))

        params = request.GET.copy()
        params.pop("page", None)
        base = params.copy()
        base.pop("estado", None)
        pills = []
        for valor, texto in FILTROS_ESTADO:
            p = base.copy()
            if valor:
                p["estado"] = valor
            pills.append(
                {
                    "texto": texto,
                    "query": p.urlencode(),
                    "activo": request.GET.get("estado", "") == valor,
                }
            )
        return {
            "comprobantes": page,
            "page_obj": page,
            "is_paginated": page.paginator.num_pages > 1,
            "total_lista": page.paginator.count,
            "filtro": filtro,
            "querystring": params.urlencode(),
            "pills": pills,
            "estado_filtro": request.GET.get("estado", ""),
        }

    def contexto_panel(self):
        return {}

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        self.lista = self.contexto_lista()
        ctx.update(self.lista)
        ctx["seleccionado_id"] = self.seleccionado_id()
        ctx.update(self.contexto_panel())  # puede ajustar self.panel
        ctx["panel"] = self.panel
        return ctx


def contexto_inspector(comprobante):
    total_debe, total_haber = totales_de_comprobante(comprobante)
    return {
        "comprobante": comprobante,
        "detalles": comprobante.detalles.select_related("cuenta").order_by("consecutivo"),
        "total_debe": total_debe,
        "total_haber": total_haber,
        "diferencia": abs(total_debe - total_haber),
        "cuadra": total_debe == total_haber and total_debe > 0,
    }


class ComprobanteListView(WorkspaceView):
    """Lista + inspector del primer comprobante de la página."""

    panel = "comprobantes/_panel_inspector.html"

    def contexto_panel(self):
        primero = next(iter(self.lista["comprobantes"]), None)
        if primero is None:
            self.panel = "comprobantes/_panel_vacio.html"
            return {}
        comprobante = Comprobante.objects.select_related("periodo").get(pk=primero.pk)
        return dict(contexto_inspector(comprobante), seleccionado_id=comprobante.pk)


class ComprobanteDetailView(ComprobanteEmpresaMixin, WorkspaceView):
    panel = "comprobantes/_panel_inspector.html"

    def contexto_panel(self):
        return contexto_inspector(self.get_comprobante())


class ComprobanteCreateView(EmpresaEscrituraMixin, WorkspaceView):
    """Ventana "Comprobante - Insertar": cabecera + líneas. Inserta ya contabilizado."""

    panel = "comprobantes/_panel_editor.html"

    def seleccionado_id(self):
        return None

    def build_forms(self):
        data = self.request.POST if self.request.method == "POST" else None
        form = ComprobanteForm(data)
        formset = DetalleFormSet(data, empresa=self.request.empresa, prefix="lineas")
        return form, formset

    def contexto_panel(self):
        form, formset = self.forms
        debe, haber = formset.totales() if formset.is_bound and formset.is_valid() else (None, None)
        return {
            "form": form,
            "formset": formset,
            "titulo": "Comprobante - Insertar",
            "total_debe": debe if debe is not None else Decimal("0"),
            "total_haber": haber if haber is not None else Decimal("0"),
        }

    def get(self, request, *args, **kwargs):
        self.forms = self.build_forms()
        return super().get(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        self.forms = form, formset = self.build_forms()
        # Se validan ambos para mostrar todos los errores a la vez.
        if form.is_valid() & formset.is_valid():
            d = form.cleaned_data
            try:
                comprobante = crear_comprobante(
                    empresa=request.empresa,
                    usuario=request.user,
                    fecha=d["fecha"],
                    descripcion=d["descripcion"],
                    prefijo=d["prefijo"],
                    detalles=formset.lineas(),
                )
            except ErrorContable as exc:
                form.add_error(None, str(exc))
            else:
                messages.success(request, f"Comprobante {comprobante.numero_formateado} insertado.")
                return redirect("comprobantes:detalle", pk=comprobante.pk)
        return self.render_to_response(self.get_context_data())


class ComprobanteAnularView(EmpresaEscrituraMixin, ComprobanteEmpresaMixin, WorkspaceView):
    """Confirmación (GET) y anulación (POST). El comprobante no se borra."""

    panel = "comprobantes/_panel_anular.html"

    def contexto_panel(self):
        return {"comprobante": self.get_comprobante()}

    def post(self, request, *args, **kwargs):
        comprobante = self.get_comprobante()
        try:
            comprobante = anular(comprobante, request.user)
        except ErrorContable as exc:
            messages.error(request, str(exc))
        else:
            messages.success(request, f"Comprobante {comprobante.numero_formateado} anulado.")
        return redirect("comprobantes:detalle", pk=comprobante.pk)

