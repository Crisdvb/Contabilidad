from django.contrib import admin

from .models import Comprobante, DetalleComprobante


class DetalleInline(admin.TabularInline):
    model = DetalleComprobante
    extra = 0
    fields = ("consecutivo", "cuenta", "monto_debe", "monto_haber", "descripcion")
    readonly_fields = fields
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Comprobante)
class ComprobanteAdmin(admin.ModelAdmin):
    """Solo lectura: los comprobantes se operan mediante services.py para no saltarse las reglas contables."""

    list_display = ("numero", "empresa", "periodo", "fecha", "estado", "descripcion")
    list_filter = ("empresa", "estado")
    search_fields = ("numero", "descripcion")
    inlines = [DetalleInline]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
