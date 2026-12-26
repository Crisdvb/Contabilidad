from django.test import TestCase
from django.urls import reverse

from apps.core.tests_base import ComprobanteTestMixin, crear_empresa, empresa_con_plan_minimo
from apps.empresas.models import Periodo
from apps.empresas.services import crear_ejercicio


class PeriodoActivoTests(ComprobanteTestMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.contador)

    def test_selector_filtra_la_lista(self):
        marzo = Periodo.objects.get(empresa=self.empresa, anio=2026, mes=3)
        abril = Periodo.objects.get(empresa=self.empresa, anio=2026, mes=4)
        self._comprobante(descripcion="De marzo")
        self._comprobante(descripcion="De abril", fecha=abril.fecha_inicio)
        self.client.post(reverse("empresas:activar_periodo"), {"periodo": marzo.pk})
        r = self.client.get(reverse("comprobantes:lista"))
        self.assertEqual([c.descripcion for c in r.context["comprobantes"]], ["De marzo"])
        self.client.post(reverse("empresas:activar_periodo"), {"periodo": "todos"})
        r = self.client.get(reverse("comprobantes:lista"))
        self.assertEqual(len(r.context["comprobantes"]), 2)

    def test_periodo_de_otra_empresa_se_rechaza(self):
        otra = crear_empresa(rif="J-98765432-1")
        crear_ejercicio(otra, 2026)
        ajeno = Periodo.objects.filter(empresa=otra).first()
        self.client.post(reverse("empresas:activar_periodo"), {"periodo": ajeno.pk})
        self.assertNotEqual(self.client.session.get("periodo_activo"), ajeno.pk)

    def test_redireccion_externa_se_ignora(self):
        r = self.client.post(
            reverse("empresas:activar_periodo"),
            {"periodo": "todos", "next": "https://malo.example/"},
        )
        self.assertRedirects(r, reverse("comprobantes:lista"), fetch_redirect_response=False)

    def test_requiere_post(self):
        self.assertEqual(self.client.get(reverse("empresas:activar_periodo")).status_code, 405)


class BusquedaRapidaTests(ComprobanteTestMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.contador)

    def test_busca_comprobantes_y_cuentas_de_la_empresa(self):
        self._comprobante(descripcion="Pago de alquiler")
        r = self.client.get(reverse("buscar"), {"q": "alquiler"})
        self.assertEqual([c["detalle"] for c in r.json()["comprobantes"]], ["Pago de alquiler"])
        r = self.client.get(reverse("buscar"), {"q": "caja"})
        self.assertEqual([c["titulo"] for c in r.json()["cuentas"]], ["1.01"])

    def test_no_devuelve_datos_de_otra_empresa(self):
        otra, caja, ventas = empresa_con_plan_minimo(rif="J-98765432-1")
        r = self.client.get(reverse("buscar"), {"q": "Caja"})
        urls = [c["url"] for c in r.json()["cuentas"]]
        self.assertNotIn(reverse("cuentas:detalle", args=[caja.pk]), urls)

    def test_requiere_login(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("buscar")).status_code, 302)
