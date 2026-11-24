"""Lógica de negocio del plan de cuentas.

Reglas principales:
- El código es único por empresa.
- El padre debe pertenecer a la misma empresa, no puede crear ciclos y no puede
  ser una cuenta imputable (que acepta movimientos).
- El hijo hereda el tipo del padre; el nivel se calcula, no se digita.
- Una cuenta con hijos no puede aceptar movimientos.
- Una cuenta con movimientos no puede dejar de ser imputable.
- Una cuenta con subcuentas activas no puede desactivarse.
"""

from django.db import transaction

from apps.core.exceptions import CuentaInvalida

from .models import Cuenta

NATURALEZA_POR_TIPO = {
    Cuenta.Tipo.ACTIVO: Cuenta.Naturaleza.DEUDORA,
    Cuenta.Tipo.COSTO: Cuenta.Naturaleza.DEUDORA,
    Cuenta.Tipo.GASTO: Cuenta.Naturaleza.DEUDORA,
    Cuenta.Tipo.PASIVO: Cuenta.Naturaleza.ACREEDORA,
    Cuenta.Tipo.PATRIMONIO: Cuenta.Naturaleza.ACREEDORA,
    Cuenta.Tipo.INGRESO: Cuenta.Naturaleza.ACREEDORA,
}


def _tiene_movimientos(cuenta: Cuenta) -> bool:
    return cuenta.detalles.exists()


def _validar_padre(empresa, padre, cuenta=None):
    """Valida empresa, imputabilidad y ausencia de ciclos del padre."""
    if padre is None:
        return
    if padre.empresa_id != empresa.pk:
        raise CuentaInvalida("La cuenta padre pertenece a otra empresa.")
    if padre.acepta_movimientos:
        raise CuentaInvalida(
            f"La cuenta padre {padre.codigo} acepta movimientos; no puede tener subcuentas."
        )
    if cuenta is not None and cuenta.pk:
        actual = padre
        while actual is not None:
            if actual.pk == cuenta.pk:
                raise CuentaInvalida(
                    "La jerarquía no puede ser circular: el padre es descendiente de la cuenta."
                )
            actual = actual.padre


def _recalcular_nivel_descendientes(cuenta: Cuenta):
    for hija in cuenta.hijas.all():
        hija.nivel = cuenta.nivel + 1
        hija.save(update_fields=["nivel", "actualizado_en"])
        _recalcular_nivel_descendientes(hija)


@transaction.atomic
def crear_cuenta(
    *,
    empresa,
    codigo,
    nombre,
    padre=None,
    tipo=None,
    naturaleza=None,
    acepta_movimientos=False,
    activa=True,
) -> Cuenta:
    codigo = (codigo or "").strip()
    nombre = (nombre or "").strip()
    if not codigo or not nombre:
        raise CuentaInvalida("El código y el nombre son obligatorios.")
    if Cuenta.objects.de_empresa(empresa).filter(codigo=codigo).exists():
        raise CuentaInvalida(f"Ya existe una cuenta con el código {codigo} en la empresa.")

    _validar_padre(empresa, padre)

    if padre is not None:
        if tipo is not None and tipo != padre.tipo:
            raise CuentaInvalida("El tipo de la cuenta debe coincidir con el de su padre.")
        tipo = padre.tipo
        nivel = padre.nivel + 1
    else:
        if tipo is None:
            raise CuentaInvalida("Una cuenta raíz requiere indicar su tipo.")
        nivel = 1

    if tipo not in Cuenta.Tipo.values:
        raise CuentaInvalida(f"Tipo de cuenta inválido: {tipo}.")
    if naturaleza is None:
        naturaleza = NATURALEZA_POR_TIPO[tipo]
    if naturaleza not in Cuenta.Naturaleza.values:
        raise CuentaInvalida("Naturaleza inválida.")

    return Cuenta.objects.create(
        empresa=empresa,
        codigo=codigo,
        nombre=nombre,
        padre=padre,
        tipo=tipo,
        naturaleza=naturaleza,
        nivel=nivel,
        acepta_movimientos=acepta_movimientos,
        activa=activa,
    )


