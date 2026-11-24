from django.db import models


class TimeStampedModel(models.Model):
    """Agrega fechas de creación y última modificación."""

    creado_en = models.DateTimeField("creado en", auto_now_add=True)
    actualizado_en = models.DateTimeField("actualizado en", auto_now=True)

    class Meta:
        abstract = True


class EmpresaQuerySet(models.QuerySet):
    def de_empresa(self, empresa):
        """Restringe la consulta a una empresa (aislamiento multiempresa)."""
        return self.filter(empresa=empresa)


class EmpresaScopedModel(models.Model):
    """Modelo cuyos registros pertenecen a una única empresa.

    Usar siempre ``Modelo.objects.de_empresa(empresa)`` para consultar.
    """

    empresa = models.ForeignKey(
        "empresas.Empresa",
        on_delete=models.PROTECT,
        related_name="%(app_label)s_%(class)s_set",
        verbose_name="empresa",
    )

    objects = EmpresaQuerySet.as_manager()

    class Meta:
        abstract = True
