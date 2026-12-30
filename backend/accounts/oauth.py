"""Server side of the OAuth 2.0 authorization code flow for Google and GitHub."""
from urllib.parse import urlencode

import requests
from django.conf import settings

TIMEOUT = 10

ENDPOINTS = {
    "google": {
        "authorize": "https://accounts.google.com/o/oauth2/v2/auth",
        "token": "https://oauth2.googleapis.com/token",
        "scope": "openid email profile",
    },
    "github": {
        "authorize": "https://github.com/login/oauth/authorize",
        "token": "https://github.com/login/oauth/access_token",
        "scope": "read:user user:email",
    },
}


class OAuthError(Exception):
    pass


def enabled_providers():
    return [
        name for name, cfg in settings.OAUTH_PROVIDERS.items()
        if cfg["client_id"] and cfg["client_secret"]
    ]


def redirect_uri(provider):
    return f"{settings.APP_URL}/auth/callback/{provider}"


def authorize_url(provider, state):
    params = {
        "client_id": settings.OAUTH_PROVIDERS[provider]["client_id"],
        "redirect_uri": redirect_uri(provider),
        "response_type": "code",
        "scope": ENDPOINTS[provider]["scope"],
        "state": state,
    }
    return f"{ENDPOINTS[provider]['authorize']}?{urlencode(params)}"


def fetch_profile(provider, code):
    """Exchange the code for a token and return a normalised profile."""
    try:
        token = _exchange_code(provider, code)
        return _google_profile(token) if provider == "google" else _github_profile(token)
    except (requests.RequestException, ValueError, KeyError) as exc:
        raise OAuthError("Could not sign in with the provider. Please try again.") from exc


def _exchange_code(provider, code):
    cfg = settings.OAUTH_PROVIDERS[provider]
    response = requests.post(
        ENDPOINTS[provider]["token"],
        data={
            "client_id": cfg["client_id"],
            "client_secret": cfg["client_secret"],
            "code": code,
            "redirect_uri": redirect_uri(provider),
            "grant_type": "authorization_code",
        },
        headers={"Accept": "application/json"},
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    # GitHub reports errors with HTTP 200 and no access_token (KeyError).
    return response.json()["access_token"]


def _get(url, token):
    response = requests.get(
        url,
        headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    return response.json()


def _google_profile(token):
    data = _get("https://openidconnect.googleapis.com/v1/userinfo", token)
    return {
        "uid": str(data["sub"]),
        "name": data.get("name", ""),
        "email": data.get("email", "") if data.get("email_verified") else "",
        "avatar_url": data.get("picture", ""),
    }


def _github_profile(token):
    data = _get("https://api.github.com/user", token)
    emails = _get("https://api.github.com/user/emails", token)
    email = next((e["email"] for e in emails if e.get("primary") and e.get("verified")), "")
    return {
        "uid": str(data["id"]),
        "name": data.get("name") or data.get("login", ""),
        "email": email,
        "avatar_url": data.get("avatar_url", ""),
    }
