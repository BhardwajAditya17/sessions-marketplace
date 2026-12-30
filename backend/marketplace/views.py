import json

from django.conf import settings
from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone
from rest_framework import generics
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import SAFE_METHODS, AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from accounts.permissions import IsCreator

from . import razorpay, services
from .models import Booking, Session, holds_seat
from .serializers import BookingSerializer, CreatorBookingSerializer, SessionSerializer


class SessionPermissionsMixin:
    """Anyone may read; only creators may write."""

    def get_permissions(self):
        return [AllowAny()] if self.request.method in SAFE_METHODS else [IsCreator()]


class SessionList(SessionPermissionsMixin, generics.ListCreateAPIView):
    serializer_class = SessionSerializer

    def get_queryset(self):
        sessions = (
            Session.objects.filter(is_cancelled=False, starts_at__gt=timezone.now())
            .select_related("creator").with_seats().order_by("starts_at", "id")
        )
        query = self.request.query_params.get("q", "").replace("\x00", "").strip()[:100]
        if query:
            sessions = sessions.filter(Q(title__icontains=query) | Q(description__icontains=query))
        price = self.request.query_params.get("price")
        if price == "free":
            sessions = sessions.filter(price=0)
        elif price == "paid":
            sessions = sessions.filter(price__gt=0)
        return sessions

    def perform_create(self, serializer):
        serializer.save(creator=self.request.user)


class SessionDetail(SessionPermissionsMixin, generics.RetrieveUpdateDestroyAPIView):
    serializer_class = SessionSerializer
    http_method_names = ["get", "patch", "delete", "options"]

    def get_queryset(self):
        sessions = Session.objects.select_related("creator")
        if self.request.method in SAFE_METHODS:
            return sessions.with_seats()
        # Writes are limited to the owner; others get a 404.
        return sessions.filter(creator=self.request.user)

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        # Hold the row lock so capacity cannot be undercut by a concurrent booking.
        list(Session.objects.select_for_update().filter(pk=kwargs["pk"], creator=request.user))
        return super().update(request, *args, **kwargs)

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        list(Session.objects.select_for_update().filter(pk=kwargs["pk"], creator=request.user))
        session = self.get_object()
        if session.bookings.exists():
            raise services.Conflict("This session has bookings. Cancel it instead of deleting it.")
        session.delete()
        return Response(status=204)


class SessionCancel(APIView):
    permission_classes = [IsCreator]

    def post(self, request, pk):
        session = generics.get_object_or_404(Session, pk=pk, creator=request.user)
        services.cancel_session(session.pk)
        return Response(status=204)


class BookSession(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "booking"

    def post(self, request, pk):
        generics.get_object_or_404(Session, pk=pk)
        booking = services.book(request.user, pk)
        checkout = None
        if booking.status == Booking.Status.PENDING:
            checkout = {
                "key": settings.RAZORPAY_KEY_ID,
                "order_id": booking.order_id,
                "amount": razorpay.to_paise(booking.amount),
                "currency": settings.CURRENCY,
                "name": "Sessions Marketplace",
                "description": booking.session.title,
            }
        return Response({"booking": BookingSerializer(booking).data, "checkout": checkout}, status=201)


class MyBookings(generics.ListAPIView):
    serializer_class = BookingSerializer

    def get_queryset(self):
        bookings = Booking.objects.filter(user=self.request.user).select_related("session")
        active = holds_seat() & Q(session__is_cancelled=False, session__ends_at__gt=timezone.now())
        scope = self.request.query_params.get("scope", "active")
        if scope == "active":
            return bookings.filter(active).order_by("session__starts_at", "id")
        if scope == "past":
            return bookings.exclude(active).order_by("-session__starts_at", "-id")
        raise ValidationError({"scope": "Use 'active' or 'past'."})


class CancelBooking(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "booking"

    def post(self, request, pk):
        generics.get_object_or_404(Booking, pk=pk, user=request.user)
        return Response(BookingSerializer(services.cancel_booking(pk)).data)


class VerifyPayment(APIView):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "booking"

    def post(self, request, pk):
        booking = generics.get_object_or_404(Booking, pk=pk, user=request.user)
        payment_id = str(request.data.get("razorpay_payment_id", ""))
        signature = str(request.data.get("razorpay_signature", ""))
        # The order ID comes from our database, not from the browser.
        if not booking.order_id or not razorpay.valid_checkout_signature(booking.order_id, payment_id, signature):
            raise ValidationError({"detail": "Payment verification failed."})
        try:
            razorpay.capture_if_needed(payment_id, booking.amount)
        except razorpay.PaymentError as exc:
            raise services.PaymentUnavailable(str(exc))
        return Response(BookingSerializer(services.confirm_payment(booking.pk, payment_id)).data)


class RazorpayWebhook(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = []

    def post(self, request):
        body = request.body
        if not razorpay.valid_webhook_signature(body, request.headers.get("X-Razorpay-Signature", "")):
            return Response({"detail": "Invalid signature."}, status=400)
        event = json.loads(body)
        if event.get("event") in {"payment.captured", "order.paid"}:
            payment = event["payload"]["payment"]["entity"]
            order_id = payment.get("order_id")
            booking = Booking.objects.filter(order_id=order_id).first() if order_id else None
            if booking:
                services.confirm_payment(booking.pk, payment["id"])
        return Response({"status": "ok"})


class CreatorSessions(generics.ListAPIView):
    serializer_class = SessionSerializer
    permission_classes = [IsCreator]

    def get_queryset(self):
        return (
            Session.objects.filter(creator=self.request.user)
            .select_related("creator").with_seats().order_by("-starts_at", "-id")
        )


class CreatorBookings(generics.ListAPIView):
    serializer_class = CreatorBookingSerializer
    permission_classes = [IsCreator]

    def get_queryset(self):
        bookings = Booking.objects.filter(session__creator=self.request.user).select_related("session", "user")
        session = self.request.query_params.get("session")
        if session:
            if not (session.isdecimal() and len(session) <= 18):
                raise ValidationError({"session": "Must be a session ID."})
            bookings = bookings.filter(session_id=session)
        return bookings


class CreatorStats(APIView):
    permission_classes = [IsCreator]

    def get(self, request):
        sessions = Session.objects.filter(creator=request.user)
        confirmed = Booking.objects.filter(session__creator=request.user, status=Booking.Status.CONFIRMED)
        revenue = confirmed.filter(payment_status=Booking.Payment.PAID).aggregate(total=Sum("amount"))["total"]
        return Response({
            "sessions": sessions.count(),
            "upcoming": sessions.filter(is_cancelled=False, starts_at__gt=timezone.now()).count(),
            "bookings": confirmed.count(),
            "revenue": f"{revenue or 0:.2f}",
        })
