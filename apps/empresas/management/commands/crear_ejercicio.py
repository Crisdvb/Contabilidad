from django.core.management.base import BaseCommand, CommandError

from apps.empresas.models import Empresa
from apps.empresas.services import crear_ejercicio


class Command(BaseCommand):
    help = "Crea los 12 períodos contables de un ejercicio para una empresa (idempotente)."

    def add_arguments(self, parser):
        parser.add_argument("--rif", required=True, help="RIF de la empresa. Ej: J-12345678-9")
        parser.add_argument("--anio", type=int, required=True, help="Año de inicio del ejercicio")

    def handle(self, *args, **options):
        try:
            empresa = Empresa.objects.get(rif=options["rif"])
        except Empresa.DoesNotExist:
            raise CommandError(f"No existe una empresa con RIF {options['rif']}.")
        creados = crear_ejercicio(empresa, options["anio"])
        self.stdout.write(
            self.style.SUCCESS(
                f"{len(creados)} período(s) creado(s) para {empresa} (ejercicio {options['anio']})."
            )
        )
