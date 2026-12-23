from django.urls import include, path

urlpatterns = [
    path("", include("shop.urls")),
    path("kemypay/", include("kemypay_django.urls")),  # POST /kemypay/webhook/: verified, then Django signals
]
