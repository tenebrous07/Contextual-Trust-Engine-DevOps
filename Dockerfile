# =============================================================================
#  Dockerfile
#  Project: Context-Aware Trust-Based DevOps Framework
# =============================================================================
#  Multi-stage build:
#    Stage 1 (builder)  — install deps, run tests
#    Stage 2 (runtime)  — lean production image
# =============================================================================

# ── Stage 1: Builder ──────────────────────────────────────────────────────────
FROM python:3.11-slim AS builder

LABEL maintainer="DevOps Team"
LABEL project="Trust-Based DevOps Framework"

WORKDIR /app

# Install build tools
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy and install dependencies first (layer caching)
COPY requirements.txt .
RUN pip install --upgrade pip \
    && pip install --no-cache-dir --prefix=/install -r requirements.txt


# ── Stage 2: Runtime ──────────────────────────────────────────────────────────
FROM python:3.11-slim AS runtime

WORKDIR /app

# Create non-root user for security
RUN groupadd -r appuser && useradd -r -g appuser appuser

# Copy installed packages from builder
COPY --from=builder /install /usr/local

# Copy application source
COPY trust_engine.py       ./trust_engine.py
COPY policy_engine.py      ./policy_engine.py
COPY pipeline_simulator.py ./pipeline_simulator.py
COPY scenarios.json        ./scenarios.json

# Load credentials at runtime (not baked into image)
# credentials.env is injected via docker run --env-file or Docker secrets
# NEVER COPY credentials.env INTO THE IMAGE

# Runtime env defaults (overridden by credentials.env at runtime)
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    APP_ENV=production \
    LOG_LEVEL=INFO

# Switch to non-root
USER appuser

# Health check — ensures container is alive
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "from trust_engine import evaluate_trust; evaluate_trust({'user_role':'admin','location':'office','device_status':'secure','time_context':'working_hours','network_condition':'corporate_lan'})" || exit 1

# Default: run the pipeline simulator
CMD ["python", "pipeline_simulator.py"]
