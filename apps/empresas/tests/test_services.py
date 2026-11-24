from datetime import date

from django.db import IntegrityError, transaction
from django.test import TestCase

from apps.core.exceptions import ErrorContable, PeriodoCerrado, PeriodoInexistente, PermisoDenegado
from apps.core.tests_base import crear_empresa, crear_usuario
from apps.empresas.models import Periodo, UsuarioEmpresa
from apps.empresas.services import (
    cerrar_periodo,
    crear_ejercicio,
    obtener_periodo,
    obtener_periodo_abierto,
    reabrir_periodo,
)


class PeriodoServicesTests(TestCase):
    def setUp(self):
        self.empresa = crear_empresa()
        crear_ejercicio(self.empresa, 2026)
        self.contador = crear_usuario("contador", self.empresa)
        self.admin = crear_usuario("admin", self.empresa, rol=UsuarioEmpresa.Rol.ADMIN)

    def test_crea_doce_periodos_con_fechas_correctas(self):
        self.assertEqual(Periodo.objects.de_empresa(self.empresa).count(), 12)
        feb = Periodo.objects.get(empresa=self.empresa, anio=2026, mes=2)
        self.assertEqual((feb.fecha_inicio, feb.fecha_fin), (date(2026, 2, 1), date(2026, 2, 28)))

    def test_crear_ejercicio_es_idempotente(self):
        self.assertEqual(crear_ejercicio(self.empresa, 2026), [])
        self.assertEqual(Periodo.objects.de_empresa(self.empresa).count(), 12)

    def test_ejercicio_que_no_inicia_en_enero(self):
        otra = crear_empresa(rif="J-22222222-2")
        otra.mes_inicio_ejercicio = 7
        otra.save()
        crear_ejercicio(otra, 2026)
        ultimo = Periodo.objects.de_empresa(otra).order_by("fecha_inicio").last()
        self.assertEqual((ultimo.anio, ultimo.mes), (2027, 6))

    def test_periodos_independientes_por_empresa(self):
        otra = crear_empresa(rif="J-33333333-3")
        crear_ejercicio(otra, 2026)
        self.assertEqual(Periodo.objects.count(), 24)

    def test_bd_rechaza_periodos_solapados(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Periodo.objects.create(
                empresa=self.empresa, anio=2026, mes=3,
                fecha_inicio=date(2026, 3, 10), fecha_fin=date(2026, 3, 20),
            )

    def test_obtener_periodo(self):
        self.assertEqual(obtener_periodo(self.empresa, date(2026, 6, 30)).mes, 6)
        with self.assertRaises(PeriodoInexistente):
            obtener_periodo(self.empresa, date(2027, 1, 1))

    def test_cerrar_y_reabrir(self):
        periodo = obtener_periodo(self.empresa, date(2026, 1, 10))
        cerrar_periodo(periodo, self.contador)
        with self.assertRaises(PeriodoCerrado):
            obtener_periodo_abierto(self.empresa, date(2026, 1, 10))
        with self.assertRaises(ErrorContable):
            cerrar_periodo(periodo, self.contador)  # ya cerrado
        with self.assertRaises(PermisoDenegado):
            reabrir_periodo(periodo, self.contador)  # solo ADMIN
        reabrir_periodo(periodo, self.admin)
        self.assertTrue(obtener_periodo_abierto(self.empresa, date(2026, 1, 10)).esta_abierto)
