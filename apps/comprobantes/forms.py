import re
from decimal import Decimal

from django import forms
from django.forms import BaseFormSet, formset_factory

from apps.core.forms import EstiloFormMixin, FechaInput
from apps.cuentas.selectors import cuentas_imputables

from .models import Comprobante
from .services import PREFIJO_POR_DEFECTO


class ComprobanteForm(EstiloFormMixin, forms.Form):
    """Cabecera del comprobante. La persistencia se delega en ``services.py``."""

    fecha = forms.DateField(label="Fecha", widget=FechaInput())
    prefijo = forms.CharField(
        label="Número", max_length=2, min_length=2, initial=PREFIJO_POR_DEFECTO,
        validators=[],
    )
    descripcion = forms.CharField(
        label="Descripción", max_length=160, widget=forms.Textarea(attrs={"rows": 3})
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.aplicar_estilos()

    def clean_prefijo(self):
        prefijo = self.cleaned_data["prefijo"].strip()
        if not re.fullmatch(r"\d{2}", prefijo):
            raise forms.ValidationError("El prefijo debe tener 2 dígitos.")
        return prefijo


class DetalleForm(EstiloFormMixin, forms.Form):
    """Una línea: cuenta + importe al debe o al haber, más los datos de la ventana original."""

    cuenta = forms.ModelChoiceField(
        label="Cuenta", queryset=None, empty_label="— Seleccione cuenta —"
    )
    fecha_de_referencia = forms.DateField(label="Fecha Ref.", required=False, widget=FechaInput())
    numero_referencia = forms.CharField(label="Referencia", required=False, max_length=20)
    consecutivo_auxiliar = forms.IntegerField(label="Auxiliar", required=False, min_value=0)
    consecutivo_centro_de_costos = forms.IntegerField(label="CC", required=False, min_value=0)
    descripcion = forms.CharField(label="Descripción", required=False, max_length=160)
    debe = forms.DecimalField(
        label="Debe", required=False, min_value=Decimal("0"), max_digits=30, decimal_places=5,
        widget=forms.NumberInput(attrs={"step": "0.01", "min": "0", "class": "monto-debe text-right tabular-nums-mono"}),
    )
    haber = forms.DecimalField(
        label="Haber", required=False, min_value=Decimal("0"), max_digits=30, decimal_places=5,
        widget=forms.NumberInput(attrs={"step": "0.01", "min": "0", "class": "monto-haber text-right tabular-nums-mono"}),
    )
    es_asiento_diferencia_cambiaria = forms.BooleanField(label="Dif.Camb.", required=False)
    tasa_de_cambio = forms.DecimalField(
        label="Tasa", required=False, min_value=Decimal("0"), max_digits=30, decimal_places=5,
        widget=forms.NumberInput(attrs={"step": "any", "min": "0", "class": "text-right tabular-nums-mono"}),
    )

    def __init__(self, *args, empresa=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["cuenta"].queryset = cuentas_imputables(empresa)
        self.fields["cuenta"].label_from_instance = lambda c: f"{c.codigo} · {c.nombre}"
        self.aplicar_estilos()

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

    def full_clean(self):
        super().full_clean()
        if not self.is_bound or not self.errors:
            return
        resalte = "border-rose-500 ring-2 ring-rose-500/20"
        campos_con_error = [c for c in self.errors if c != "__all__"]
        if "__all__" in self.errors:
            campos_con_error.extend(["debe", "haber"])
        for nombre in campos_con_error:
            if nombre in self.fields:
                clase = self.fields[nombre].widget.attrs.get("class", "")
                if resalte not in clase:
                    self.fields[nombre].widget.attrs["class"] = f"{clase} {resalte}".strip()

    @property
    def errores_linea(self):
        """Lista ordenada de errores de la fila para agruparlos si hay 2 o más."""
        if not self.errors:
            return []
        salida = []
        for field in self:
            if field.name == "DELETE":
                continue
            for err in field.errors:
                salida.append({"etiqueta": field.label or field.name, "mensaje": err})
        for err in self.non_field_errors():
            salida.append({"etiqueta": "Importes", "mensaje": err})
        return salida


class BaseDetalleFormSet(BaseFormSet):
    """Valida mínimo de líneas antes de llegar a services."""

    def __init__(self, *args, empresa, **kwargs):
        self.empresa = empresa
        super().__init__(*args, **kwargs)

    def get_form_kwargs(self, index):
        kwargs = super().get_form_kwargs(index)
        kwargs["empresa"] = self.empresa
        return kwargs

    def lineas_sin_validar(self):
        return [f for f in self.forms if f.cleaned_data and not self._should_delete_form(f)]

    def lineas(self):
        """Líneas válidas (no vacías ni marcadas para borrar) como dicts para services."""
        if not self.is_valid():
            return []
        campos = (
            "cuenta", "debe", "haber", "descripcion", "fecha_de_referencia",
            "numero_referencia", "consecutivo_auxiliar", "consecutivo_centro_de_costos",
            "es_asiento_diferencia_cambiaria", "tasa_de_cambio",
        )
        return [{c: f.cleaned_data.get(c) for c in campos} for f in self.lineas_sin_validar()]

    def clean(self):
        super().clean()
        if any(self.errors):
            return
        if len(self.lineas_sin_validar()) < 2:
            raise forms.ValidationError("El comprobante debe tener al menos dos líneas.")

    def totales(self):
        """(debe, haber) de las líneas ya limpias; útil para mostrar el descuadre."""
        debe = haber = Decimal("0")
        for f in self.lineas_sin_validar():
            debe += f.cleaned_data.get("debe") or Decimal("0")
            haber += f.cleaned_data.get("haber") or Decimal("0")
        return debe, haber


DetalleFormSet = formset_factory(
    DetalleForm, formset=BaseDetalleFormSet, extra=2, can_delete=True, min_num=0
)


class FiltroComprobanteForm(EstiloFormMixin, forms.Form):
    """Filtros del listado: texto y estado (el período se elige en la barra superior)."""

    q = forms.CharField(label="Buscar", required=False)
    estado = forms.ChoiceField(
        label="Estado", required=False, choices=[("", "Todos")] + Comprobante.Estado.choices
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.aplicar_estilos()
        self.fields["q"].widget.attrs["placeholder"] = "Filtrar por número o descripción..."