@transaction.atomic
def actualizar_cuenta(cuenta: Cuenta, **cambios) -> Cuenta:
    """Actualiza una cuenta. Campos admitidos: codigo, nombre, padre, naturaleza,
    acepta_movimientos, activa. El tipo se hereda del padre y no se cambia a mano."""
    permitidos = {"codigo", "nombre", "padre", "naturaleza", "acepta_movimientos", "activa"}
    desconocidos = set(cambios) - permitidos
    if desconocidos:
        raise CuentaInvalida(f"Campos no modificables: {', '.join(sorted(desconocidos))}.")

    cuenta = Cuenta.objects.select_for_update().get(pk=cuenta.pk)

    if "codigo" in cambios:
        codigo = (cambios["codigo"] or "").strip()
        if not codigo:
            raise CuentaInvalida("El código es obligatorio.")
        duplicada = (
            Cuenta.objects.de_empresa(cuenta.empresa)
            .filter(codigo=codigo)
            .exclude(pk=cuenta.pk)
            .exists()
        )
        if duplicada:
            raise CuentaInvalida(f"Ya existe una cuenta con el código {codigo} en la empresa.")
        cuenta.codigo = codigo

    if "nombre" in cambios:
        nombre = (cambios["nombre"] or "").strip()
        if not nombre:
            raise CuentaInvalida("El nombre es obligatorio.")
        cuenta.nombre = nombre

    recalcular = False
    if "padre" in cambios:
        nuevo_padre = cambios["padre"]
        if nuevo_padre != cuenta.padre:
            if _tiene_movimientos(cuenta):
                raise CuentaInvalida("No se puede mover una cuenta que ya tiene movimientos.")
            _validar_padre(cuenta.empresa, nuevo_padre, cuenta)
            if nuevo_padre is not None and nuevo_padre.tipo != cuenta.tipo:
                raise CuentaInvalida("El nuevo padre debe ser del mismo tipo que la cuenta.")
            cuenta.padre = nuevo_padre
            cuenta.nivel = (nuevo_padre.nivel + 1) if nuevo_padre else 1
            recalcular = True

    if "naturaleza" in cambios:
        if cambios["naturaleza"] not in Cuenta.Naturaleza.values:
            raise CuentaInvalida("Naturaleza inválida.")
        cuenta.naturaleza = cambios["naturaleza"]

    if "acepta_movimientos" in cambios:
        acepta = bool(cambios["acepta_movimientos"])
        if acepta and cuenta.hijas.exists():
            raise CuentaInvalida("Una cuenta con subcuentas no puede aceptar movimientos.")
        if not acepta and cuenta.acepta_movimientos and _tiene_movimientos(cuenta):
            raise CuentaInvalida("La cuenta tiene movimientos; debe seguir aceptándolos.")
        cuenta.acepta_movimientos = acepta

    if "activa" in cambios:
        activa = bool(cambios["activa"])
        if not activa and cuenta.hijas.filter(activa=True).exists():
            raise CuentaInvalida("No se puede desactivar una cuenta con subcuentas activas.")
        cuenta.activa = activa

    cuenta.save()
    if recalcular:
        _recalcular_nivel_descendientes(cuenta)
    return cuenta


@transaction.atomic
def eliminar_cuenta(cuenta: Cuenta) -> None:
    """Elimina una cuenta solo si no tiene subcuentas ni movimientos.

    Si ya tiene historial, la alternativa correcta es desactivarla.
    """
    cuenta = Cuenta.objects.select_for_update().get(pk=cuenta.pk)
    if cuenta.hijas.exists():
        raise CuentaInvalida("No se puede eliminar una cuenta con subcuentas.")
    if _tiene_movimientos(cuenta):
        raise CuentaInvalida(
            "La cuenta tiene movimientos y no puede eliminarse; desactívela en su lugar."
        )
    cuenta.delete()


def desactivar_cuenta(cuenta: Cuenta) -> Cuenta:
    """Desactiva una cuenta (no se borra, para conservar el historial)."""
    return actualizar_cuenta(cuenta, activa=False)


def validar_cuenta_imputable(cuenta: Cuenta, empresa):
    """Lanza ``CuentaInvalida`` si la cuenta no puede recibir movimientos en ``empresa``."""
    if cuenta.empresa_id != empresa.pk:
        raise CuentaInvalida(f"La cuenta {cuenta.codigo} pertenece a otra empresa.")
    if not cuenta.activa:
        raise CuentaInvalida(f"La cuenta {cuenta.codigo} está inactiva.")
    if not cuenta.acepta_movimientos:
        raise CuentaInvalida(f"La cuenta {cuenta.codigo} no acepta movimientos.")
