"""Utilidades compartidas por los tests de las apps."""

from datetime import date

from django.contrib.auth import get_user_model

from apps.cuentas.services import crear_cuenta
from apps.empresas.models import Empresa, UsuarioEmpresa
from apps.empresas.services import crear_ejercicio

User = get_user_model()


def crear_empresa(rif="J-12345678-9", razon_social="Empresa de Prueba C.A."):
    return Empresa.objects.create(rif=rif, razon_social=razon_social)


def crear_usuario(username, empresa=None, rol=UsuarioEmpresa.Rol.CONTADOR):
    usuario = User.objects.create_user(username=username, password="clave-de-prueba-123")
    if empresa is not None:
        UsuarioEmpresa.objects.create(usuario=usuario, empresa=empresa, rol=rol)
    return usuario


class ComprobanteTestMixin:
    """setUp y helpers comunes para los tests de comprobantes."""

    def setUp(self):
        self.empresa, self.caja, self.ventas = empresa_con_plan_minimo()
        self.contador = crear_usuario("contador", self.empresa)
        self.fecha = date(2026, 3, 15)

    def _lineas(self, monto="100.00"):
        return [
            {"cuenta": self.caja, "debe": monto, "haber": 0, "descripcion": "Cobro"},
            {"cuenta": self.ventas, "debe": 0, "haber": monto, "descripcion": "Venta"},
        ]

    def _comprobante(self, **kw):
        """Inserta un comprobante (ya contabilizado) con valores por defecto."""
        from apps.comprobantes.services import crear_comprobante

        datos = dict(
            empresa=self.empresa, usuario=self.contador,
            fecha=self.fecha, descripcion="Venta de contado", detalles=self._lineas(),
        )
        datos.update(kw)
        return crear_comprobante(**datos)


def empresa_con_plan_minimo(rif="J-12345678-9", anio=2026):
    """Empresa con ejercicio creado y cuentas Caja (activo) e Ingresos (ingreso) imputables."""
    empresa = crear_empresa(rif=rif)
    crear_ejercicio(empresa, anio)
    activo = crear_cuenta(empresa=empresa, codigo="1", nombre="ACTIVO", tipo="ACTIVO")
    caja = crear_cuenta(
        empresa=empresa, codigo="1.01", nombre="Caja", padre=activo, acepta_movimientos=True
    )
    ingreso = crear_cuenta(empresa=empresa, codigo="4", nombre="INGRESOS", tipo="INGRESO")
    ventas = crear_cuenta(
        empresa=empresa, codigo="4.01", nombre="Ventas", padre=ingreso, acepta_movimientos=True
    )
    return empresa, caja, ventas
