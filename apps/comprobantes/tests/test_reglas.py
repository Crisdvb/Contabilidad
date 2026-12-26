from datetime import date

from django.test import TestCase

from apps.comprobantes.models import Comprobante
from apps.comprobantes.services import anular, crear_comprobante
from apps.core.exceptions import (
    ComprobanteInmutable,
    CuentaInvalida,
    PeriodoCerrado,
    PeriodoInexistente,
    PermisoDenegado,
)
from apps.core.tests_base import ComprobanteTestMixin, crear_usuario, empresa_con_plan_minimo
from apps.empresas.models import Periodo, UsuarioEmpresa


class ReglasDeInsercionTests(ComprobanteTestMixin, TestCase):
    def test_cuenta_no_imputable(self):
        lineas = self._lineas()
        lineas[0]["cuenta"] = self.caja.padre  # cuenta de agrupación
        with self.assertRaises(CuentaInvalida):
            self._comprobante(detalles=lineas)

    def test_cuenta_de_otra_empresa(self):
        otra, caja, _ = empresa_con_plan_minimo(rif="J-98765432-1")
        lineas = self._lineas()
        lineas[0]["cuenta"] = caja
        with self.assertRaises(CuentaInvalida):
            self._comprobante(detalles=lineas)

    def test_periodo_inexistente_y_cerrado(self):
        with self.assertRaises(PeriodoInexistente):
            self._comprobante(fecha=date(2031, 1, 1))
        Periodo.objects.filter(empresa=self.empresa, mes=3).update(estado="CERRADO")
        with self.assertRaises(PeriodoCerrado):
            self._comprobante()

    def test_solo_roles_de_escritura(self):
        lector = crear_usuario("lector", self.empresa, rol=UsuarioEmpresa.Rol.CONSULTA)
        with self.assertRaises(PermisoDenegado):
            self._comprobante(usuario=lector)
        with self.assertRaises(PermisoDenegado):
            self._comprobante(usuario=crear_usuario("sin_rol"))

    def test_aislamiento_entre_empresas(self):
        otra, caja, ventas = empresa_con_plan_minimo(rif="J-98765432-1")
        crear_comprobante(
            empresa=otra, usuario=crear_usuario("otro", otra), fecha=self.fecha,
            descripcion="Ajeno",
            detalles=[
                {"cuenta": caja, "debe": "5", "haber": 0},
                {"cuenta": ventas, "debe": 0, "haber": "5"},
            ],
        )
        self._comprobante()
        self.assertEqual(Comprobante.objects.de_empresa(self.empresa).count(), 1)
        self.assertEqual(Comprobante.objects.de_empresa(otra).get().numero, "01000001")


class AnularComprobanteTests(ComprobanteTestMixin, TestCase):
    def test_anular_cambia_estado_y_no_borra(self):
        c = anular(self._comprobante(), self.contador)
        self.assertEqual((c.estado, c.fue_modificado, c.numero), ("A", "S", "01000001"))
        self.assertEqual(c.detalles.count(), 2)

    def test_no_se_anula_dos_veces(self):
        c = anular(self._comprobante(), self.contador)
        with self.assertRaises(ComprobanteInmutable):
            anular(c, self.contador)

    def test_anular_en_periodo_cerrado_falla(self):
        c = self._comprobante()
        Periodo.objects.filter(empresa=self.empresa, mes=3).update(estado="CERRADO")
        with self.assertRaises(PeriodoCerrado):
            anular(c, self.contador)

    def test_anular_exige_rol_de_escritura(self):
        c = self._comprobante()
        lector = crear_usuario("lector", self.empresa, rol=UsuarioEmpresa.Rol.CONSULTA)
        with self.assertRaises(PermisoDenegado):
            anular(c, lector)
