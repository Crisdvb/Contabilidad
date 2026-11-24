def empresa_activa(request):
    """Variables de plantilla: empresa activa, rol y empresas del usuario."""
    user = getattr(request, "user", None)
    empresas = []
    if user is not None and user.is_authenticated:
        from apps.empresas.selectors import empresas_de_usuario

        empresas = empresas_de_usuario(user)
    return {
        "empresa_activa": getattr(request, "empresa", None),
        "rol_activo": getattr(request, "rol", None),
        "puede_escribir": bool(
            getattr(request, "empresa", None) is not None
            and getattr(request, "rol", None) in ("ADMIN", "CONTADOR")
        ),
        "empresas_usuario": empresas,
    }
