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
# Apply Debian security updates, remove pip, then add an unprivileged user for the app.
# The app never installs packages at runtime. pip and its spare copy in ensurepip carry
# their own bundled libraries (urllib3, msgpack, setuptools) that the image scan flags.
# VibeHub reuses this layer from its build cache while the line is unchanged, so new
# Debian fixes are NOT picked up by a plain rebuild. When the image scan reports a Debian
# package with a fixed version, set the date below to today: that forces a fresh upgrade.
RUN echo "Debian security updates as of 2026-12-11" \
 && apt-get update \
 && DEBIAN_FRONTEND=noninteractive apt-get upgrade -y --no-install-recommends \
 && rm -rf /var/lib/apt/lists/* \
 && python -m pip uninstall --yes --root-user-action=ignore pip \
 && rm -rf /usr/local/lib/python3.*/ensurepip/_bundled \
 && useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin app

WORKDIR /srv
COPY --from=builder /install /usr/local
COPY app ./app

# Never run as root.
USER 10001

# 8080 is the port of the VibeHub service; EXPOSE must match it.
ENV PORT=8080 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=3s CMD python -c \
  "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\", \"8080\")}/healthz')"

# exec makes uvicorn PID 1, so it receives SIGTERM directly and drains requests for up to 20 s.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080} --timeout-graceful-shutdown 20"]
