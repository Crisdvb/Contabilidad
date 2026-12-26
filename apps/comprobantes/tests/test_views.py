from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from apps.comprobantes.models import Comprobante
from apps.core.templatetags.ui import ves
from apps.core.tests_base import (
    ComprobanteTestMixin,
    crear_usuario,
    empresa_con_plan_minimo,
)
from apps.empresas.models import UsuarioEmpresa


def datos_comprobante(caja, ventas, *, debe="100.00", haber="100.00", extra=None, descripcion="Venta"):
    """POST de cabecera + formset (prefijo 'lineas')."""
    datos = {
        "fecha": "2026-03-15", "prefijo": "01", "descripcion": descripcion,
        "lineas-TOTAL_FORMS": "2", "lineas-INITIAL_FORMS": "0",
        "lineas-MIN_NUM_FORMS": "0", "lineas-MAX_NUM_FORMS": "1000",
        "lineas-0-cuenta": caja.pk, "lineas-0-debe": debe, "lineas-0-haber": "",
        "lineas-0-descripcion": "Cobro", "lineas-0-numero_referencia": "FAC-9",
        "lineas-0-consecutivo_auxiliar": "4", "lineas-0-tasa_de_cambio": "1",
        "lineas-1-cuenta": ventas.pk, "lineas-1-debe": "", "lineas-1-haber": haber,
    }
    datos.update(extra or {})
    return datos


class FormatoMontosTests(SimpleTestCase):
    def test_formato_venezolano(self):
        self.assertEqual(ves(24360), "24.360,00")
        self.assertEqual(ves("4850.75"), "4.850,75")
        self.assertEqual(ves(1234567.5), "1.234.567,50")
        self.assertEqual(ves(None), "0,00")
        self.assertEqual(ves(-1500.5), "-1.500,50")


class InsertarDesdeVentanaTests(ComprobanteTestMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.contador)
        sesion = self.client.session
        sesion["periodo_activo"] = "todos"
        sesion.save()

    def test_ventana_muestra_etiquetas_originales(self):
        r = self.client.get(reverse("comprobantes:crear"))
        self.assertEqual(r.status_code, 200)
        for etiqueta in ("Fecha", "Número", "Descripción", "Asientos", "Fecha Ref.", "Referencia",
                         "Auxiliar", "CC", "Debe", "Haber", "Dif.Camb.", "Tasa", "Sub Totales",
                         "Diferencia", "Insertar", "Cancelar", "CC: Centro de Costos"):
            self.assertContains(r, etiqueta)
        self.assertNotContains(r, "Guardar Borrador")
        self.assertNotContains(r, "Bolívar")

    def test_insertar_guarda_en_la_nueva_estructura(self):
        r = self.client.post(reverse("comprobantes:crear"), datos_comprobante(self.caja, self.ventas))
        c = Comprobante.objects.get(empresa=self.empresa)
        self.assertRedirects(r, reverse("comprobantes:detalle", args=[c.pk]))
        self.assertEqual((c.estado, c.numero, c.detalles.count()), ("C", "01000001", 2))
        primera = c.detalles.first()
        self.assertEqual((primera.numero_referencia, primera.consecutivo_auxiliar), ("FAC-9", 4))

    def test_descuadrado_muestra_error_y_no_guarda(self):
        datos = datos_comprobante(self.caja, self.ventas, haber="90.00")
        r = self.client.post(reverse("comprobantes:crear"), datos)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "no cuadra")
        self.assertFalse(Comprobante.objects.exists())

    def test_menos_de_dos_lineas(self):
        datos = datos_comprobante(self.caja, self.ventas, extra={"lineas-1-cuenta": "", "lineas-1-haber": ""})
        r = self.client.post(reverse("comprobantes:crear"), datos)
        self.assertContains(r, "al menos dos líneas")
        self.assertFalse(Comprobante.objects.exists())

    def test_periodo_inexistente_muestra_error_de_servicio(self):
        datos = datos_comprobante(self.caja, self.ventas, extra={"fecha": "2031-01-01"})
        r = self.client.post(reverse("comprobantes:crear"), datos)
        self.assertContains(r, "No existe un período contable")

    def test_prefijo_invalido(self):
        datos = datos_comprobante(self.caja, self.ventas, extra={"prefijo": "ab"})
        r = self.client.post(reverse("comprobantes:crear"), datos)
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Comprobante.objects.exists())

    def test_ya_no_existen_rutas_de_borrador(self):
        c = self._comprobante()
        for nombre in ("editar", "contabilizar", "eliminar"):
            with self.assertRaises(Exception):
                reverse(f"comprobantes:{nombre}", args=[c.pk])

    def test_un_error_en_linea_se_muestra_localizado_sin_subfila(self):
        datos = datos_comprobante(
            self.caja,
            self.ventas,
            extra={"lineas-0-debe": "100.00", "lineas-0-haber": "50.00"},
        )
        r = self.client.post(reverse("comprobantes:crear"), datos)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Indique el importe en el debe o en el haber, no en ambos.")
        self.assertNotContains(r, "linea-errores")

    def test_multiples_errores_en_linea_se_agrupan_en_subfila(self):
        datos = datos_comprobante(
            self.caja,
            self.ventas,
            extra={
                "lineas-0-cuenta": "",
                "lineas-0-debe": "100.00",
                "lineas-0-haber": "50.00",
            },
        )
        r = self.client.post(reverse("comprobantes:crear"), datos)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "linea-errores")
        self.assertContains(r, "2 validaciones pendientes en esta línea")
        self.assertContains(r, "Cuenta:")
        self.assertContains(r, "Importes:")
        self.assertContains(r, "Indique el importe en el debe o en el haber, no en ambos.")
        self.assertNotContains(r, '<p class="mt-1 text-[11px] text-rose-600 dark:text-rose-400">')
