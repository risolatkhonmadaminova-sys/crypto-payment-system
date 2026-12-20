FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY alembic.ini create_tables.py ./
COPY migrations ./migrations
COPY app ./app
COPY frontend ./frontend

# Run as an unprivileged user
RUN useradd --create-home appuser && chown -R appuser /app
USER appuser

EXPOSE 8000

# 1. Apply database migrations.
# 2. Start the API; it also serves the web app at "/".
#    --proxy-headers: the hosting proxy passes the real client IP,
#    which the rate limiter needs.
CMD ["sh", "-c", "python create_tables.py && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
