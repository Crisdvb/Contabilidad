from django.contrib import admin

from .models import Cuenta


@admin.register(Cuenta)
class CuentaAdmin(admin.ModelAdmin):
    list_display = ("empresa", "codigo", "nombre", "tipo", "naturaleza", "nivel", "acepta_movimientos", "activa")
    list_filter = ("empresa", "tipo", "naturaleza", "acepta_movimientos", "activa")
    search_fields = ("codigo", "nombre")
    readonly_fields = ("nivel",)
    ordering = ("empresa", "codigo")
