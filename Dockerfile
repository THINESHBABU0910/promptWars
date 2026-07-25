# Atlas — Cloud Run / container entrypoint
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY public ./public
COPY pyproject.toml .

# SQLite is written to /tmp on Cloud Run (ephemeral, but fine for demo).
# The knowledge corpus and fallback bank are baked into the image.
RUN mkdir -p /app/data /tmp/atlas

# Non-root user — Cloud Run best practice.
RUN useradd -r -u 1001 appuser && chown -R appuser /app /tmp/atlas
USER appuser

EXPOSE 8080

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --workers 1"]
