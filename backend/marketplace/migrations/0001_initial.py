import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

import marketplace.models


class Migration(migrations.Migration):
    initial = True

    dependencies = [migrations.swappable_dependency(settings.AUTH_USER_MODEL)]

    operations = [
        migrations.CreateModel(
            name="Session",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=140)),
                ("description", models.TextField(max_length=5000)),
                ("starts_at", models.DateTimeField(db_index=True)),
                ("duration_minutes", models.PositiveIntegerField()),
                ("ends_at", models.DateTimeField(editable=False)),
                ("capacity", models.PositiveIntegerField()),
                ("price", models.DecimalField(decimal_places=2, default=0, max_digits=8)),
                ("location", models.CharField(default="Online", max_length=200)),
                ("join_info", models.CharField(blank=True, max_length=500)),
                ("image", models.ImageField(blank=True, upload_to=marketplace.models.session_image_path)),
                ("is_cancelled", models.BooleanField(default=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("creator", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="sessions", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["starts_at", "id"]},
        ),
        migrations.CreateModel(
            name="Booking",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("status", models.CharField(choices=[("pending", "Awaiting payment"), ("confirmed", "Confirmed"), ("cancelled", "Cancelled")], max_length=10)),
                ("payment_status", models.CharField(choices=[("not_required", "Not required"), ("offline", "Pay the host"), ("pending", "Pending"), ("paid", "Paid"), ("refund_pending", "Refund pending"), ("refunded", "Refunded")], default="not_required", max_length=15)),
                ("amount", models.DecimalField(decimal_places=2, default=0, max_digits=8)),
                ("order_id", models.CharField(blank=True, db_index=True, max_length=64)),
                ("payment_id", models.CharField(blank=True, max_length=64)),
                ("hold_expires_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("session", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="bookings", to="marketplace.session")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="bookings", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-created_at", "-id"]},
        ),
        migrations.AddConstraint(
            model_name="booking",
            constraint=models.UniqueConstraint(
                condition=models.Q(("status__in", ["pending", "confirmed"])),
                fields=("user", "session"),
                name="one_live_booking_per_user_session",
            ),
        ),
    ]
