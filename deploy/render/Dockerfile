# Single-origin full-stack preview: Vite assets + Nginx + Flask/Gunicorn.
# Runtime data remains in the external Neon PostgreSQL branch.
FROM node:22-alpine AS frontend-build
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
ARG VITE_KATS_PUBLIC_DEMO=true
ARG VITE_KATS_DEMO_PASSWORD=Mukono-Synthetic-Demo-2026!
ENV VITE_KATS_PUBLIC_DEMO=${VITE_KATS_PUBLIC_DEMO}
ENV VITE_KATS_DEMO_PASSWORD=${VITE_KATS_DEMO_PASSWORD}
RUN npm run build

FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONPATH=/app/backend \
    APP_ENV=production \
    PORT=10000 \
    API_WORKERS=1 \
    DB_POOL_SIZE=1 \
    DB_MAX_OVERFLOW=0

RUN apt-get update \
    && apt-get install -y --no-install-recommends nginx supervisor gettext-base ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --system --create-home --shell /usr/sbin/nologin katsapp

WORKDIR /app/backend
COPY backend/requirements.txt ./requirements.txt
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY backend/ ./
COPY ops/ /app/ops/
COPY --from=frontend-build /app/frontend/dist /srv/kats/frontend
COPY deploy/render/nginx.conf.template /etc/nginx/templates/default.conf.template
COPY deploy/render/supervisord.conf /etc/supervisor/conf.d/kats.conf
COPY deploy/render/start-container.sh /usr/local/bin/kats-start

RUN chmod 0755 /usr/local/bin/kats-start \
    && mkdir -p /var/log/supervisor \
    && install -d -o www-data -g www-data /run/nginx /var/cache/nginx /var/lib/nginx /var/log/nginx \
    && chown -R katsapp:katsapp /app /srv/kats

EXPOSE 10000
HEALTHCHECK --start-period=60s --interval=30s --timeout=5s --retries=3 CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/readyz' % os.getenv('PORT', '10000'), timeout=4)" || exit 1
ENTRYPOINT ["/usr/local/bin/kats-start"]
