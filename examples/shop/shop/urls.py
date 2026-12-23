from django.urls import path

from . import views

urlpatterns = [
    path("", views.show, name="shop"),
    path("checkout/", views.create, name="checkout"),
    path("checkout/hosted/", views.hosted, name="checkout-hosted"),
    path("orders/<str:reference>/thanks/", views.thanks, name="order-thanks"),
    path("orders/<str:reference>/status/", views.status, name="order-status"),
]
