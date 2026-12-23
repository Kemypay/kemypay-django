from django.urls import include, path

urlpatterns = [path("kemypay/", include("kemypay_django.urls"))]
