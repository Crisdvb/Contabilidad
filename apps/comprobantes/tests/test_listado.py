from django.test import TestCase
from django.urls import reverse

from apps.comprobantes.services import anular, crear_comprobante
from apps.core.tests_base import ComprobanteTestMixin, crear_usuario, empresa_con_plan_minimo
from apps.empresas.models import UsuarioEmpresa


class ListadoTests(ComprobanteTestMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.contador)
        sesion = self.client.session
        sesion["periodo_activo"] = "todos"
        sesion.save()

    def test_inicio_redirige_al_listado(self):
        r = self.client.get(reverse("home"))
        self.assertRedirects(r, reverse("comprobantes:lista"), fetch_redirect_response=False)

    def test_lista_muestra_inspector_del_primero_con_totales(self):
        c = self._comprobante()
        r = self.client.get(reverse("comprobantes:lista"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context["comprobante"].pk, c.pk)
        self.assertContains(r, "01 - 000001")
        self.assertContains(r, "Listado de Comprobantes")
        self.assertEqual(r.context["comprobantes"][0].total_debe, 100)

    def test_detalle_selecciona_el_comprobante(self):
        self._comprobante(descripcion="Otro")
        c = self._comprobante(descripcion="Elegido")
        r = self.client.get(reverse("comprobantes:detalle", args=[c.pk]))
        self.assertEqual(r.context["seleccionado_id"], c.pk)
        self.assertContains(r, "Elegido")

    def test_filtro_por_estado_y_texto(self):
        anulado = anular(self._comprobante(descripcion="Alquiler"), self.contador)
        self._comprobante(descripcion="Venta")
        r = self.client.get(reverse("comprobantes:lista"), {"estado": "A"})
        self.assertEqual([c.pk for c in r.context["comprobantes"]], [anulado.pk])
        r = self.client.get(reverse("comprobantes:lista"), {"q": "venta"})
        self.assertEqual([c.descripcion for c in r.context["comprobantes"]], ["Venta"])
        r = self.client.get(reverse("comprobantes:lista"), {"q": "01 - 000002"})
        self.assertEqual([c.descripcion for c in r.context["comprobantes"]], ["Venta"])

    def test_anular_desde_la_interfaz(self):
        c = self._comprobante()
        self.assertContains(self.client.get(reverse("comprobantes:anular", args=[c.pk])), "Anular")
        r = self.client.post(reverse("comprobantes:anular", args=[c.pk]))
        self.assertRedirects(r, reverse("comprobantes:detalle", args=[c.pk]))
        c.refresh_from_db()
        self.assertEqual(c.estado, "A")

    def test_comprobante_de_otra_empresa_da_404(self):
        otra, caja, ventas = empresa_con_plan_minimo(rif="J-98765432-1")
        ajeno = crear_comprobante(
            empresa=otra, usuario=crear_usuario("otro", otra), fecha=self.fecha,
            descripcion="Ajeno",
            detalles=[
                {"cuenta": caja, "debe": "10", "haber": 0},
                {"cuenta": ventas, "debe": 0, "haber": "10"},
            ],
        )
        for nombre in ("detalle", "anular"):
            r = self.client.get(reverse(f"comprobantes:{nombre}", args=[ajeno.pk]))
            self.assertEqual(r.status_code, 404, nombre)
        r = self.client.post(reverse("comprobantes:anular", args=[ajeno.pk]))
        self.assertEqual(r.status_code, 404)

    def test_rol_consulta_lee_pero_no_escribe(self):
        lector = crear_usuario("lector", self.empresa, rol=UsuarioEmpresa.Rol.CONSULTA)
        c = self._comprobante()
        self.client.force_login(lector)
        self.assertEqual(self.client.get(reverse("comprobantes:lista")).status_code, 200)
        self.assertEqual(self.client.get(reverse("comprobantes:detalle", args=[c.pk])).status_code, 200)
        for url in (reverse("comprobantes:crear"), reverse("comprobantes:anular", args=[c.pk])):
            r = self.client.get(url)
            self.assertRedirects(r, reverse("home"), fetch_redirect_response=False)
        self.client.post(reverse("comprobantes:anular", args=[c.pk]))
        c.refresh_from_db()
        self.assertEqual(c.estado, "C")

    def test_anonimo_redirige_a_login(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("comprobantes:lista")).status_code, 302)
