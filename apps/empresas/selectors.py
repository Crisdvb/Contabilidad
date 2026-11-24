"""Consultas de solo lectura del dominio de empresas."""

from .models import Empresa, Periodo, UsuarioEmpresa


def empresas_de_usuario(usuario):
    """Empresas activas a las que el usuario puede acceder."""
    if usuario.is_superuser:
        return list(Empresa.objects.filter(activa=True))
    return list(
        Empresa.objects.filter(activa=True, membresias__usuario=usuario).distinct()
    )


def empresa_para_usuario(usuario, empresa_id):
    """Devuelve ``(empresa, rol)`` válidos para el usuario.

    Si ``empresa_id`` no es válido o no pertenece al usuario, y éste tiene una
    única empresa, la selecciona automáticamente. Si no, devuelve ``(None, None)``.
    """
    empresas = empresas_de_usuario(usuario)
    empresa = next((e for e in empresas if e.pk == empresa_id), None)
    if empresa is None and len(empresas) == 1:
        empresa = empresas[0]
    if empresa is None:
        return None, None
    return empresa, rol_en_empresa(usuario, empresa)


def rol_en_empresa(usuario, empresa):
    if usuario.is_superuser:
        return UsuarioEmpresa.Rol.ADMIN
    return (
        UsuarioEmpresa.objects.filter(usuario=usuario, empresa=empresa)
        .values_list("rol", flat=True)
        .first()
    )


def periodos_de_empresa(empresa, anio=None):
    qs = Periodo.objects.de_empresa(empresa)
    if anio is not None:
        qs = qs.filter(anio=anio)
    return qs.order_by("-anio", "-mes")
