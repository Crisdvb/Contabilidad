from django.contrib import admin

from .models import Comprobante, Correlativo, DetalleComprobante


class DetalleInline(admin.TabularInline):
    model = DetalleComprobante
    extra = 0
    readonly_fields = ("cuenta", "debe", "haber", "glosa")
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Comprobante)
class ComprobanteAdmin(admin.ModelAdmin):
    """Solo lectura: los comprobantes se operan mediante services.py para no saltarse las reglas contables."""

    list_display = ("__str__", "empresa", "fecha", "estado", "glosa")
    list_filter = ("empresa", "tipo", "estado")
    search_fields = ("glosa",)
    inlines = [DetalleInline]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Correlativo)
class CorrelativoAdmin(admin.ModelAdmin):
    list_display = ("empresa", "tipo", "anio", "ultimo_numero")
    list_filter = ("empresa", "tipo", "anio")
