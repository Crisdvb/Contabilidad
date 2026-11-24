from django.test import TestCase
from django.urls import reverse

from apps.comprobantes.models import Comprobante
from apps.comprobantes.services import contabilizar
from apps.core.tests_base import ComprobanteTestMixin


def datos_comprobante(caja, ventas, *, debe="100.00", haber="100.00", extra=None, glosa="Venta"):
    """POST de cabecera + formset (prefijo 'lineas')."""
    datos = {
        "tipo": "DIARIO", "fecha": "2026-03-15", "glosa": glosa,
        "lineas-TOTAL_FORMS": "2", "lineas-INITIAL_FORMS": "0",
        "lineas-MIN_NUM_FORMS": "0", "lineas-MAX_NUM_FORMS": "1000",
        "lineas-0-cuenta": caja.pk, "lineas-0-debe": debe, "lineas-0-haber": "",
        "lineas-1-cuenta": ventas.pk, "lineas-1-debe": "", "lineas-1-haber": haber,
    }
    datos.update(extra or {})
    return datos


class ComprobanteCrudTests(ComprobanteTestMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.contador)

    def test_crear_borrador_desde_formulario(self):
        r = self.client.post(reverse("comprobantes:crear"), datos_comprobante(self.caja, self.ventas))
        c = Comprobante.objects.get(empresa=self.empresa)
        self.assertRedirects(r, reverse("comprobantes:detalle", args=[c.pk]))
        self.assertEqual((c.estado, c.detalles.count()), ("BORRADOR", 2))

    def test_menos_de_dos_lineas_muestra_error(self):
        datos = datos_comprobante(self.caja, self.ventas, extra={"lineas-1-cuenta": "", "lineas-1-haber": ""})
        r = self.client.post(reverse("comprobantes:crear"), datos)
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Comprobante.objects.exists())
        self.assertContains(r, "al menos dos líneas")

    def test_linea_con_debe_y_haber_muestra_error(self):
        datos = datos_comprobante(self.caja, self.ventas, extra={"lineas-0-haber": "5"})
        r = self.client.post(reverse("comprobantes:crear"), datos)
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Comprobante.objects.exists())

    def test_fecha_en_periodo_inexistente_muestra_error_de_servicio(self):
        datos = datos_comprobante(self.caja, self.ventas, extra={"fecha": "2031-01-01"})
        r = self.client.post(reverse("comprobantes:crear"), datos)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "No existe un período contable")

    def test_editar_borrador(self):
        c = self._borrador()
        url = reverse("comprobantes:editar", args=[c.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        datos = datos_comprobante(
            self.caja, self.ventas, debe="250.00", haber="250.00", glosa="Corregida",
            extra={"lineas-INITIAL_FORMS": "2"},
        )
        r = self.client.post(url, datos)
        self.assertRedirects(r, reverse("comprobantes:detalle", args=[c.pk]))
        c.refresh_from_db()
        self.assertEqual(c.glosa, "Corregida")
        self.assertEqual(sum(d.debe for d in c.detalles.all()), 250)

    def test_contabilizado_no_se_edita(self):
        c = contabilizar(self._borrador(), self.contador)
        r = self.client.get(reverse("comprobantes:editar", args=[c.pk]))
        self.assertRedirects(r, reverse("comprobantes:detalle", args=[c.pk]))

    def test_listado_filtra_y_muestra_totales(self):
        self._borrador(glosa="Alquiler marzo")
        contabilizar(self._borrador(glosa="Venta"), self.contador)
        r = self.client.get(reverse("comprobantes:lista"), {"estado": "CONTABILIZADO"})
        self.assertEqual([c.glosa for c in r.context["comprobantes"]], ["Venta"])
        self.assertEqual(r.context["comprobantes"][0].total_debe, 100)
