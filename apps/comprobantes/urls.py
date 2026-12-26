from django.urls import path

from . import views

app_name = "comprobantes"

urlpatterns = [
    path("", views.ComprobanteListView.as_view(), name="lista"),
    path("nuevo/", views.ComprobanteCreateView.as_view(), name="crear"),
    path("<int:pk>/", views.ComprobanteDetailView.as_view(), name="detalle"),
    path("<int:pk>/anular/", views.ComprobanteAnularView.as_view(), name="anular"),
]
