from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.empresas.models import Empresa, Periodo, UsuarioEmpresa
from apps.empresas.services import crear_ejercicio

RIF_DEMO = "J-00000000-0"


class Command(BaseCommand):
    help = (
        "Crea datos de demostración para desarrollo y depuración: un usuario, una "
        "empresa con su membresía, el ejercicio contable y el plan de cuentas de "
        "Venezuela. Es idempotente y solo se ejecuta con DEBUG=True."
    )

    def add_arguments(self, parser):
        parser.add_argument("--usuario", default="demo", help="Nombre de usuario (por defecto: demo)")
        parser.add_argument("--password", default="demo1234", help="Contraseña si el usuario se crea")
        parser.add_argument(
            "--rol",
            default=UsuarioEmpresa.Rol.CONTADOR,
            choices=UsuarioEmpresa.Rol.values,
            help="Rol del usuario en la empresa (por defecto: CONTADOR)",
        )
        parser.add_argument(
            "--superusuario",
            action="store_true",
            help="Crear el usuario como superusuario (ve todas las empresas y accede a /admin/).",
        )
        parser.add_argument("--rif", default=RIF_DEMO, help=f"RIF de la empresa (por defecto: {RIF_DEMO})")
        parser.add_argument(
            "--razon-social", default="Empresa Demo C.A.", help="Razón social si la empresa se crea"
        )
        parser.add_argument(
            "--anio", type=int, default=None, help="Año del ejercicio (por defecto: el año actual)"
        )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "crear_datos_demo solo puede ejecutarse con DEBUG=True (contiene credenciales de ejemplo)."
            )

        anio = options["anio"] or timezone.localdate().year
        User = get_user_model()

        with transaction.atomic():
            usuario, usuario_creado = User.objects.get_or_create(
                username=options["usuario"],
                defaults={
                    "is_staff": options["superusuario"],
                    "is_superuser": options["superusuario"],
                },
            )
            if usuario_creado:
                usuario.set_password(options["password"])
                usuario.save(update_fields=["password"])

            empresa, empresa_creada = Empresa.objects.get_or_create(
                rif=options["rif"],
                defaults={"razon_social": options["razon_social"]},
            )

            membresia, _ = UsuarioEmpresa.objects.update_or_create(
                usuario=usuario, empresa=empresa, defaults={"rol": options["rol"]}
            )

            periodos_nuevos = crear_ejercicio(empresa, anio)

        # Fuera de la transacción: el comando de carga abre la suya y es idempotente.
        call_command("cargar_plan_cuentas_ve", rif=empresa.rif, stdout=self.stdout)

        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS("Datos de demostración listos:"))
        self.stdout.write(f"  Empresa : {empresa} ({'creada' if empresa_creada else 'ya existía'})")
        self.stdout.write(
            f"  Ejercicio {anio}: {len(periodos_nuevos)} período(s) nuevo(s), "
            f"{Periodo.objects.de_empresa(empresa).count()} en total"
        )
        if usuario_creado:
            self.stdout.write(f"  Usuario : {usuario.username} / {options['password']} (creado)")
        else:
            self.stdout.write(
                self.style.WARNING(
                    f"  Usuario : {usuario.username} ya existía; su contraseña no se modificó."
                )
            )
        self.stdout.write(f"  Rol     : {membresia.get_rol_display()}")
        self.stdout.write("")
        self.stdout.write("Inicie sesión en http://localhost:8000/login/ (python manage.py runserver).")
