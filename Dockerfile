# LSYODS Docker Image Dockerfile (Prebuild Wheel + optional Cython + Vue 3 SPA)
# Stage 1: Build unified Vue 3 SPA
FROM node:22-alpine AS frontend-builder
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# Stage 2: Runtime image matching LSYODS Prebuild Wheel Python version (3.10)
FROM python:3.10-slim-bookworm AS runtime
WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY .lsyods/wheels/ /tmp/lsyods-wheels/
RUN python -c "from pathlib import Path; w=list(Path('/tmp/lsyods-wheels').glob('lnwork_cas-*.whl')); assert len(w)==1, w" \
    && python -m pip install --no-cache-dir /tmp/lsyods-wheels/lnwork_cas-*.whl \
    && rm -rf /tmp/lsyods-wheels

COPY --from=frontend-builder /build/src/lnwork_cas/web/ui /tmp/lnwork-cas-ui
RUN python -c "import lnwork_cas, shutil; from pathlib import Path; dst=Path(lnwork_cas.__file__).resolve().parent/'web'/'ui'; shutil.rmtree(dst, ignore_errors=True); shutil.copytree('/tmp/lnwork-cas-ui', dst)" \
    && rm -rf /tmp/lnwork-cas-ui \
    && useradd --create-home --uid 10001 lnwork \
    && mkdir -p /config /app/data/assets/backgrounds /app/data/assets/icons \
    && python -m lnwork_cas --init-config /config/config.yml \
    && chown -R lnwork:lnwork /config /app

USER lnwork
EXPOSE 8443
VOLUME ["/config", "/app/data"]

ENTRYPOINT ["python", "-m", "lnwork_cas"]
CMD ["--config", "/config/config.yml"]
