import uuid
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.db import models
from django.db.models import Count, Q
from django.utils import timezone


def session_image_path(instance, filename):
    return f"sessions/{uuid.uuid4().hex}{Path(filename).suffix.lower()}"


def holds_seat(prefix=""):
    """Bookings that occupy a seat: confirmed, or awaiting payment and not yet expired."""
    return Q(**{f"{prefix}status": "confirmed"}) | Q(
        **{f"{prefix}status": "pending", f"{prefix}hold_expires_at__gt": timezone.now()}
    )


class SessionQuerySet(models.QuerySet):
    def with_seats(self):
        return self.annotate(seats_taken=Count("bookings", filter=holds_seat("bookings__")))


class Session(models.Model):
    creator = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sessions")
    title = models.CharField(max_length=140)
    description = models.TextField(max_length=5000)
    starts_at = models.DateTimeField(db_index=True)
    duration_minutes = models.PositiveIntegerField()
    # Derived from the two fields above so it can be filtered in queries.
    ends_at = models.DateTimeField(editable=False)
    capacity = models.PositiveIntegerField()
    price = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    location = models.CharField(max_length=200, default="Online")
    # Private: shown only to the creator and confirmed attendees.
    join_info = models.CharField(max_length=500, blank=True)
    image = models.ImageField(upload_to=session_image_path, blank=True)
    is_cancelled = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = SessionQuerySet.as_manager()

    class Meta:
        ordering = ["starts_at", "id"]

    def save(self, *args, **kwargs):
        self.ends_at = self.starts_at + timedelta(minutes=self.duration_minutes)
        super().save(*args, **kwargs)


class Booking(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Awaiting payment"
        CONFIRMED = "confirmed", "Confirmed"
        CANCELLED = "cancelled", "Cancelled"

    class Payment(models.TextChoices):
        NOT_REQUIRED = "not_required", "Not required"
        OFFLINE = "offline", "Pay the host"
        PENDING = "pending", "Pending"
        PAID = "paid", "Paid"
        REFUND_PENDING = "refund_pending", "Refund pending"
        REFUNDED = "refunded", "Refunded"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="bookings")
    session = models.ForeignKey(Session, on_delete=models.PROTECT, related_name="bookings")
    status = models.CharField(max_length=10, choices=Status.choices)
    payment_status = models.CharField(max_length=15, choices=Payment.choices, default=Payment.NOT_REQUIRED)
    amount = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    order_id = models.CharField(max_length=64, blank=True, db_index=True)
    payment_id = models.CharField(max_length=64, blank=True)
    hold_expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "session"],
                condition=Q(status__in=["pending", "confirmed"]),
                name="one_live_booking_per_user_session",
            )
        ]
