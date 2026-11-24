from django.conf import settings
from django.test import TestCase
from django.urls import reverse

from apps.core.tests_base import crear_empresa, crear_usuario, empresa_con_plan_minimo
from apps.cuentas.models import Cuenta
from apps.cuentas.services import crear_cuenta
from apps.empresas.models import UsuarioEmpresa


class CuentaViewsBase(TestCase):
    def setUp(self):
        self.empresa, self.caja, self.ventas = empresa_con_plan_minimo()
        self.activo = self.caja.padre
        self.usuario = crear_usuario("contador", self.empresa)
        self.client.force_login(self.usuario)

    def post_cuenta(self, url, **extra):
        datos = {"codigo": "1.02", "nombre": "Banco", "padre": self.activo.pk,
                 "acepta_movimientos": "on", "activa": "on"}
        datos.update(extra)
        return self.client.post(url, datos)


class CuentaCrudTests(CuentaViewsBase):
    def test_listado_y_filtros(self):
        r = self.client.get(reverse("cuentas:lista"), {"tipo": "INGRESO"})
        self.assertEqual(r.status_code, 200)
        codigos = {c.codigo for c in r.context["cuentas"]}
        self.assertEqual(codigos, {"4", "4.01"})
        r = self.client.get(reverse("cuentas:lista"), {"q": "caja"})
        self.assertEqual([c.codigo for c in r.context["cuentas"]], ["1.01"])

    def test_crear_cuenta(self):
        r = self.post_cuenta(reverse("cuentas:crear"))
        nueva = Cuenta.objects.get(empresa=self.empresa, codigo="1.02")
        self.assertRedirects(r, reverse("cuentas:detalle", args=[nueva.pk]))
        self.assertEqual((nueva.tipo, nueva.nivel), ("ACTIVO", 2))

    def test_crear_codigo_duplicado_muestra_error(self):
        r = self.post_cuenta(reverse("cuentas:crear"), codigo="1.01")
        self.assertEqual(r.status_code, 200)
        self.assertIn("codigo", r.context["form"].errors)

    def test_raiz_sin_tipo_muestra_error(self):
        r = self.post_cuenta(reverse("cuentas:crear"), codigo="9", padre="")
        self.assertIn("tipo", r.context["form"].errors)

    def test_padre_imputable_no_es_opcion(self):
        r = self.client.get(reverse("cuentas:crear"))
        padres = r.context["form"].fields["padre"].queryset
        self.assertNotIn(self.caja, padres)
        self.assertIn(self.activo, padres)

    def test_editar_cuenta(self):
        r = self.post_cuenta(reverse("cuentas:editar", args=[self.caja.pk]), nombre="Caja principal")
        self.assertRedirects(r, reverse("cuentas:detalle", args=[self.caja.pk]))
        self.caja.refresh_from_db()
        self.assertEqual(self.caja.nombre, "Caja principal")

    def test_eliminar_cuenta_sin_movimientos(self):
        r = self.client.post(reverse("cuentas:eliminar", args=[self.caja.pk]))
        self.assertRedirects(r, reverse("cuentas:lista"))
        self.assertFalse(Cuenta.objects.filter(pk=self.caja.pk).exists())

    def test_no_elimina_cuenta_con_hijas(self):
        r = self.client.post(reverse("cuentas:eliminar", args=[self.activo.pk]), follow=True)
        self.assertTrue(Cuenta.objects.filter(pk=self.activo.pk).exists())
        self.assertContains(r, "subcuentas")

    def test_alternar_activa(self):
        self.client.post(reverse("cuentas:alternar_activa", args=[self.caja.pk]))
        self.caja.refresh_from_db()
        self.assertFalse(self.caja.activa)
        self.client.post(reverse("cuentas:alternar_activa", args=[self.caja.pk]))
        self.caja.refresh_from_db()
        self.assertTrue(self.caja.activa)


class CuentaSeguridadTests(CuentaViewsBase):
    def test_anonimo_redirige_a_login(self):
        self.client.logout()
        r = self.client.get(reverse("cuentas:lista"))
        self.assertEqual(r.status_code, 302)
        self.assertIn(settings.LOGIN_URL, r.url)

    def test_cuenta_de_otra_empresa_da_404(self):
        otra = crear_empresa(rif="J-98765432-1")
        ajena = crear_cuenta(empresa=otra, codigo="1", nombre="AJENA", tipo="ACTIVO")
        for nombre in ("detalle", "editar", "eliminar"):
            r = self.client.get(reverse(f"cuentas:{nombre}", args=[ajena.pk]))
            self.assertEqual(r.status_code, 404, nombre)
        r = self.client.post(reverse("cuentas:alternar_activa", args=[ajena.pk]))
        self.assertEqual(r.status_code, 404)

    def test_listado_no_muestra_cuentas_de_otra_empresa(self):
        otra = crear_empresa(rif="J-98765432-1")
        crear_cuenta(empresa=otra, codigo="7", nombre="AJENA", tipo="ACTIVO")
        r = self.client.get(reverse("cuentas:lista"))
        self.assertNotIn("7", {c.codigo for c in r.context["cuentas"]})

    def test_rol_consulta_lee_pero_no_escribe(self):
        lector = crear_usuario("lector", self.empresa, rol=UsuarioEmpresa.Rol.CONSULTA)
        self.client.force_login(lector)
        self.assertEqual(self.client.get(reverse("cuentas:lista")).status_code, 200)
        self.assertEqual(self.client.get(reverse("cuentas:detalle", args=[self.caja.pk])).status_code, 200)
        for url in (reverse("cuentas:crear"), reverse("cuentas:editar", args=[self.caja.pk])):
            self.assertRedirects(self.client.get(url), reverse("home"), fetch_redirect_response=False)
        self.client.post(reverse("cuentas:eliminar", args=[self.caja.pk]))
        self.assertTrue(Cuenta.objects.filter(pk=self.caja.pk).exists())

    def test_toggle_exige_post(self):
        r = self.client.get(reverse("cuentas:alternar_activa", args=[self.caja.pk]))
        self.assertEqual(r.status_code, 405)
