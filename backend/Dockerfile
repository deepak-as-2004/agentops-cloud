# ---- Build stage ----
FROM python:3.12-slim AS builder

# Install uv for fast, deterministic dependency resolution
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

# Copy dependency files first for layer caching
COPY pyproject.toml ./
COPY uv.lock* ./

# Install production dependencies
RUN uv sync --frozen --no-dev --no-install-project

# Copy application code
COPY . .

# ---- Runtime stage ----
FROM python:3.12-slim AS runtime

WORKDIR /app

# Set production environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=8000 \
    HOST=0.0.0.0

# Copy virtual env and application from builder
COPY --from=builder /app /app

# Create unprivileged service user
RUN groupadd -r agentops && useradd -r -g agentops -s /bin/false agentops \
    && mkdir -p /app/uploads && chown -R agentops:agentops /app

USER agentops

# Expose default port (cloud providers map via $PORT)
EXPOSE 8000

# Health check dynamically checking assigned $PORT
HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request, os; p = os.getenv('PORT', '8000'); urllib.request.urlopen(f'http://localhost:{p}/health')" || exit 1

# Start ASGI application supporting cloud-assigned $PORT
CMD ["sh", "-c", "/app/.venv/bin/python run_server.py"]
