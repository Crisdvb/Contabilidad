from datetime import date
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.test import TestCase

from apps.comprobantes.models import Comprobante, Correlativo, DetalleComprobante
from apps.comprobantes.services import actualizar_borrador, contabilizar
from apps.core.exceptions import (
    ComprobanteInmutable,
    ComprobanteInvalido,
    ComprobanteNoCuadrado,
    CuentaInvalida,
    PeriodoCerrado,
    PeriodoInexistente,
)
from apps.core.tests_base import ComprobanteTestMixin, empresa_con_plan_minimo
from apps.empresas.models import Periodo
from apps.empresas.services import cerrar_periodo, obtener_periodo


class CreacionYContabilizacionTests(ComprobanteTestMixin, TestCase):
    def test_crea_borrador_sin_numero(self):
        c = self._borrador()
        self.assertEqual(c.estado, Comprobante.Estado.BORRADOR)
        self.assertIsNone(c.numero)
        self.assertEqual(c.detalles.count(), 2)
        self.assertEqual(c.periodo.mes, 3)

    def test_fecha_sin_periodo_rechazada(self):
        with self.assertRaises(PeriodoInexistente):
            self._borrador(fecha=date(2030, 1, 1))

    def test_periodo_cerrado_rechazado(self):
        cerrar_periodo(obtener_periodo(self.empresa, self.fecha), self.contador)
        with self.assertRaises(PeriodoCerrado):
            self._borrador()

    def test_linea_con_debe_y_haber_rechazada(self):
        with self.assertRaises(ComprobanteInvalido):
            self._borrador(detalles=[{"cuenta": self.caja, "debe": 5, "haber": 5}])

    def test_monto_con_mas_de_dos_decimales_rechazado(self):
        with self.assertRaises(ComprobanteInvalido):
            self._borrador(detalles=self._lineas("10.005"))

    def test_cuenta_no_imputable_rechazada(self):
        with self.assertRaises(CuentaInvalida):
            self._borrador(detalles=[{"cuenta": self.caja.padre, "debe": 10, "haber": 0}])

    def test_cuenta_de_otra_empresa_rechazada(self):
        _, caja_ajena, ventas_ajena = empresa_con_plan_minimo(rif="J-11111111-1")
        with self.assertRaises(CuentaInvalida):
            self._borrador(detalles=[
                {"cuenta": caja_ajena, "debe": 10, "haber": 0},
                {"cuenta": ventas_ajena, "debe": 0, "haber": 10},
            ])

    def test_contabilizar_asigna_correlativos_consecutivos(self):
        c1 = contabilizar(self._borrador(), self.contador)
        c2 = contabilizar(self._borrador(), self.contador)
        self.assertEqual((c1.numero, c2.numero), (1, 2))
        self.assertEqual(c1.estado, Comprobante.Estado.CONTABILIZADO)
        correlativo = Correlativo.objects.get(empresa=self.empresa, tipo="DIARIO")
        self.assertEqual(correlativo.ultimo_numero, 2)

    def test_correlativo_independiente_por_tipo(self):
        d = contabilizar(self._borrador(), self.contador)
        i = contabilizar(self._borrador(tipo="INGRESO"), self.contador)
        self.assertEqual((d.numero, i.numero), (1, 1))

    def test_descuadrado_no_se_contabiliza(self):
        c = self._borrador(detalles=[
            {"cuenta": self.caja, "debe": "100.00", "haber": 0},
            {"cuenta": self.ventas, "debe": 0, "haber": "90.00"},
        ])
        with self.assertRaises(ComprobanteNoCuadrado):
            contabilizar(c, self.contador)
        c.refresh_from_db()
        self.assertEqual(c.estado, Comprobante.Estado.BORRADOR)
        self.assertIsNone(c.numero)

    def test_menos_de_dos_lineas_no_se_contabiliza(self):
        c = self._borrador(detalles=[{"cuenta": self.caja, "debe": 10, "haber": 0}])
        with self.assertRaises(ComprobanteInvalido):
            contabilizar(c, self.contador)

    def test_contabilizado_es_inmutable(self):
        c = contabilizar(self._borrador(), self.contador)
        with self.assertRaises(ComprobanteInmutable):
            actualizar_borrador(
                c, usuario=self.contador, fecha=self.fecha, glosa="x", detalles=self._lineas()
            )
        with self.assertRaises(ComprobanteInmutable):
            contabilizar(c, self.contador)

    def test_actualizar_borrador_reemplaza_lineas(self):
        c = self._borrador()
        actualizar_borrador(
            c, usuario=self.contador, fecha=self.fecha, glosa="Nueva",
            detalles=self._lineas("250.00"),
        )
        c.refresh_from_db()
        self.assertEqual(c.glosa, "Nueva")
        self.assertEqual(c.detalles.count(), 2)
        self.assertEqual(c.detalles.get(cuenta=self.caja).debe, Decimal("250.00"))

    def test_borrador_no_se_contabiliza_si_su_periodo_se_cerro(self):
        c = self._borrador()
        Periodo.objects.filter(pk=c.periodo_id).update(estado=Periodo.Estado.CERRADO)
        with self.assertRaises(PeriodoCerrado):
            contabilizar(c, self.contador)

    def test_constraint_bd_rechaza_detalle_con_ambos_lados(self):
        c = self._borrador()
        with self.assertRaises(IntegrityError), transaction.atomic():
            DetalleComprobante.objects.create(
                comprobante=c, cuenta=self.caja, debe=Decimal("1"), haber=Decimal("1")
            )
