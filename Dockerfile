# ========================================
# Single-Stage Dockerfile for TVS Vote App
# ========================================
# IMPORTANT: Run ci.sh before building this Docker image
# ci.sh builds the React frontend and places it in backend_py/frontend-build/
# ========================================

FROM python:3.11-slim

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=8000

# Install runtime dependencies (no gcc needed - all packages use wheels)
RUN apt-get update && apt-get install -y --no-install-recommends \
    postgresql-client \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY backend_py/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r /tmp/requirements.txt && \
    rm /tmp/requirements.txt

# Set working directory
WORKDIR /app

# Copy backend code (includes frontend-build/ from ci.sh)
COPY backend_py/ ./

# Verify frontend build exists (fails fast if ci.sh wasn't run)
RUN test -d frontend-build && test -f frontend-build/index.html || \
    (echo "ERROR: frontend-build/ not found. Run ci.sh before docker build." && exit 1)

# Create necessary directories and set up non-root user
RUN mkdir -p logs alembic/versions && \
    groupadd -r appuser && \
    useradd -r -g appuser appuser && \
    chown -R appuser:appuser /app

# Switch to non-root user
USER appuser

# Expose port
EXPOSE 8000

# Health check (uses PORT env var)
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:${PORT}/api/health || exit 1

# Default command (uses PORT env var)
CMD sh -c "uvicorn src.main:app --host 0.0.0.0 --port ${PORT}"
