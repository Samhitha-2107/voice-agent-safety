# Pinned base image (exact patch version) + pinned lockfile = reproducible build.
FROM python:3.11.9-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src

WORKDIR /app

# Dependencies first: this layer is cached unless requirements.lock changes.
COPY requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock

COPY pyproject.toml ./
COPY policies ./policies
COPY src ./src
COPY tests ./tests

# Default command = end-to-end demo on sample data (must finish well under 3 minutes).
CMD ["python", "-m", "auditor.cli", "demo", "--out", "/tmp/sample"]
