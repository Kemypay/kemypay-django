from django.db import models


class Order(models.Model):
    """One order of the shop. The amount is a decimal string set by the server, never by the browser."""

    reference = models.CharField(max_length=64, unique=True)
    product = models.CharField(max_length=120)
    amount = models.CharField(max_length=32)  # "9.00", "5000": amounts stay strings, never floats
    currency = models.CharField(max_length=3)
    status = models.CharField(max_length=16, default="pending")  # pending, paid, expired, cancelled
    payment_session_id = models.CharField(max_length=64, null=True, blank=True)
    payment_method = models.CharField(max_length=16, null=True, blank=True)  # "crypto" or "mobile_money"
    crypto_status = models.CharField(max_length=32, null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return self.reference

    @property
    def is_paid(self) -> bool:
        return self.status == "paid"
