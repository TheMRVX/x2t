FROM python:3.15-slim

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    DEBIAN_FRONTEND=noninteractive

LABEL org.opencontainers.image.source="https://github.com/TheMRVX/x2t" \
      org.opencontainers.image.description="High-performance, multi-media downloader engine for Twitter / X posts" \
      org.opencontainers.image.licenses="AGPL-3.0-or-later"

# Install system dependencies (FFmpeg for media processing, gcc/build-essential for tgcrypto C-extensions)
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        ffmpeg \
        curl \
        build-essential \
        python3-dev && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.12.7 /uv /uvx /usr/local/bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

WORKDIR /app

# Install locked production dependencies without dev extras for optimal layer caching
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# Copy project files and install package without re-resolving
COPY . .
RUN uv sync --frozen --no-dev --no-editable

ENV PATH="/app/.venv/bin:$PATH"

# Create directory for database and temp media
RUN mkdir -p /app/data /app/downloads/temp_bot

# Default command to run the Telegram Bot
CMD ["python", "-m", "x2t.bot.main"]
