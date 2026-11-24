from decimal import Decimal

from django import forms
from django.forms import BaseFormSet, formset_factory

from apps.core.forms import BootstrapFormMixin, FechaInput
from apps.cuentas.selectors import cuentas_imputables

from .models import Comprobante, TipoComprobante


class ComprobanteForm(BootstrapFormMixin, forms.Form):
    """Cabecera del comprobante. La persistencia se delega en ``services.py``."""

    tipo = forms.ChoiceField(label="Tipo", choices=TipoComprobante.choices)
    fecha = forms.DateField(label="Fecha", widget=FechaInput())
    glosa = forms.CharField(label="Glosa", max_length=255)

    def __init__(self, *args, comprobante=None, **kwargs):
        if comprobante is not None:
            kwargs.setdefault(
                "initial",
                {"tipo": comprobante.tipo, "fecha": comprobante.fecha, "glosa": comprobante.glosa},
            )
        super().__init__(*args, **kwargs)
        self.aplicar_bootstrap()


class DetalleForm(BootstrapFormMixin, forms.Form):
    """Una línea del comprobante: cuenta + importe al debe o al haber."""

    cuenta = forms.ModelChoiceField(
        label="Cuenta", queryset=None, empty_label="— Seleccione cuenta —"
    )
    debe = forms.DecimalField(
        label="Debe", required=False, min_value=Decimal("0"), max_digits=18, decimal_places=2,
        widget=forms.NumberInput(attrs={"step": "0.01", "min": "0", "class": "monto-debe text-end"}),
    )
    haber = forms.DecimalField(
        label="Haber", required=False, min_value=Decimal("0"), max_digits=18, decimal_places=2,
        widget=forms.NumberInput(attrs={"step": "0.01", "min": "0", "class": "monto-haber text-end"}),
    )
    glosa = forms.CharField(label="Glosa de línea", required=False, max_length=255)

    def __init__(self, *args, empresa=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["cuenta"].queryset = cuentas_imputables(empresa)
        self.fields["cuenta"].label_from_instance = lambda c: f"{c.codigo} · {c.nombre}"
        self.aplicar_bootstrap()

    def clean(self):
        cleaned = super().clean()
        debe = cleaned.get("debe") or Decimal("0")
        haber = cleaned.get("haber") or Decimal("0")
        if "debe" in self.errors or "haber" in self.errors:
            return cleaned
        if debe > 0 and haber > 0:
            raise forms.ValidationError("Indique el importe en el debe o en el haber, no en ambos.")
        if debe == 0 and haber == 0:
            raise forms.ValidationError("Indique un importe mayor que cero en el debe o en el haber.")
        cleaned["debe"], cleaned["haber"] = debe, haber
        return cleaned


class BaseDetalleFormSet(BaseFormSet):
    """Valida mínimo de líneas y cuadratura antes de llegar a services."""

    def get_form_kwargs(self, index):
        kwargs = super().get_form_kwargs(index)
        kwargs["empresa"] = self.empresa
        return kwargs

    def __init__(self, *args, empresa, **kwargs):
        self.empresa = empresa
        super().__init__(*args, **kwargs)

    def lineas(self):
        """Líneas válidas (no vacías ni marcadas para borrar) como dicts para services."""
        if not self.is_valid():
            return []
        return [
            {
                "cuenta": f.cleaned_data["cuenta"],
                "debe": f.cleaned_data["debe"],
                "haber": f.cleaned_data["haber"],
                "glosa": f.cleaned_data.get("glosa", ""),
            }
            for f in self.forms
            if f.cleaned_data and not self._should_delete_form(f)
        ]

    def clean(self):
        super().clean()
        if any(self.errors):
            return
        lineas = self.lineas_sin_validar()
        if len(lineas) < 2:
            raise forms.ValidationError("El comprobante debe tener al menos dos líneas.")

    def lineas_sin_validar(self):
        return [
            f for f in self.forms
            if f.cleaned_data and not self._should_delete_form(f)
        ]

    def totales(self):
        """(debe, haber) de las líneas ya limpias; útil para mostrar el descuadre."""
        debe = haber = Decimal("0.00")
        for f in self.lineas_sin_validar():
            debe += f.cleaned_data.get("debe") or Decimal("0")
            haber += f.cleaned_data.get("haber") or Decimal("0")
        return debe, haber


DetalleFormSet = formset_factory(
    DetalleForm, formset=BaseDetalleFormSet, extra=2, can_delete=True, min_num=0
)
# Al editar, las líneas existentes vienen como "initial" y no se agregan filas vacías.
DetalleFormSetEdicion = formset_factory(
    DetalleForm, formset=BaseDetalleFormSet, extra=0, can_delete=True, min_num=0
)


class FiltroComprobanteForm(BootstrapFormMixin, forms.Form):
    q = forms.CharField(label="Buscar", required=False)
    tipo = forms.ChoiceField(
        label="Tipo", required=False, choices=[("", "Todos")] + TipoComprobante.choices
    )
    estado = forms.ChoiceField(
        label="Estado", required=False, choices=[("", "Todos")] + Comprobante.Estado.choices
    )
    desde = forms.DateField(label="Desde", required=False, widget=FechaInput())
    hasta = forms.DateField(label="Hasta", required=False, widget=FechaInput())

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.aplicar_bootstrap()
        self.fields["q"].widget.attrs["placeholder"] = "Glosa o número"


class AnulacionForm(BootstrapFormMixin, forms.Form):
    motivo = forms.CharField(
        label="Motivo de la anulación", max_length=255, widget=forms.Textarea(attrs={"rows": 3})
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.aplicar_bootstrap()
