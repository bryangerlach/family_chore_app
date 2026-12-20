# Family Chores

A simple family chores, rewards, learning, and arcade app built with Django.

## Access and security

The app has three sign-in layers:

1. **Family Access passcode** — a shared household passcode that gates the entire app, including the profile list, so names and balances are not shown to the public internet. Set it in **Parent Dashboard → Management Hub → Family Access**.
2. **Child PIN** — each child profile has its own 4-digit PIN. Selecting a child on the profile list opens their PIN screen. Profiles with no PIN cannot sign in until a parent sets one.
3. **Parent PIN** — the existing parent PIN opens the Parent Dashboard and Management Hub.

A parent can add profiles and set or change PINs in **Management Hub → Manage Profiles**. Failed PIN/passcode attempts are briefly throttled. The family passcode is stored hashed with Django's password hasher; profile PINs remain stored in the profile table as before.

Before exposing the app outside the home:

- Set a family passcode, and set a PIN for every child profile (the existing child profiles start without a PIN and stay locked until you do).
- Change the placeholder `SECRET_KEY` in `docker-compose.yml` to a long random value.
- Serve the app over HTTPS through a reverse proxy. Do not forward port `8000` directly to the internet.
- Set the environment variables below for your domain.

### Reverse proxy

Run the app bound to localhost (or a private Docker network) and put Caddy or Nginx in front of it with TLS. Example configs are in [`deploy/Caddyfile.example`](deploy/Caddyfile.example) and [`deploy/nginx.conf.example`](deploy/nginx.conf.example).

The examples include optional HTTP Basic Auth at the proxy as an extra layer in front of the app's Family Access passcode. Cloudflare Access, Tailscale, or another identity-aware proxy work the same way.

If using `docker-compose.yml` directly and the proxy runs on the host, consider changing the port mapping to `127.0.0.1:8000:8000` so only the proxy can reach Gunicorn.

### Docker environment variables

```yaml
environment:
  - DEBUG=False
  - SECRET_KEY=replace-with-a-long-random-secret
  - ALLOWED_HOSTS=chores.example.com
  - CSRF_TRUSTED_ORIGINS=https://chores.example.com
  - SESSION_COOKIE_SECURE=True
  - CSRF_COOKIE_SECURE=True
  # Optional: redirect any plain HTTP requests that reach Django to HTTPS
  - SECURE_SSL_REDIRECT=True
```

Django already trusts `X-Forwarded-Proto: https` from the proxy (`SECURE_PROXY_SSL_HEADER`) and uses `X-Forwarded-Host` (`USE_X_FORWARDED_HOST`). Make sure the proxy sets those headers as shown in the examples. Set `SESSION_COOKIE_SECURE` / `CSRF_COOKIE_SECURE` to `False` only if you are testing locally over plain HTTP.

## Running locally

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

The app runs at http://127.0.0.1:8000/.

## Running with Docker

```bash
docker compose up -d
```
