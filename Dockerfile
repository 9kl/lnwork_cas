# Stage 1: Build unified Vue 3 SPA
FROM node:22-alpine AS frontend-builder
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm install --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# Stage 2: Twisted + SQLAlchemy Python runtime
FROM python:3.11-slim AS runtime
WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN pip install --no-cache-dir uv

COPY pyproject.toml README.md ./
COPY src/ ./src/
COPY --from=frontend-builder /build/src/lnwork_cas/web/ui ./src/lnwork_cas/web/ui

RUN pip install --no-cache-dir .

EXPOSE 8443

ENTRYPOINT ["lnwork-cas"]
CMD ["--config", "/app/config.local.yml"]
