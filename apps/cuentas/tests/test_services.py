from django.test import TestCase

from apps.core.exceptions import CuentaInvalida
from apps.core.tests_base import crear_empresa
from apps.cuentas.models import Cuenta
from apps.cuentas.services import (
    actualizar_cuenta,
    crear_cuenta,
    desactivar_cuenta,
    validar_cuenta_imputable,
)


class CuentaServicesTests(TestCase):
    def setUp(self):
        self.empresa = crear_empresa()
        self.otra = crear_empresa(rif="J-98765432-1", razon_social="Otra C.A.")
        self.activo = crear_cuenta(empresa=self.empresa, codigo="1", nombre="ACTIVO", tipo="ACTIVO")

    def test_raiz_requiere_tipo(self):
        with self.assertRaises(CuentaInvalida):
            crear_cuenta(empresa=self.empresa, codigo="9", nombre="Sin tipo")

    def test_hija_hereda_tipo_nivel_y_naturaleza(self):
        hija = crear_cuenta(empresa=self.empresa, codigo="1.1", nombre="Corriente", padre=self.activo)
        self.assertEqual(hija.tipo, Cuenta.Tipo.ACTIVO)
        self.assertEqual(hija.nivel, 2)
        self.assertEqual(hija.naturaleza, Cuenta.Naturaleza.DEUDORA)

    def test_codigo_unico_por_empresa_pero_repetible_entre_empresas(self):
        with self.assertRaises(CuentaInvalida):
            crear_cuenta(empresa=self.empresa, codigo="1", nombre="Duplicada", tipo="ACTIVO")
        crear_cuenta(empresa=self.otra, codigo="1", nombre="ACTIVO", tipo="ACTIVO")

    def test_padre_de_otra_empresa_rechazado(self):
        with self.assertRaises(CuentaInvalida):
            crear_cuenta(empresa=self.otra, codigo="1.1", nombre="X", padre=self.activo)

    def test_padre_imputable_no_puede_tener_hijas(self):
        hoja = crear_cuenta(
            empresa=self.empresa, codigo="1.1", nombre="Caja", padre=self.activo, acepta_movimientos=True
        )
        with self.assertRaises(CuentaInvalida):
            crear_cuenta(empresa=self.empresa, codigo="1.1.1", nombre="Sub", padre=hoja)

    def test_ciclo_en_jerarquia_rechazado(self):
        hija = crear_cuenta(empresa=self.empresa, codigo="1.1", nombre="H", padre=self.activo)
        with self.assertRaises(CuentaInvalida):
            actualizar_cuenta(self.activo, padre=hija)

    def test_mover_cuenta_recalcula_niveles_de_descendientes(self):
        a = crear_cuenta(empresa=self.empresa, codigo="1.1", nombre="A", padre=self.activo)
        b = crear_cuenta(empresa=self.empresa, codigo="1.2", nombre="B", padre=self.activo)
        nieta = crear_cuenta(empresa=self.empresa, codigo="1.1.1", nombre="N", padre=a)
        actualizar_cuenta(a, padre=b)
        nieta.refresh_from_db()
        self.assertEqual(nieta.nivel, 4)

    def test_no_desactivar_con_hijas_activas(self):
        crear_cuenta(empresa=self.empresa, codigo="1.1", nombre="H", padre=self.activo)
        with self.assertRaises(CuentaInvalida):
            desactivar_cuenta(self.activo)

    def test_validar_cuenta_imputable(self):
        hoja = crear_cuenta(
            empresa=self.empresa, codigo="1.1", nombre="Caja", padre=self.activo, acepta_movimientos=True
        )
        validar_cuenta_imputable(hoja, self.empresa)
        with self.assertRaises(CuentaInvalida):
            validar_cuenta_imputable(self.activo, self.empresa)  # no imputable
        with self.assertRaises(CuentaInvalida):
            validar_cuenta_imputable(hoja, self.otra)  # otra empresa
        desactivar_cuenta(hoja)
        hoja.refresh_from_db()
        with self.assertRaises(CuentaInvalida):
            validar_cuenta_imputable(hoja, self.empresa)  # inactiva
