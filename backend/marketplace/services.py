"""Booking rules. Every change to seat usage locks the session row first."""
import logging
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import APIException

from . import razorpay
from .models import Booking, Session, holds_seat

logger = logging.getLogger(__name__)


class Conflict(APIException):
    status_code = 409
    default_detail = "This action conflicts with the current state."


class PaymentUnavailable(APIException):
    status_code = 502
    default_detail = "The payment provider is unavailable. Please try again."


def lock_session(session_id):
    return Session.objects.select_for_update().get(pk=session_id)


def book(user, session_id):
    """Create a booking, or return the caller's unpaid one so payment can resume."""
    with transaction.atomic():
        session = lock_session(session_id)
        now = timezone.now()
        if session.is_cancelled:
            raise Conflict("This session has been cancelled.")
        if session.starts_at <= now:
            raise Conflict("This session has already started.")
        if session.creator_id == user.id:
            raise Conflict("You cannot book your own session.")

        booking = session.bookings.filter(user=user, status__in=["pending", "confirmed"]).first()
        if booking and booking.status == Booking.Status.CONFIRMED:
            raise Conflict("You have already booked this session.")
        if booking and booking.hold_expires_at <= now:
            booking.status = Booking.Status.CANCELLED
            booking.save(update_fields=["status"])
            booking = None

        if not booking:
            if session.bookings.filter(holds_seat()).count() >= session.capacity:
                raise Conflict("Sorry, this session is fully booked.")
            booking = Booking(user=user, session=session, amount=session.price, status=Booking.Status.CONFIRMED)
            if session.price > 0:
                if razorpay.enabled():
                    booking.status = Booking.Status.PENDING
                    booking.payment_status = Booking.Payment.PENDING
                    booking.hold_expires_at = now + timedelta(minutes=settings.BOOKING_HOLD_MINUTES)
                else:
                    booking.payment_status = Booking.Payment.OFFLINE
            booking.save()

    # The provider is called after the lock is released.
    if booking.status == Booking.Status.PENDING and not booking.order_id:
        try:
            order_id = razorpay.create_order(booking)
        except razorpay.PaymentError as exc:
            booking.status = Booking.Status.CANCELLED
            booking.save(update_fields=["status"])
            raise PaymentUnavailable(str(exc))
        # A concurrent request may have stored an order first; keep that one.
        Booking.objects.filter(pk=booking.pk, order_id="").update(order_id=order_id)
        booking.refresh_from_db()
    return booking


def confirm_payment(booking_id, payment_id):
    """Apply a verified payment. Idempotent: the browser and the webhook may both call it."""
    session_id = Booking.objects.values_list("session_id", flat=True).get(pk=booking_id)
    extra_payment = None
    with transaction.atomic():
        session = lock_session(session_id)
        booking = Booking.objects.select_for_update().get(pk=booking_id)
        if booking.payment_id:
            if booking.payment_id != payment_id:
                extra_payment = payment_id  # paid twice for one order
        else:
            booking.payment_id = payment_id
            now = timezone.now()
            usable = (
                booking.status == Booking.Status.PENDING
                and not session.is_cancelled
                and session.starts_at > now
            )
            if usable and booking.hold_expires_at <= now:
                usable = session.bookings.filter(holds_seat()).count() < session.capacity
            if usable:
                booking.status = Booking.Status.CONFIRMED
                booking.payment_status = Booking.Payment.PAID
            else:
                booking.status = Booking.Status.CANCELLED
                booking.payment_status = Booking.Payment.REFUND_PENDING
            booking.save()

    if extra_payment:
        try:
            razorpay.refund(extra_payment)
        except razorpay.PaymentError as exc:
            # An error response makes Razorpay redeliver the webhook, which retries this.
            logger.error("Refund needed for duplicate payment %s", extra_payment)
            raise PaymentUnavailable(str(exc))
    process_refund(booking.pk)
    booking.refresh_from_db()
    return booking


def _cancel(booking):
    booking.status = Booking.Status.CANCELLED
    if booking.payment_status == Booking.Payment.PAID:
        booking.payment_status = Booking.Payment.REFUND_PENDING
    booking.save(update_fields=["status", "payment_status"])


def process_refund(booking_id):
    """Send a pending refund. A failure leaves it pending for `manage.py retry_refunds`."""
    with transaction.atomic():
        booking = Booking.objects.select_for_update().get(pk=booking_id)
        if booking.payment_status != Booking.Payment.REFUND_PENDING:
            return
        try:
            razorpay.refund(booking.payment_id)
        except razorpay.PaymentError:
            logger.error("Refund failed for booking %s", booking.pk)
            return
        booking.payment_status = Booking.Payment.REFUNDED
        booking.save(update_fields=["payment_status"])


def cancel_booking(booking_id):
    session_id = Booking.objects.values_list("session_id", flat=True).get(pk=booking_id)
    with transaction.atomic():
        session = lock_session(session_id)
        booking = Booking.objects.select_for_update().get(pk=booking_id)
        if booking.status == Booking.Status.CANCELLED:
            raise Conflict("This booking is already cancelled.")
        if session.starts_at <= timezone.now():
            raise Conflict("A session that has started cannot be cancelled.")
        _cancel(booking)
    process_refund(booking.pk)
    booking.refresh_from_db()
    return booking


def cancel_session(session_id):
    with transaction.atomic():
        session = lock_session(session_id)
        if session.is_cancelled:
            raise Conflict("This session is already cancelled.")
        if session.starts_at <= timezone.now():
            raise Conflict("A session that has started cannot be cancelled.")
        session.is_cancelled = True
        session.save(update_fields=["is_cancelled"])
        live = list(session.bookings.select_for_update().filter(status__in=["pending", "confirmed"]))
        for booking in live:
            _cancel(booking)
    for booking in live:
        process_refund(booking.pk)
