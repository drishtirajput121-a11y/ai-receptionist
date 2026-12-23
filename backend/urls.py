from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView
from hotel import views
urlpatterns = [
    path("api/register", views.register),
    path("api/login", TokenObtainPairView.as_view()),
    path("api/me", views.me),
    path("api/rooms", views.rooms),
    path("api/web-call", views.web_call),
    path("api/my-reservations", views.mine),
    path("api/admin/reservations", views.reservations),
    path("api/admin/reservations/<int:pk>/<str:action>", views.decide),
]
