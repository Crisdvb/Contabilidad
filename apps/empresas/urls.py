from django.urls import path

from . import views

app_name = "empresas"

urlpatterns = [
    path("seleccionar/", views.seleccionar_empresa, name="seleccionar"),
    path("activar/<int:pk>/", views.activar_empresa, name="activar"),
    path("periodos/", views.lista_periodos, name="periodos"),
    path("periodo-activo/", views.activar_periodo, name="activar_periodo"),
]
