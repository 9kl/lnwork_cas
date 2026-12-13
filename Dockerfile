# LSYODS Docker Image Dockerfile (Prebuild Wheel + optional Cython)
# Built Vue 3 SPA is bundled inside the lnwork_cas wheel (src/lnwork_cas/web/ui).
FROM python:3.10-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY .lsyods/wheels/ /tmp/lsyods-wheels/
RUN python -c "from pathlib import Path; w=list(Path('/tmp/lsyods-wheels').glob('lnwork_cas-*.whl')); assert len(w)==1, w" \
    && python -m pip install --no-cache-dir /tmp/lsyods-wheels/lnwork_cas-*.whl \
    && rm -rf /tmp/lsyods-wheels \
    && useradd --create-home --uid 10001 lnwork \
    && mkdir -p /config /app/data/assets/backgrounds /app/data/assets/icons \
    && python -m lnwork_cas --init-config /config/config.yml \
    && chown -R lnwork:lnwork /config /app

USER lnwork
WORKDIR /app
EXPOSE 8443
VOLUME ["/config", "/app/data"]

ENTRYPOINT ["python", "-m", "lnwork_cas"]
CMD ["--config", "/config/config.yml"]
