FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=8770

WORKDIR /app

COPY server/ ./server/
COPY web/ ./web/
COPY config/ ./config/
COPY data/processed/ ./data/processed/

RUN mkdir -p /app/data/cache \
    && useradd --system --uid 10001 --no-create-home appuser \
    && chmod -R a+rX /app/server /app/web /app/config /app/data/processed \
    && chown -R appuser:appuser /app/data/cache

USER appuser

EXPOSE 8770

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8770/api/health', timeout=4)" || exit 1

CMD ["python3", "server/app.py"]
