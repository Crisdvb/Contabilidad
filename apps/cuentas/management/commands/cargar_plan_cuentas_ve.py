import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.core.exceptions import CuentaInvalida
from apps.cuentas.models import Cuenta
from apps.cuentas.services import NATURALEZA_POR_TIPO
from apps.empresas.models import Empresa

ARCHIVO_POR_DEFECTO = Path(__file__).resolve().parents[2] / "data" / "plan_cuentas_ve.json"


class Command(BaseCommand):
    help = (
        "Carga el plan de cuentas base de Venezuela en una empresa. Es idempotente: "
        "actualiza las cuentas existentes (por código) y crea las que faltan."
    )

    def add_arguments(self, parser):
        parser.add_argument("--rif", required=True, help="RIF de la empresa. Ej: J-12345678-9")
        parser.add_argument(
            "--archivo",
            default=str(ARCHIVO_POR_DEFECTO),
            help="Ruta de un JSON alternativo con el mismo formato.",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Muestra qué se crearía o actualizaría sin escribir en la base de datos.",
        )

    def handle(self, *args, **options):
        try:
            empresa = Empresa.objects.get(rif=options["rif"])
        except Empresa.DoesNotExist:
            raise CommandError(f"No existe una empresa con RIF {options['rif']}.")

        ruta = Path(options["archivo"])
        if not ruta.is_file():
            raise CommandError(f"No se encontró el archivo: {ruta}")
        try:
            datos = json.loads(ruta.read_text(encoding="utf-8"))
            definiciones = datos["cuentas"]
        except (json.JSONDecodeError, KeyError) as exc:
            raise CommandError(f"Archivo de plan de cuentas inválido: {exc}")

        self._validar_definiciones(definiciones)
        # Los padres siempre se procesan antes que sus hijas (menos segmentos primero).
        definiciones = sorted(definiciones, key=lambda d: (d["codigo"].count("."), d["codigo"]))

        try:
            with transaction.atomic():
                creadas, actualizadas = self._cargar(empresa, definiciones)
                if options["dry_run"]:
                    transaction.set_rollback(True)
        except CuentaInvalida as exc:
            raise CommandError(str(exc))

        prefijo = "[dry-run] " if options["dry_run"] else ""
        self.stdout.write(
            self.style.SUCCESS(
                f"{prefijo}{empresa}: {creadas} cuenta(s) creada(s), "
                f"{actualizadas} actualizada(s)."
            )
        )

    def _validar_definiciones(self, definiciones):
        codigos = [d.get("codigo") for d in definiciones]
        if len(codigos) != len(set(codigos)):
            repetidos = sorted({c for c in codigos if codigos.count(c) > 1})
            raise CommandError(f"Códigos duplicados en el archivo: {', '.join(repetidos)}")
        existentes = set(codigos)
        for d in definiciones:
            if not d.get("codigo") or not d.get("nombre"):
                raise CommandError(f"Cuenta sin código o nombre: {d}")
            if "." in d["codigo"]:
                padre = d["codigo"].rsplit(".", 1)[0]
                if padre not in existentes:
                    raise CommandError(
                        f"La cuenta {d['codigo']} referencia un padre inexistente ({padre})."
                    )
            elif d.get("tipo") not in Cuenta.Tipo.values:
                raise CommandError(
                    f"La cuenta raíz {d['codigo']} requiere un 'tipo' válido: {Cuenta.Tipo.values}"
                )

    def _cargar(self, empresa, definiciones):
        creadas = actualizadas = 0
        por_codigo = {c.codigo: c for c in Cuenta.objects.de_empresa(empresa)}

        for d in definiciones:
            codigo = d["codigo"]
            padre = por_codigo.get(codigo.rsplit(".", 1)[0]) if "." in codigo else None
            tipo = padre.tipo if padre else d["tipo"]
            naturaleza = d.get("naturaleza") or NATURALEZA_POR_TIPO[tipo]
            imputable = bool(d.get("imputable", False))

            if padre is not None and padre.acepta_movimientos:
                raise CuentaInvalida(
                    f"La cuenta {codigo} cuelga de {padre.codigo}, que es imputable."
                )

            cuenta, creada = Cuenta.objects.update_or_create(
                empresa=empresa,
                codigo=codigo,
                defaults={
                    "nombre": d["nombre"],
                    "padre": padre,
                    "tipo": tipo,
                    "naturaleza": naturaleza,
                    "nivel": (padre.nivel + 1) if padre else 1,
                    "acepta_movimientos": imputable,
                },
            )
            por_codigo[codigo] = cuenta
            if creada:
                creadas += 1
            else:
                actualizadas += 1
        return creadas, actualizadas
