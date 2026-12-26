from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from django import template

register = template.Library()


@register.filter
def ves(valor):
    """Formatea un monto como ``24.360,00`` (miles con punto, decimales con coma)."""
    try:
        monto = Decimal(str(valor if valor not in (None, "") else 0))
    except InvalidOperation:
        return ""
    monto = monto.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    entero, decimales = f"{abs(monto):,.2f}".split(".")
    signo = "-" if monto < 0 else ""
    return f"{signo}{entero.replace(',', '.')},{decimales}"


@register.filter
def iniciales(usuario):
    """Dos letras para el avatar: nombre y apellido, o las dos primeras del usuario."""
    nombre = (usuario.get_full_name() or "").split()
    if len(nombre) >= 2:
        return (nombre[0][0] + nombre[-1][0]).upper()
    return (usuario.get_username() or "?")[:2].upper()
