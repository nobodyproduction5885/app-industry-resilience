# syntax=docker/dockerfile:1.6

# Keep the readable Python release family while pinning the validated base image identity.
FROM python:3.13-slim@sha256:8d9d0b8bcf6506481eae4907c18f5e3e7902e629f5f6d684f9e7c32e85e3ddf0 AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN pip install --upgrade pip && \
    pip wheel --no-cache-dir --wheel-dir /tmp/wheels -r requirements.txt

FROM python:3.13-slim@sha256:8d9d0b8bcf6506481eae4907c18f5e3e7902e629f5f6d684f9e7c32e85e3ddf0 AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY --from=builder /tmp/wheels /tmp/wheels
RUN pip install --no-cache-dir /tmp/wheels/* && rm -rf /tmp/wheels

COPY . .

RUN useradd --create-home --shell /bin/bash app \
    && chown -R app:app /app
USER app

EXPOSE 9000

HEALTHCHECK CMD curl --fail http://localhost:${API_PORT:-9000}/health

ENV PREFETCH_ARGS="" \
    API_PORT=9000 \
    API_ARGS=""

CMD ["bash", "-lc", "if [ -n \"$PREFETCH_ARGS\" ]; then python src/scripts/prefetch_data.py $PREFETCH_ARGS; fi; API_FLAGS=\"${API_ARGS:- --host 0.0.0.0 --port=$API_PORT}\"; exec python src/scripts/run_api.py $API_FLAGS"]
