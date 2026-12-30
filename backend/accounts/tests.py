from unittest.mock import patch

from django.core.cache import cache
from django.test import override_settings
from rest_framework.test import APITestCase

from .models import User

PROVIDERS = {"github": {"client_id": "id", "client_secret": "secret"}}
PROFILE = {"uid": "42", "name": "Asha", "email": "asha@example.com", "avatar_url": ""}


@override_settings(OAUTH_PROVIDERS=PROVIDERS)
class OAuthTests(APITestCase):
    def setUp(self):
        cache.clear()

    def sign_in(self):
        url = self.client.get("/api/auth/github/url/").data["url"]
        state = url.split("state=")[1]
        return self.client.post("/api/auth/github/callback/", {"code": "abc", "state": state})

    def test_rejects_wrong_state(self):
        self.client.get("/api/auth/github/url/")
        response = self.client.post("/api/auth/github/callback/", {"code": "abc", "state": "forged"})
        self.assertEqual(response.status_code, 400)

    @patch("accounts.oauth.fetch_profile", return_value=PROFILE)
    def test_sign_in_refresh_and_logout(self, fetch):
        response = self.sign_in()
        self.assertEqual(response.status_code, 200)
        self.assertIn("access", response.data)
        self.assertTrue(self.client.cookies["refresh_token"]["httponly"])

        old = self.client.cookies["refresh_token"].value
        self.assertEqual(self.client.post("/api/auth/refresh/").status_code, 200)
        current = self.client.cookies["refresh_token"].value
        self.assertNotEqual(old, current)

        self.client.post("/api/auth/logout/")
        self.client.cookies["refresh_token"] = current
        self.assertEqual(self.client.post("/api/auth/refresh/").status_code, 401)

    @patch("accounts.oauth.fetch_profile", return_value=PROFILE)
    def test_second_sign_in_reuses_the_account(self, fetch):
        self.sign_in()
        self.sign_in()
        self.assertEqual(User.objects.count(), 1)
