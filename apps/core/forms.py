from django import forms
from django.contrib.auth.forms import AuthenticationForm


CLASE_INPUT = (
    "w-full px-3 py-1.5 rounded-lg bg-slate-50 dark:bg-[#151b27] border border-slate-200 "
    "dark:border-[#273248] text-xs text-slate-900 dark:text-slate-100 "
    "placeholder:text-slate-400 focus:outline-none focus:border-indigo-500"
)
CLASE_CHECKBOX = "h-4 w-4 rounded border-slate-300 accent-indigo-600"


class EstiloFormMixin:
    """Agrega las clases de Tailwind a los widgets (render manual de los campos)."""

    def aplicar_estilos(self):
        for field in self.fields.values():
            widget = field.widget
            clase = CLASE_CHECKBOX if isinstance(widget, forms.CheckboxInput) else CLASE_INPUT
            widget.attrs["class"] = f'{widget.attrs.get("class", "")} {clase}'.strip()


class FechaInput(forms.DateInput):
    """Input de fecha HTML5 (type=date) con formato ISO."""

    input_type = "date"

    def __init__(self, attrs=None):
        super().__init__(attrs=attrs, format="%Y-%m-%d")


class LoginForm(EstiloFormMixin, AuthenticationForm):
    """Formulario de ingreso con los estilos de la aplicación."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.aplicar_estilos()

