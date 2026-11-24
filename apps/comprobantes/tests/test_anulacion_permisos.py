from django.test import TestCase

from apps.comprobantes.models import Comprobante
from apps.comprobantes.services import anular, contabilizar, eliminar_borrador
from apps.core.exceptions import ComprobanteInmutable, ComprobanteInvalido, ErrorContable, PermisoDenegado
from apps.core.tests_base import ComprobanteTestMixin, crear_usuario
from apps.empresas.models import UsuarioEmpresa
from apps.empresas.services import cerrar_periodo, obtener_periodo


class AnulacionTests(ComprobanteTestMixin, TestCase):
    def test_anular_exige_motivo_y_conserva_numero(self):
        c = contabilizar(self._borrador(), self.contador)
        with self.assertRaises(ComprobanteInvalido):
            anular(c, self.contador, "  ")
        c = anular(c, self.contador, "Error de digitación")
        self.assertEqual(c.estado, Comprobante.Estado.ANULADO)
        self.assertEqual(c.numero, 1)

    def test_no_se_anula_un_borrador(self):
        with self.assertRaises(ComprobanteInvalido):
            anular(self._borrador(), self.contador, "motivo")

    def test_no_se_cierra_periodo_con_borradores(self):
        self._borrador()
        with self.assertRaises(ErrorContable):
            cerrar_periodo(obtener_periodo(self.empresa, self.fecha), self.contador)

    def test_solo_se_elimina_un_borrador(self):
        borrador = self._borrador()
        eliminar_borrador(borrador, self.contador)
        self.assertFalse(Comprobante.objects.filter(pk=borrador.pk).exists())
        contabilizado = contabilizar(self._borrador(), self.contador)
        with self.assertRaises(ComprobanteInmutable):
            eliminar_borrador(contabilizado, self.contador)


class PermisosTests(ComprobanteTestMixin, TestCase):
    def test_rol_consulta_no_puede_operar(self):
        lector = crear_usuario("lector", self.empresa, rol=UsuarioEmpresa.Rol.CONSULTA)
        with self.assertRaises(PermisoDenegado):
            self._borrador(usuario=lector)

    def test_usuario_sin_membresia_no_puede_operar(self):
        ajeno = crear_usuario("ajeno")
        with self.assertRaises(PermisoDenegado):
            self._borrador(usuario=ajeno)

    def test_superusuario_puede_operar(self):
        root = crear_usuario("root")
        root.is_superuser = True
        root.save()
        self.assertEqual(self._borrador(usuario=root).estado, Comprobante.Estado.BORRADOR)
