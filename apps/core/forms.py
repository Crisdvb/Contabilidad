from django import forms


class BootstrapFormMixin:
    """Agrega las clases de Bootstrap 5 a los widgets (para render manual sin crispy)."""

    def aplicar_bootstrap(self):
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                clase = "form-check-input"
            elif isinstance(widget, (forms.Select, forms.SelectMultiple)):
                clase = "form-select"
            else:
                clase = "form-control"
            widget.attrs["class"] = f'{widget.attrs.get("class", "")} {clase}'.strip()


class FechaInput(forms.DateInput):
    """Input de fecha HTML5 (type=date) con formato ISO."""

    input_type = "date"

    def __init__(self, attrs=None):
        super().__init__(attrs=attrs, format="%Y-%m-%d")
