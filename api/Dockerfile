FROM python:3.12-slim

WORKDIR /app

# Install system dependencies, curl, Node.js and npm
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    nodejs \
    npm \
    libatomic1 \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY api/requirements.txt requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Install Playwright browser and its OS dependencies
RUN python -m playwright install --with-deps chromium

# Install Node dependencies (axe-core)
COPY package.json package-lock.json ./
RUN npm ci

# Copy application code and data
COPY api/ .
COPY data/ ./data/

ENV PYTHONPATH=/app

CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
