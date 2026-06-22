# Route A: pure httpx poller, no browser needed -> slim base.
FROM python:3.12-slim

WORKDIR /app

# Install deps first for layer caching.
COPY pyproject.toml README.md ./
COPY weezwatcher ./weezwatcher
RUN pip install --no-cache-dir .

# Run as a non-root user, and make the state dir writable by it before
# declaring the volume (the volume inherits these permissions when first
# created, so state writes don't hit a root-owned mount point).
RUN useradd --create-home --uid 10001 watcher \
    && mkdir -p /data && chown watcher:watcher /data
USER watcher

# STATE_FILE defaults here; the /data volume persists state across restarts.
ENV STATE_FILE=/data/state.json
VOLUME ["/data"]

ENTRYPOINT ["weezwatcher"]
