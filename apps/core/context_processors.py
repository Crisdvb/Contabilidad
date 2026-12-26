from django.conf import settings

# Ruta de navegación mostrada en la barra superior, según la app de la URL.
RUTAS = {
    "comprobantes": "Comprobantes / Listado de Comprobantes",
    "cuentas": "Cuentas",
}


def empresa_activa(request):
    """Variables de plantilla: empresa, rol, período activo y sección del menú."""
    user = getattr(request, "user", None)
    empresas = []
    periodos = []
    periodo = None
    if user is not None and user.is_authenticated:
        from apps.empresas.selectors import (
            empresas_de_usuario,
            periodo_activo,
            periodos_de_empresa,
        )

        empresas = empresas_de_usuario(user)
        empresa = getattr(request, "empresa", None)
        if empresa is not None:
            valor = request.session.get(settings.PERIODO_SESSION_KEY)
            periodo = periodo_activo(empresa, valor)
            periodos = list(periodos_de_empresa(empresa))
    match = getattr(request, "resolver_match", None)
    seccion = match.app_name if match else ""
    if seccion == "empresas" and match.url_name == "periodos":
        seccion_ruta = "Períodos"
    else:
        seccion_ruta = RUTAS.get(seccion, "")
    return {
        "breadcrumb": seccion_ruta,
        "seccion_activa": seccion,
        "periodo_activo": periodo,
        "periodos_empresa": periodos,
        "empresa_activa": getattr(request, "empresa", None),
        "rol_activo": getattr(request, "rol", None),
        "puede_escribir": bool(
            getattr(request, "empresa", None) is not None
            and getattr(request, "rol", None) in ("ADMIN", "CONTADOR")
        ),
        "empresas_usuario": empresas,
    }
