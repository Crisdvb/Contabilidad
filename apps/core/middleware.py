from django.conf import settings


class EmpresaActivaMiddleware:
    """Expone ``request.empresa`` y ``request.rol`` a partir de la sesión.

    La empresa activa se guarda en sesión (``settings.EMPRESA_SESSION_KEY``) y se
    valida en cada petición contra las membresías del usuario, para que nadie
    pueda operar sobre una empresa a la que no pertenece.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):

        valor = request

        request.empresa = None
        request.rol = None

        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            # Import diferido: evita ciclos al cargar apps.
            from apps.empresas.selectors import empresa_para_usuario

            empresa_id = request.session.get(settings.EMPRESA_SESSION_KEY)
            empresa, rol = empresa_para_usuario(user, empresa_id)
            request.empresa = empresa
            request.rol = rol
            if empresa is None and empresa_id is not None:
                request.session.pop(settings.EMPRESA_SESSION_KEY, None)
            elif empresa is not None and empresa.pk != empresa_id:
                request.session[settings.EMPRESA_SESSION_KEY] = empresa.pk

        return self.get_response(request)
