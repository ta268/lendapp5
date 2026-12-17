from django.urls import include, path

from . import views
from .api import router

app_name = "equipment"

urlpatterns = [
    path("", views.equipment_list, name="list"),
    path("new/", views.equipment_create, name="create"),
    path("<int:pk>/edit/", views.equipment_update, name="update"),
    path("<int:pk>/delete/", views.equipment_delete, name="delete"),
    path("<int:pk>/lend/", views.equipment_lend, name="lend"),
    path("<int:pk>/return/", views.equipment_return, name="return"),
    path("my/", views.my_loans, name="my_loans"),
    path("api/", include(router.urls)),  # DRF の API
]