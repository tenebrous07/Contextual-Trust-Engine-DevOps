# =============================================================================
#  Dockerfile — Context-Aware Trust-Based DevOps Framework
#  Multi-stage build: builder → runtime
# =============================================================================
#
#  Build:  docker build -t trust-devops-framework:latest .
#  Run:    docker run --rm trust-devops-framework:latest
#
#  DESIGN:
#    Stage 1 (builder)  — install all Python deps into /deps (isolated layer)
#    Stage 2 (runtime)  — copy only /deps + source files; no pip, no build tools
#
#  This keeps the production image small (~120MB) and free of build tooling.
# =============================================================================

# ── Stage 1: Builder ──────────────────────────────────────────────────────────
FROM python:3.13-slim AS builder

WORKDIR /build

# Copy requirements first so this layer is cached until requirements change
COPY requirements.txt .

# Install into /deps — keeps the layer self-contained and easy to COPY
RUN pip install --upgrade pip --quiet \
    && pip install \
        --no-cache-dir \
        --target /deps \
        -r requirements.txt


# ── Stage 2: Runtime ──────────────────────────────────────────────────────────
FROM python:3.13-slim AS runtime

LABEL maintainer="thejesh"
LABEL project="context-aware-trust-devops"
LABEL description="Trust-based deployment policy engine"

WORKDIR /app

# Create non-root user for security
RUN groupadd -r appuser && useradd -r -g appuser -d /app appuser

# Copy installed packages from builder stage
COPY --from=builder /deps /app/deps

# Copy only the application source files (no tests, no scripts, no __pycache__)
COPY trust_engine.py       ./
COPY policy_engine.py      ./
COPY pipeline_simulator.py ./
COPY scenarios.json        ./

# Add /app/deps to PYTHONPATH so imports resolve correctly
ENV PYTHONPATH=/app/deps \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    APP_ENV=production \
    LOG_LEVEL=INFO

USER appuser

# Healthcheck: quick trust evaluation to verify the engine is working
HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
    CMD python3 -c "\
from trust_engine import evaluate_trust; \
r = evaluate_trust({'user_role':'admin','location':'office','device_status':'secure',\
'time_context':'working_hours','network_condition':'corporate_lan'}); \
assert r['trust_score'] > 0, f'health check failed: score={r[\"trust_score\"]}'" \
    || exit 1

# Default: run a self-test then wait (keeps container alive, responds to SIGTERM)
CMD ["python3", "-c", "\
import signal, logging, sys\n\
logging.basicConfig(level=logging.INFO, format='%(asctime)s [TRUST ENGINE] %(message)s')\n\
sys.path.insert(0, '/app/deps')\n\
from trust_engine import evaluate_trust\n\
from policy_engine import evaluate_policy\n\
ctx = {'user_role':'admin','location':'office','device_status':'secure',\
'time_context':'working_hours','network_condition':'corporate_lan'}\n\
t = evaluate_trust(ctx)\n\
p = evaluate_policy(t, ctx)\n\
logging.info(f'Self-test OK | score={t[\"trust_score\"]} level={t[\"trust_level\"]} action={p[\"action\"]}')\n\
logging.info('Trust Engine ready.')\n\
signal.pause()\n\
"]
