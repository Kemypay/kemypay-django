from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Order",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("reference", models.CharField(max_length=64, unique=True)),
                ("product", models.CharField(max_length=120)),
                ("amount", models.CharField(max_length=32)),
                ("currency", models.CharField(max_length=3)),
                ("status", models.CharField(default="pending", max_length=16)),
                ("payment_session_id", models.CharField(blank=True, max_length=64, null=True)),
                ("payment_method", models.CharField(blank=True, max_length=16, null=True)),
                ("crypto_status", models.CharField(blank=True, max_length=32, null=True)),
                ("paid_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
            ],
        ),
    ]
