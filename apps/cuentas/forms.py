from django import forms
from django.core.validators import RegexValidator

from apps.core.forms import BootstrapFormMixin

from .models import Cuenta
from .selectors import cuentas_padre_posibles
from .services import actualizar_cuenta, crear_cuenta

codigo_validator = RegexValidator(
    r"^[0-9A-Za-z][0-9A-Za-z.\-]*$",
    "Use solo letras, números, puntos y guiones (ej.: 1.1.01.001).",
)


class CuentaForm(BootstrapFormMixin, forms.Form):
    """Alta y edición de una cuenta. La persistencia se delega en ``services.py``."""

    codigo = forms.CharField(label="Código", max_length=20, validators=[codigo_validator])
    nombre = forms.CharField(label="Nombre", max_length=150)
    padre = forms.ModelChoiceField(
        label="Cuenta padre",
        queryset=Cuenta.objects.none(),
        required=False,
        empty_label="— Cuenta raíz (sin padre) —",
    )
    tipo = forms.ChoiceField(
        label="Tipo",
        required=False,
        choices=[("", "---------")] + Cuenta.Tipo.choices,
        help_text="Solo se indica en cuentas raíz; las demás lo heredan del padre.",
    )
    naturaleza = forms.ChoiceField(
        label="Naturaleza",
        required=False,
        choices=[("", "Automática según el tipo")] + Cuenta.Naturaleza.choices,
        help_text="Cámbiela solo en cuentas de contrapartida (ej.: depreciación acumulada).",
    )
    acepta_movimientos = forms.BooleanField(
        label="Acepta movimientos (imputable)",
        required=False,
        help_text="Solo las cuentas sin subcuentas pueden recibir asientos.",
    )
    activa = forms.BooleanField(label="Activa", required=False, initial=True)

    def __init__(self, *args, empresa, cuenta=None, **kwargs):
        if cuenta is not None:
            kwargs.setdefault(
                "initial",
                {
                    "codigo": cuenta.codigo,
                    "nombre": cuenta.nombre,
                    "padre": cuenta.padre_id,
                    "tipo": cuenta.tipo,
                    "naturaleza": cuenta.naturaleza,
                    "acepta_movimientos": cuenta.acepta_movimientos,
                    "activa": cuenta.activa,
                },
            )
        super().__init__(*args, **kwargs)
        self.empresa = empresa
        self.cuenta = cuenta
        self.fields["padre"].queryset = cuentas_padre_posibles(empresa, cuenta)
        if cuenta is not None:
            # El tipo se hereda del padre y no se modifica a mano.
            self.fields["tipo"].disabled = True
        self.aplicar_bootstrap()

    def clean_codigo(self):
        codigo = self.cleaned_data["codigo"].strip()
        duplicadas = Cuenta.objects.de_empresa(self.empresa).filter(codigo=codigo)
        if self.cuenta is not None:
            duplicadas = duplicadas.exclude(pk=self.cuenta.pk)
        if duplicadas.exists():
            raise forms.ValidationError(f"Ya existe una cuenta con el código {codigo}.")
        return codigo

    def clean(self):
        cleaned = super().clean()
        if self.cuenta is None:
            padre, tipo = cleaned.get("padre"), cleaned.get("tipo")
            if padre is None and not tipo and "padre" not in self.errors:
                self.add_error("tipo", "Una cuenta raíz requiere indicar su tipo.")
            elif padre is not None and tipo and tipo != padre.tipo:
                self.add_error("tipo", "El tipo debe coincidir con el de la cuenta padre.")
        return cleaned

    def guardar(self):
        """Crea o actualiza la cuenta mediante services. Puede lanzar ``ErrorContable``."""
        d = self.cleaned_data
        if self.cuenta is None:
            return crear_cuenta(
                empresa=self.empresa,
                codigo=d["codigo"],
                nombre=d["nombre"],
                padre=d["padre"],
                tipo=d["tipo"] or None,
                naturaleza=d["naturaleza"] or None,
                acepta_movimientos=d["acepta_movimientos"],
                activa=d["activa"],
            )
        cambios = {
            "codigo": d["codigo"],
            "nombre": d["nombre"],
            "padre": d["padre"],
            "acepta_movimientos": d["acepta_movimientos"],
            "activa": d["activa"],
        }
        if d["naturaleza"]:
            cambios["naturaleza"] = d["naturaleza"]
        return actualizar_cuenta(self.cuenta, **cambios)


class FiltroCuentaForm(BootstrapFormMixin, forms.Form):
    q = forms.CharField(label="Buscar", required=False)
    tipo = forms.ChoiceField(
        label="Tipo", required=False, choices=[("", "Todos")] + Cuenta.Tipo.choices
    )
    estado = forms.ChoiceField(
        label="Estado",
        required=False,
        choices=[("", "Todas"), ("activas", "Activas"), ("inactivas", "Inactivas")],
    )
    imputable = forms.ChoiceField(
        label="Imputable",
        required=False,
        choices=[("", "Todas"), ("si", "Solo imputables"), ("no", "Solo de agrupación")],
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.aplicar_bootstrap()
        self.fields["q"].widget.attrs["placeholder"] = "Código o nombre"
