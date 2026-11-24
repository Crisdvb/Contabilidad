from django.test import TestCase
from django.urls import reverse

from apps.comprobantes.models import Comprobante
from apps.comprobantes.services import contabilizar
from apps.core.tests_base import ComprobanteTestMixin, crear_usuario, empresa_con_plan_minimo
from apps.empresas.models import UsuarioEmpresa


class AccionesTests(ComprobanteTestMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.contador)

    def test_contabilizar_y_anular(self):
        c = self._borrador()
        self.client.post(reverse("comprobantes:contabilizar", args=[c.pk]))
        c.refresh_from_db()
        self.assertEqual((c.estado, c.numero), ("CONTABILIZADO", 1))
        r = self.client.post(reverse("comprobantes:anular", args=[c.pk]), {"motivo": "Duplicado"})
        self.assertRedirects(r, reverse("comprobantes:detalle", args=[c.pk]))
        c.refresh_from_db()
        self.assertEqual(c.estado, "ANULADO")

    def test_contabilizar_descuadrado_muestra_error(self):
        c = self._borrador(detalles=[
            {"cuenta": self.caja, "debe": "100.00", "haber": 0},
            {"cuenta": self.ventas, "debe": 0, "haber": "90.00"},
        ])
        r = self.client.post(reverse("comprobantes:contabilizar", args=[c.pk]), follow=True)
        self.assertContains(r, "no cuadra")
        c.refresh_from_db()
        self.assertEqual(c.estado, "BORRADOR")

    def test_anular_sin_motivo_muestra_error(self):
        c = contabilizar(self._borrador(), self.contador)
        r = self.client.post(reverse("comprobantes:anular", args=[c.pk]), {"motivo": ""})
        self.assertEqual(r.status_code, 200)
        c.refresh_from_db()
        self.assertEqual(c.estado, "CONTABILIZADO")

    def test_eliminar_borrador_pero_no_contabilizado(self):
        borrador = self._borrador()
        self.client.post(reverse("comprobantes:eliminar", args=[borrador.pk]))
        self.assertFalse(Comprobante.objects.filter(pk=borrador.pk).exists())
        c = contabilizar(self._borrador(), self.contador)
        self.client.post(reverse("comprobantes:eliminar", args=[c.pk]))
        self.assertTrue(Comprobante.objects.filter(pk=c.pk).exists())


class SeguridadTests(ComprobanteTestMixin, TestCase):
    def test_comprobante_de_otra_empresa_da_404(self):
        c = self._borrador()
        otra, _, _ = empresa_con_plan_minimo(rif="J-98765432-1")
        self.client.force_login(crear_usuario("intruso", otra))
        for nombre in ("detalle", "editar", "anular", "eliminar"):
            r = self.client.get(reverse(f"comprobantes:{nombre}", args=[c.pk]))
            self.assertEqual(r.status_code, 404, nombre)
        r = self.client.post(reverse("comprobantes:contabilizar", args=[c.pk]))
        self.assertEqual(r.status_code, 404)

    def test_rol_consulta_no_puede_escribir(self):
        c = self._borrador()
        lector = crear_usuario("lector", self.empresa, rol=UsuarioEmpresa.Rol.CONSULTA)
        self.client.force_login(lector)
        self.assertEqual(self.client.get(reverse("comprobantes:lista")).status_code, 200)
        self.assertEqual(self.client.get(reverse("comprobantes:detalle", args=[c.pk])).status_code, 200)
        self.client.post(reverse("comprobantes:contabilizar", args=[c.pk]))
        c.refresh_from_db()
        self.assertEqual(c.estado, "BORRADOR")
        r = self.client.get(reverse("comprobantes:crear"))
        self.assertRedirects(r, reverse("home"), fetch_redirect_response=False)
