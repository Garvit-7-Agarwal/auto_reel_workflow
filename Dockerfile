FROM python:3.12-slim-bookworm

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    UV_SYSTEM_PYTHON=1

# System dependencies: ffmpeg, Node.js 22, and Chromium shared libraries for Remotion/Playwright
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl ca-certificates gnupg ffmpeg \
    libnss3 libatk1.0-0 libatk-bridge2.0-0 libcups2 libdrm2 \
    libxkbcommon0 libxcomposite1 libxdamage1 libxfixes3 libxrandr2 \
    libgbm1 libasound2 libpango-1.0-0 libcairo2 fonts-liberation \
    && curl -fsSL https://deb.nodesource.com/setup_22.x | bash - \
    && apt-get install -y --no-install-recommends nodejs \
    && pip install --no-cache-dir uv \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Remotion Studio dependencies & headless browser
COPY remotion-studio/package*.json /app/remotion-studio/
RUN cd /app/remotion-studio && npm ci --omit=dev && npx remotion browser ensure
COPY remotion-studio/ /app/remotion-studio/

# Install Python ai-media-brand package
COPY ai-media-brand/pyproject.toml ai-media-brand/README.md /app/ai-media-brand/
COPY ai-media-brand/src /app/ai-media-brand/src
RUN cd /app/ai-media-brand && uv pip install --system --no-cache .

WORKDIR /app/ai-media-brand
EXPOSE 8080

# Default command launches the Control Dashboard; override CMD for worker runs (`ai-brand run-cycle`)
CMD ["sh", "-c", "uvicorn ai_brand.dashboard.app:create_app --factory --host 0.0.0.0 --port ${PORT:-8080}"]
