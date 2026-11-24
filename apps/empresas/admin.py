from django.contrib import admin

from .models import Empresa, Periodo, UsuarioEmpresa


class UsuarioEmpresaInline(admin.TabularInline):
    model = UsuarioEmpresa
    extra = 0


@admin.register(Empresa)
class EmpresaAdmin(admin.ModelAdmin):
    list_display = ("rif", "razon_social", "moneda_funcional", "activa")
    list_filter = ("activa",)
    search_fields = ("rif", "razon_social", "nombre_comercial")
    inlines = [UsuarioEmpresaInline]


@admin.register(Periodo)
class PeriodoAdmin(admin.ModelAdmin):
    list_display = ("empresa", "anio", "mes", "fecha_inicio", "fecha_fin", "estado")
    list_filter = ("empresa", "anio", "estado")
    readonly_fields = ("cerrado_en", "cerrado_por")
