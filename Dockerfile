# Base image pinned to an exact Python patch release and Debian release (trixie).
# To upgrade: change both FROM lines together, rebuild, run the tests.

# --- Stage 1: install the pinned dependencies -------------------------------
FROM python:3.13.18-slim-trixie AS builder
WORKDIR /build
COPY requirements.txt .
# requirements.txt pins every package with a hash; pip refuses anything that does not match.
RUN pip install --no-cache-dir --require-hashes --prefix=/install -r requirements.txt

# --- Stage 2: runtime image -------------------------------------------------
FROM python:3.13.18-slim-trixie
# Apply Debian security updates, then add an unprivileged user for the app.
RUN apt-get update \
 && apt-get upgrade -y --no-install-recommends \
 && rm -rf /var/lib/apt/lists/* \
 && useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin app

WORKDIR /srv
COPY --from=builder /install /usr/local
COPY app ./app

# Never run as root.
USER 10001

ENV PORT=8000 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s CMD python -c \
  "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", \"8000\")}/healthz')"

# exec makes uvicorn PID 1, so it receives SIGTERM directly and drains requests for up to 20 s.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --timeout-graceful-shutdown 20"]
