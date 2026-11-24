"""Excepciones del dominio contable.

Los services lanzan estas excepciones; las vistas las capturan y las muestran
como mensajes al usuario.
"""


class ErrorContable(Exception):
    """Base de todos los errores de reglas contables."""


class PermisoDenegado(ErrorContable):
    """El usuario no tiene el rol requerido en la empresa."""


class PeriodoInexistente(ErrorContable):
    """No existe un período contable para la fecha indicada."""


class PeriodoCerrado(ErrorContable):
    """El período contable está cerrado."""


class CuentaInvalida(ErrorContable):
    """Violación de reglas del plan de cuentas."""


class ComprobanteInvalido(ErrorContable):
    """El comprobante no cumple las reglas para la operación solicitada."""


class ComprobanteNoCuadrado(ComprobanteInvalido):
    """La suma del debe no es igual a la suma del haber."""


class ComprobanteInmutable(ComprobanteInvalido):
    """Se intentó modificar un comprobante contabilizado o anulado."""
