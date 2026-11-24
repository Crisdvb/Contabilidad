from django.urls import path

from . import views

app_name = "comprobantes"

urlpatterns = [
    path("", views.ComprobanteListView.as_view(), name="lista"),
    path("nuevo/", views.ComprobanteCreateView.as_view(), name="crear"),
    path("<int:pk>/", views.ComprobanteDetailView.as_view(), name="detalle"),
    path("<int:pk>/editar/", views.ComprobanteUpdateView.as_view(), name="editar"),
    path("<int:pk>/contabilizar/", views.ComprobanteContabilizarView.as_view(), name="contabilizar"),
    path("<int:pk>/anular/", views.ComprobanteAnularView.as_view(), name="anular"),
    path("<int:pk>/eliminar/", views.ComprobanteDeleteView.as_view(), name="eliminar"),
]
