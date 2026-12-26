from datetime import date
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.test import TestCase

from apps.comprobantes.models import Comprobante, DetalleComprobante
from apps.core.exceptions import ComprobanteInvalido, ComprobanteNoCuadrado
from apps.core.tests_base import ComprobanteTestMixin


class InsertarComprobanteTests(ComprobanteTestMixin, TestCase):
    def test_inserta_contabilizado_con_estructura_sqlserver(self):
        c = self._comprobante()
        self.assertEqual(c.estado, "C")
        self.assertEqual(c.consecutivo, 1)
        self.assertEqual(c.numero, "01000001")
        self.assertEqual(len(c.numero), 8)
        self.assertEqual(c.numero_formateado, "01 - 000001")
        self.assertEqual((c.empresa, c.periodo.mes), (self.empresa, 3))
        self.assertEqual((c.total_debe, c.total_haber), (Decimal("100"), Decimal("100")))
        self.assertEqual(c.nombre_operador, "contador")
        self.assertEqual(c.generado_por, self.contador.pk)
        self.assertIsNotNone(c.fecha_ultima_modificacion)

    def test_lineas_heredan_compania_periodo_y_consecutivo(self):
        c = self._comprobante()
        lineas = list(c.detalles.all())
        self.assertEqual([d.consecutivo for d in lineas], [1, 2])
        for d in lineas:
            self.assertEqual((d.empresa, d.periodo), (c.empresa, c.periodo))
            self.assertEqual(d.consecutivo_comprobante, c.consecutivo)
            self.assertEqual(d.fecha_comprobante, c.fecha)
            self.assertEqual(d.contabilizado, "S")
        self.assertEqual(lineas[0].monto_debe, Decimal("100"))
        self.assertEqual(lineas[1].monto_haber, Decimal("100"))

    def test_valores_por_defecto_de_marcas(self):
        d = self._comprobante().detalles.first()
        self.assertEqual(
            (d.conciliado_sn, d.afecta_efectivo, d.es_asiento_de_activo_fijo), ("N", "N", "N")
        )
        self.assertEqual(d.tasa_de_cambio, Decimal("1"))
        self.assertFalse(d.es_asiento_diferencia_cambiaria)

    def test_guarda_campos_opcionales_de_linea(self):
        lineas = self._lineas()
        lineas[0].update(
            fecha_de_referencia=date(2026, 3, 10), numero_referencia="FAC-1",
            consecutivo_auxiliar=7, consecutivo_centro_de_costos=3,
            es_asiento_diferencia_cambiaria=True, tasa_de_cambio="36.12345",
        )
        d = self._comprobante(detalles=lineas).detalles.first()
        self.assertEqual(d.fecha_de_referencia, date(2026, 3, 10))
        self.assertEqual((d.numero_referencia, d.consecutivo_auxiliar), ("FAC-1", 7))
        self.assertEqual(d.consecutivo_centro_de_costos, 3)
        self.assertTrue(d.es_asiento_diferencia_cambiaria)
        self.assertEqual(d.tasa_de_cambio, Decimal("36.12345"))

    def test_admite_cinco_decimales_y_rechaza_seis(self):
        c = self._comprobante(detalles=self._lineas("10.12345"))
        self.assertEqual(c.total_debe, Decimal("10.12345"))
        with self.assertRaises(ComprobanteInvalido):
            self._comprobante(detalles=self._lineas("10.123456"))

    def test_consecutivo_correlativo_por_periodo(self):
        c1, c2 = self._comprobante(), self._comprobante()
        abril = self._comprobante(fecha=date(2026, 4, 2))
        self.assertEqual((c1.numero, c2.numero), ("01000001", "01000002"))
        self.assertEqual((abril.consecutivo, abril.numero), (1, "01000001"))

    def test_prefijo_personalizado(self):
        self.assertEqual(self._comprobante(prefijo="05").numero, "05000001")
        for malo in ("5", "123", "ab", ""):
            with self.assertRaises(ComprobanteInvalido):
                self._comprobante(prefijo=malo)

    def test_clave_sqlserver_unica(self):
        c = self._comprobante()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Comprobante.objects.create(
                empresa=c.empresa, periodo=c.periodo, consecutivo=c.consecutivo, numero="01999999"
            )

    def test_restriccion_de_base_un_solo_lado(self):
        c = self._comprobante()
        with self.assertRaises(IntegrityError), transaction.atomic():
            DetalleComprobante.objects.create(
                empresa=c.empresa, periodo=c.periodo, comprobante=c,
                consecutivo_comprobante=c.consecutivo, consecutivo=9, cuenta=self.caja,
                monto_debe=Decimal("1"), monto_haber=Decimal("1"),
            )

    def test_descuadrado_no_se_guarda_nada(self):
        lineas = self._lineas()
        lineas[1]["haber"] = "90.00"
        with self.assertRaises(ComprobanteNoCuadrado):
            self._comprobante(detalles=lineas)
        self.assertFalse(Comprobante.objects.exists())
        self.assertFalse(DetalleComprobante.objects.exists())

    def test_minimo_dos_lineas(self):
        with self.assertRaises(ComprobanteInvalido):
            self._comprobante(detalles=self._lineas()[:1])

    def test_linea_con_debe_y_haber_o_sin_importe(self):
        for debe, haber in (("5", "5"), ("0", "0")):
            lineas = self._lineas()
            lineas[0].update(debe=debe, haber=haber)
            with self.assertRaises(ComprobanteInvalido):
                self._comprobante(detalles=lineas)

    def test_descripcion_obligatoria_y_maximo_160(self):
        for texto in ("", "   ", "x" * 161):
            with self.assertRaises(ComprobanteInvalido):
                self._comprobante(descripcion=texto)
