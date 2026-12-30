import hashlib
import hmac
import json
from datetime import timedelta
from unittest.mock import patch

from django.core.cache import cache
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from accounts.models import User

from .models import Booking, Session

PAYMENTS = dict(RAZORPAY_KEY_ID="key", RAZORPAY_KEY_SECRET="secret", RAZORPAY_WEBHOOK_SECRET="hook")
NO_PAYMENTS = dict(RAZORPAY_KEY_ID="", RAZORPAY_KEY_SECRET="")


def sign(secret, message):
    return hmac.new(secret.encode(), message.encode(), hashlib.sha256).hexdigest()


@override_settings(**NO_PAYMENTS)
class MarketplaceTests(APITestCase):
    def setUp(self):
        cache.clear()  # reset rate limits between tests
        self.creator = User.objects.create(username="creator", role="creator")
        self.user = User.objects.create(username="user")
        self.other = User.objects.create(username="other")
        self.session = self.make_session()

    def make_session(self, **extra):
        values = dict(
            creator=self.creator, title="Yoga", description="Stretch",
            starts_at=timezone.now() + timedelta(days=1), duration_minutes=60,
            capacity=1, join_info="secret link",
        )
        values.update(extra)
        return Session.objects.create(**values)

    def login(self, user):
        self.client.force_authenticate(user)

    def book(self, session=None):
        return self.client.post(f"/api/sessions/{(session or self.session).pk}/book/")

    def payload(self):
        return {
            "title": "New", "description": "Text", "duration_minutes": 30, "capacity": 5,
            "starts_at": (timezone.now() + timedelta(days=2)).isoformat(),
        }

    def test_catalog_is_public_and_hides_join_info(self):
        response = self.client.get("/api/sessions/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["results"][0]["join_info"], "")

    def test_only_creators_can_create(self):
        self.assertEqual(self.client.post("/api/sessions/", self.payload()).status_code, 401)
        self.login(self.user)
        self.assertEqual(self.client.post("/api/sessions/", self.payload()).status_code, 403)
        self.login(self.creator)
        self.assertEqual(self.client.post("/api/sessions/", self.payload()).status_code, 201)

    def test_creator_cannot_change_another_creators_session(self):
        self.login(User.objects.create(username="rival", role="creator"))
        url = f"/api/sessions/{self.session.pk}/"
        self.assertEqual(self.client.patch(url, {"title": "Mine"}).status_code, 404)
        self.assertEqual(self.client.delete(url).status_code, 404)

    def test_role_cannot_be_set_through_profile(self):
        self.login(self.user)
        self.client.patch("/api/me/", {"role": "creator"})
        self.user.refresh_from_db()
        self.assertEqual(self.user.role, "user")

    def test_booking_capacity_and_duplicates(self):
        self.login(self.user)
        self.assertEqual(self.book().status_code, 201)
        self.assertEqual(self.book().status_code, 409)
        self.login(self.other)
        self.assertEqual(self.book().status_code, 409)

    def test_cannot_book_own_or_started_session(self):
        self.login(self.creator)
        self.assertEqual(self.book().status_code, 409)
        self.login(self.user)
        old = self.make_session(starts_at=timezone.now() - timedelta(minutes=5))
        self.assertEqual(self.book(old).status_code, 409)

    def test_cancel_frees_the_seat_and_moves_to_past(self):
        self.login(self.user)
        booking_id = self.book().data["booking"]["id"]
        self.assertEqual(self.client.get("/api/bookings/?scope=active").data["count"], 1)
        self.assertEqual(self.client.post(f"/api/bookings/{booking_id}/cancel/").status_code, 200)
        self.assertEqual(self.client.get("/api/bookings/?scope=past").data["count"], 1)
        self.login(self.other)
        self.assertEqual(self.book().status_code, 201)

    def test_session_with_bookings_is_cancelled_not_deleted(self):
        self.login(self.user)
        self.book()
        self.login(self.creator)
        url = f"/api/sessions/{self.session.pk}/"
        self.assertEqual(self.client.delete(url).status_code, 409)
        self.assertEqual(self.client.post(f"{url}cancel/").status_code, 204)
        self.assertEqual(Booking.objects.get().status, "cancelled")

    @override_settings(**PAYMENTS)
    @patch("marketplace.razorpay.capture_if_needed")
    @patch("marketplace.razorpay.create_order", return_value="order_1")
    def test_paid_booking_needs_a_valid_signature(self, create_order, capture):
        paid = self.make_session(price=100)
        self.login(self.user)
        response = self.book(paid)
        self.assertEqual(response.data["booking"]["status"], "pending")
        url = f"/api/bookings/{response.data['booking']['id']}/verify/"
        bad = {"razorpay_payment_id": "pay_1", "razorpay_signature": "nope"}
        self.assertEqual(self.client.post(url, bad).status_code, 400)
        good = {"razorpay_payment_id": "pay_1", "razorpay_signature": sign("secret", "order_1|pay_1")}
        self.assertEqual(self.client.post(url, good).data["status"], "confirmed")

    @override_settings(**PAYMENTS)
    @patch("marketplace.razorpay.refund")
    @patch("marketplace.razorpay.create_order", return_value="order_2")
    def test_late_payment_for_cancelled_booking_is_refunded(self, create_order, refund):
        paid = self.make_session(price=100)
        self.login(self.user)
        booking_id = self.book(paid).data["booking"]["id"]
        self.client.post(f"/api/bookings/{booking_id}/cancel/")
        body = json.dumps({
            "event": "payment.captured",
            "payload": {"payment": {"entity": {"id": "pay_2", "order_id": "order_2"}}},
        })
        response = self.client.post(
            "/api/payments/razorpay/webhook/", body, content_type="application/json",
            HTTP_X_RAZORPAY_SIGNATURE=sign("hook", body),
        )
        self.assertEqual(response.status_code, 200)
        refund.assert_called_once_with("pay_2")
        self.assertEqual(Booking.objects.get(pk=booking_id).payment_status, "refunded")
