FROM node:22-bookworm-slim AS node

FROM python:3.12-slim

WORKDIR /app

# Install the Node runtime required by Lighthouse.
COPY --from=node /usr/local/ /usr/local/

# Install system dependencies.
RUN apt-get update && apt-get install -y --no-install-recommends \
    libatomic1 \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY api/requirements.txt requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Install Playwright browser and its OS dependencies
RUN python -m playwright install --with-deps chromium

# Install Axe and Lighthouse dependencies.
COPY package.json package-lock.json ./
RUN node -e "const [major, minor] = process.versions.node.split('.').map(Number); if (major < 22 || (major === 22 && minor < 19)) process.exit(1)" \
    && npm ci

# Copy application code and data
COPY api/ .
COPY data/ ./data/

ENV PYTHONPATH=/app

CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
