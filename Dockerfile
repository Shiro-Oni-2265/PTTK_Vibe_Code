FROM python:3.12-slim AS api
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv/backend
COPY backend/requirements-core.txt .
RUN pip install --no-cache-dir -r requirements-core.txt \
    && useradd --create-home --uid 10001 market \
    && install -d -o market -g market /data
COPY backend/alembic.ini .
COPY backend/alembic alembic/
COPY backend/app app/
COPY backend/scripts scripts/
COPY backend/static/catalog static/catalog/
USER market
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8008", "--workers", "1", "--no-access-log", "--proxy-headers", "--forwarded-allow-ips", "127.0.0.1"]

FROM node:22-alpine AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ .
RUN npm run build

FROM caddy:2-alpine AS web
ENV MARKET_ROOT=/srv
COPY deploy/Caddyfile /etc/caddy/Caddyfile
COPY --from=frontend /build/dist/ /srv/
