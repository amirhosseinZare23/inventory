# Deployment Guide

How to run the Inventory Management System in production with Docker Compose.

## 1. Architecture

```text
                Internet
                   |
            web (Nginx) :80 / :443
        /          |             \
  built SPA   /api/, /admin/    /static/, /media/
               |                 (shared volumes)
          backend (Gunicorn) :8000
           /           \
      db (PostgreSQL)  redis --- worker (Celery), beat (Celery)
```

- Only the `web` service publishes ports. PostgreSQL, Redis and Gunicorn are reachable only inside the Compose network.
- The `web` image contains the built frontend and the Nginx configuration.
- The `backend` image is used for three services: `backend` (Gunicorn), `worker` and `beat`.

## 2. Nginx configuration

| File | Used for |
|---|---|
| `nginx/prod.conf` | Plain HTTP. Built into the `web` image. Use it for a local production test, or behind a load balancer that terminates TLS. |
| `nginx/prod-tls.conf.template` | HTTPS on the server itself. Mounted at `/etc/nginx/templates/default.conf.template`; the Nginx image replaces `${SERVER_NAME}` when it starts and the result replaces `prod.conf`. |
| `nginx/snippets/*.conf` | Parts shared by both: proxy settings, security headers, the locations. |

What the configuration does:

- `/api/` and `/admin/` go to Gunicorn with the original host, client IP and scheme.
- `/static/` and `/media/` are served from shared volumes by Nginx directly.
- Hashed frontend assets (`/assets/...`) are cached for a year; `index.html` is never cached, so a new release is picked up immediately.
- Every other path returns `index.html`, so reloading a client-side route such as `/sales/12` works.
- Swagger UI and ReDoc assets come from `/static/` (drf-spectacular-sidecar), so the documentation needs no external CDN.

## 3. HTTPS with Let's Encrypt

1. Point the domain's DNS `A` record to the server.
2. Start the stack once with plain HTTP (`prod.conf`), so port 80 answers.
3. Get a certificate with certbot in webroot mode:

   ```bash
   docker run --rm \
     -v certbot-www:/var/www/certbot \
     -v letsencrypt:/etc/letsencrypt \
     certbot/certbot certonly --webroot -w /var/www/certbot \
     -d inventory.example.com --email you@example.com --agree-tos --no-eff-email
   ```

4. Switch `web` to the TLS template (see `docker-compose.prod.yml`, section "HTTPS"), set `SERVER_NAME` and restart `web`.
5. Renew automatically, for example daily from cron:

   ```bash
   docker run --rm -v certbot-www:/var/www/certbot -v letsencrypt:/etc/letsencrypt \
     certbot/certbot renew --quiet && docker compose -f docker-compose.prod.yml exec web nginx -s reload
   ```
