from django.urls import path
from . import views

app_name = "posts"

urlpatterns = [
    path("", views.RecordListView.as_view(), name="index"),
    path("signup/", views.SignUpView.as_view(), name="signup"),
    path("create/", views.RecordCreateView.as_view(), name="create"),
    path("<int:pk>/edit/", views.RecordUpdateView.as_view(), name="update"),
    path("<int:pk>/delete/", views.RecordDeleteView.as_view(), name="delete"),
]
