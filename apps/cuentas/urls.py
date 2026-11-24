from django.urls import path

from . import views

app_name = "cuentas"

urlpatterns = [
    path("", views.CuentaListView.as_view(), name="lista"),
    path("nueva/", views.CuentaCreateView.as_view(), name="crear"),
    path("<int:pk>/", views.CuentaDetailView.as_view(), name="detalle"),
    path("<int:pk>/editar/", views.CuentaUpdateView.as_view(), name="editar"),
    path("<int:pk>/eliminar/", views.CuentaDeleteView.as_view(), name="eliminar"),
    path("<int:pk>/activar/", views.CuentaToggleActivaView.as_view(), name="alternar_activa"),
]
