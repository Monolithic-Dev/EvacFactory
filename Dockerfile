FROM node:20-slim AS web-builder
WORKDIR /web
COPY web/package*.json ./
RUN npm ci || true
COPY web/ ./
RUN npm run build || mkdir -p dist

FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    libraqm0 \
    make \
    git \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir uv

WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

COPY . .
COPY --from=web-builder /web/dist /app/web/dist
RUN uv sync --frozen --no-dev

ENV EVACFACTORY_DATA_DIR=/app/data
ENV PATH="/app/.venv/bin:${PATH}"
