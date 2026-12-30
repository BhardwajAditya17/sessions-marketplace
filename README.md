# Sessions Marketplace

Sign in with GitHub or Google, browse sessions and book them. Creators publish and manage their own sessions.

**Stack:** React · Django REST Framework · PostgreSQL · Nginx · MinIO · Razorpay (test mode) · Docker Compose

## Setup

Requirements: Docker with Compose v2.

```bash
git clone <your-repo-url> sessions-marketplace   # or unzip the download
cd sessions-marketplace
cp .env.example .env
# edit .env: change the secrets and add OAuth keys (below)
docker-compose up --build        # or: docker compose up --build
```

Open <http://localhost:8080>. The catalog is browsable without signing in.

## OAuth client setup

Configure at least one provider. Restart with `docker-compose up -d` after editing `.env`.

### GitHub (quickest)

1. Go to GitHub → Settings → Developer settings → OAuth Apps → **New OAuth App**.
2. Homepage URL: `http://localhost:8080`
3. Authorization callback URL: `http://localhost:8080/auth/callback/github`
4. Copy the client ID, generate a client secret, and set `GITHUB_CLIENT_ID` and `GITHUB_CLIENT_SECRET`.

### Google

1. In [Google Cloud Console](https://console.cloud.google.com/), create a project and configure the OAuth consent screen (add yourself as a test user).
2. Create an **OAuth client ID** of type *Web application*.
3. Authorised redirect URI: `http://localhost:8080/auth/callback/google`
4. Set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`.

Use the exact host in `APP_URL` in your browser. `127.0.0.1` and `localhost` are different origins.

## Payments (optional)

1. In the Razorpay dashboard, switch to **Test Mode** and create API keys.
2. Set `RAZORPAY_KEY_ID` and `RAZORPAY_KEY_SECRET`, then restart.
3. Pay with a test method from Razorpay's documentation.

The webhook (`/api/payments/razorpay/webhook/`, events `payment.captured` and `order.paid`) covers browsers that close mid-payment. It needs a public HTTPS URL, such as a tunnel, and `RAZORPAY_WEBHOOK_SECRET`. To retry failed refunds: `docker-compose exec backend python manage.py retry_refunds`.

## Demo flow

1. **Log in** with GitHub or Google. New accounts have the *User* role.
2. **Become a creator:** click *Host* in the header, then *Become a creator*.
3. **Create a session:** *New session*, fill in the form, optionally add a cover image, publish.
4. **Book it:** sign in with a second account (another browser or a private window), open the session and click *Book Now*. You cannot book your own session.
5. **Review:** the booker sees it under *My bookings* (Active / Past). The creator sees it in the *Booking overview*.

With only one account, book one of the seeded "Demo Host" sessions.

## Architecture

```
browser ──▶ nginx :8080 ──▶ /        frontend  (static React build)
                        ──▶ /api/    backend   (Django + DRF, gunicorn) ──▶ db (PostgreSQL)
                        ──▶ /media/  minio     (uploaded images)
```

```
backend/
  config/        settings and URL root
  accounts/      OAuth, JWT, profile, roles
  marketplace/   sessions, bookings (services.py), payments (razorpay.py)
frontend/src/    pages/, API client, auth context, small history router
nginx/           reverse proxy
```

## Authentication and roles

- Authorization code flow. The client secret stays on the backend, and a signed-in attempt is tied to the browser with a `state` cookie.
- The backend issues a 15-minute JWT access token (kept in memory) and a 7-day refresh token (httpOnly, SameSite=Lax cookie), rotated and blacklisted on use and logout.
- Roles are enforced by the API, not just the UI. Only creators can write sessions, and only their own.
- **User** books sessions. **Creator** can also publish sessions. Upgrading is self-service from the *Host* page.

## API

| Method and path | Access |
|---|---|
| `GET /api/auth/providers/`, `GET /api/auth/{provider}/url/`, `POST /api/auth/{provider}/callback/` | public |
| `POST /api/auth/refresh/`, `POST /api/auth/logout/` | refresh cookie |
| `GET, PATCH /api/me/`, `POST /api/me/become-creator/` | signed in |
| `GET /api/sessions/?q=&price=free\|paid`, `GET /api/sessions/{id}/` | public |
| `POST /api/sessions/`, `PATCH, DELETE /api/sessions/{id}/`, `POST /api/sessions/{id}/cancel/` | creator (owner) |
| `POST /api/sessions/{id}/book/` | signed in |
| `GET /api/bookings/?scope=active\|past`, `POST /api/bookings/{id}/cancel/`, `POST /api/bookings/{id}/verify/` | booking owner |
| `GET /api/creator/sessions/`, `/bookings/`, `/stats/` | creator |

## Booking rules and rate limits

- The session row is locked while booking, so seats cannot be oversold.
- One live booking per user per session. Unpaid bookings hold a seat for 15 minutes.
- A payment arriving after the seat is gone is refunded. Cancellations of paid bookings are refunded in full.
- Sessions with bookings can be cancelled, not deleted.
- Limits: sign-in 20/min, booking 15/min, anonymous 120/min, signed-in 240/min.

## Tests

```bash
docker-compose exec backend python manage.py test
docker-compose exec backend python manage.py makemigrations --check --dry-run
```

## Troubleshooting

- **MinIO image will not pull:** MinIO stopped publishing official images in 2025, so this uses Chainguard's build. Set `MINIO_IMAGE` in `.env` to another MinIO image.
- **Changed `POSTGRES_PASSWORD` after first run:** the old password stays in the volume. `docker-compose down -v` resets it (this deletes all data).

## Before production

Serve over HTTPS with `COOKIE_SECURE=true`, pin image tags and dependency versions (add lock files), use separate least-privilege MinIO credentials, and schedule `retry_refunds` and `flushexpiredtokens`.
