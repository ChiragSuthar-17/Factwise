from django.urls import path

from . import views

urlpatterns = [path("<str:service>/<str:action>/", views.dispatch)]
