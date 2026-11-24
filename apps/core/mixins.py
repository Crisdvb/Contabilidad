from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import redirect


class EmpresaRequiredMixin(LoginRequiredMixin):
    """Exige usuario autenticado y empresa activa.

    ``roles_permitidos``: iterable de roles aceptados (``None`` = cualquiera).
    Los superusuarios siempre pasan.
    """

    roles_permitidos = None

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if request.empresa is None:
            messages.info(request, "Seleccione una empresa para continuar.")
            return redirect("empresas:seleccionar")
        if (
            self.roles_permitidos is not None
            and not request.user.is_superuser
            and request.rol not in self.roles_permitidos
        ):
            messages.error(request, "No tiene permisos para acceder a esta sección.")
            return redirect("home")
        return super().dispatch(request, *args, **kwargs)


class EmpresaEscrituraMixin(EmpresaRequiredMixin):
    """Igual que ``EmpresaRequiredMixin`` pero solo para roles que pueden escribir."""

    roles_permitidos = ("ADMIN", "CONTADOR")
