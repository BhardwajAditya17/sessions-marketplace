import secrets

from django.conf import settings
from django.db import IntegrityError
from rest_framework import generics, status
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from . import oauth
from .models import User
from .serializers import ProfileSerializer

REFRESH_COOKIE = "refresh_token"
STATE_COOKIE = "oauth_state"
COOKIE_PATH = "/api/auth/"


def set_cookie(response, name, value, max_age):
    response.set_cookie(
        name, value, max_age=max_age, path=COOKIE_PATH,
        httponly=True, secure=settings.COOKIE_SECURE, samesite="Lax",
    )


def set_refresh_cookie(response, token):
    lifetime = settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"]
    set_cookie(response, REFRESH_COOKIE, str(token), int(lifetime.total_seconds()))


class PublicAuthView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"


class ProvidersView(PublicAuthView):
    throttle_scope = "refresh"

    def get(self, request):
        return Response({"providers": oauth.enabled_providers()})


class OAuthStartView(PublicAuthView):
    def get(self, request, provider):
        if provider not in oauth.enabled_providers():
            return Response({"detail": "This sign-in method is not configured."}, status=404)
        state = secrets.token_urlsafe(32)
        response = Response({"url": oauth.authorize_url(provider, state)})
        set_cookie(response, STATE_COOKIE, f"{provider}:{state}", 600)
        return response


class OAuthCallbackView(PublicAuthView):
    def post(self, request, provider):
        if provider not in oauth.enabled_providers():
            return Response({"detail": "This sign-in method is not configured."}, status=404)

        code = str(request.data.get("code", ""))
        state = str(request.data.get("state", ""))
        expected = request.COOKIES.get(STATE_COOKIE, "")
        if not code or not secrets.compare_digest(expected.encode(), f"{provider}:{state}".encode()):
            return Response({"detail": "Sign-in expired or was tampered with. Please try again."}, status=400)

        try:
            profile = oauth.fetch_profile(provider, code)
        except oauth.OAuthError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        user = self._get_or_create(provider, profile)
        if not user.is_active:
            return Response({"detail": "This account is disabled."}, status=403)

        refresh = RefreshToken.for_user(user)
        response = Response({"access": str(refresh.access_token), "user": ProfileSerializer(user).data})
        set_refresh_cookie(response, refresh)
        response.delete_cookie(STATE_COOKIE, path=COOKIE_PATH)
        return response

    @staticmethod
    def _get_or_create(provider, profile):
        # Accounts are matched on the provider's stable ID, never on email.
        identity = {"provider": provider, "provider_uid": profile["uid"]}
        user = User.objects.filter(**identity).first()
        if user:
            return user
        user = User(
            username=f"{provider}_{profile['uid']}",
            name=profile["name"][:120],
            email=profile["email"],
            avatar_url=profile["avatar_url"][:500],
            **identity,
        )
        user.set_unusable_password()
        try:
            user.save()
        except IntegrityError:
            user = User.objects.get(**identity)
        return user


class RefreshView(PublicAuthView):
    throttle_scope = "refresh"

    def post(self, request):
        token = request.COOKIES.get(REFRESH_COOKIE)
        if not token:
            return Response({"detail": "Not signed in."}, status=401)
        serializer = TokenRefreshSerializer(data={"refresh": token})
        try:
            serializer.is_valid(raise_exception=True)
        except (TokenError, AuthenticationFailed, User.DoesNotExist):
            response = Response({"detail": "Your session has expired."}, status=401)
            response.delete_cookie(REFRESH_COOKIE, path=COOKIE_PATH)
            return response
        response = Response({"access": serializer.validated_data["access"]})
        set_refresh_cookie(response, serializer.validated_data["refresh"])
        return response


class LogoutView(PublicAuthView):
    throttle_scope = "refresh"

    def post(self, request):
        token = request.COOKIES.get(REFRESH_COOKIE)
        if token:
            try:
                RefreshToken(token).blacklist()
            except TokenError:
                pass
        response = Response(status=204)
        response.delete_cookie(REFRESH_COOKIE, path=COOKIE_PATH)
        return response


class ProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = ProfileSerializer
    http_method_names = ["get", "patch", "options"]

    def get_object(self):
        return self.request.user


class BecomeCreatorView(APIView):
    def post(self, request):
        request.user.role = User.Role.CREATOR
        request.user.save(update_fields=["role"])
        return Response(ProfileSerializer(request.user).data)
