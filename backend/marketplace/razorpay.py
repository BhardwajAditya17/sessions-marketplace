"""Minimal Razorpay client (orders, payments, refunds and signature checks)."""
import hashlib
import hmac

import requests
from django.conf import settings

API = "https://api.razorpay.com/v1"


class PaymentError(Exception):
    pass


def enabled():
    return bool(settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET)


def _request(method, path, **kwargs):
    try:
        response = requests.request(
            method, f"{API}{path}",
            auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET),
            timeout=15, **kwargs,
        )
        response.raise_for_status()
        return response.json()
    except (requests.RequestException, ValueError) as exc:
        raise PaymentError("The payment provider is unavailable. Please try again.") from exc


def to_paise(amount):
    return int(amount * 100)


def create_order(booking):
    data = _request("POST", "/orders", json={
        "amount": to_paise(booking.amount),
        "currency": settings.CURRENCY,
        "receipt": f"booking_{booking.pk}",
    })
    return data["id"]


def capture_if_needed(payment_id, amount):
    payment = _request("GET", f"/payments/{payment_id}")
    if payment.get("status") == "authorized":
        try:
            payment = _request("POST", f"/payments/{payment_id}/capture", json={
                "amount": to_paise(amount), "currency": settings.CURRENCY,
            })
        except PaymentError:
            # Auto-capture may have run in between.
            payment = _request("GET", f"/payments/{payment_id}")
    if payment.get("status") != "captured":
        raise PaymentError("The payment has not been completed.")


def refund(payment_id):
    """Refund a payment in full. Safe to call again for an already refunded payment."""
    if _request("GET", f"/payments/{payment_id}").get("status") == "refunded":
        return
    _request("POST", f"/payments/{payment_id}/refund", json={})


def _valid(secret, message, signature):
    if not secret or not signature:
        return False
    expected = hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected.encode(), signature.encode())


def valid_checkout_signature(order_id, payment_id, signature):
    return _valid(settings.RAZORPAY_KEY_SECRET, f"{order_id}|{payment_id}".encode(), signature)


def valid_webhook_signature(body, signature):
    return _valid(settings.RAZORPAY_WEBHOOK_SECRET, body, signature)
