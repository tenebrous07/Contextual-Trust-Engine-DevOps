# =============================================================================
#  Dockerfile — Context-Aware Trust-Based DevOps Framework
#  Multi-stage build: builder → runtime
# =============================================================================
#
#  FIX: replaced --target /deps with a proper Python virtualenv.
#  `pip install --target` can fail with certain packages that have C extensions
#  or conflict with the existing Python path. A venv is the correct,
#  reliable way to isolate deps in a multi-stage Docker build.
#
#  Stage 1 (builder): create /venv, install all deps into it
#  Stage 2 (runtime): copy /venv + source; run as non-root appuser
#
#  Build: docker build -t trust-devops-framework:latest .
#  Run:   docker run --rm trust-devops-framework:latest
# =============================================================================

# ── Stage 1: Builder ──────────────────────────────────────────────────────────
FROM python:3.13-slim AS builder

WORKDIR /build

# Copy requirements first — layer is cached until requirements.txt changes
COPY requirements.txt .

# Create virtualenv and install deps into it
# venv is the correct isolation mechanism for multi-stage Python builds
RUN python3 -m venv /venv \
    && /venv/bin/pip install --upgrade pip --quiet \
    && /venv/bin/pip install --no-cache-dir -r requirements.txt


# ── Stage 2: Runtime ──────────────────────────────────────────────────────────
FROM python:3.13-slim AS runtime

LABEL maintainer="thejesh"
LABEL project="context-aware-trust-devops"
LABEL description="Trust-based deployment policy engine"

WORKDIR /app

# Non-root user for security
RUN groupadd -r appuser && useradd -r -g appuser -d /app appuser

# Copy the entire virtualenv from the builder stage
COPY --from=builder /venv /venv

# Copy only the application source files
COPY trust_engine.py       ./
COPY policy_engine.py      ./
COPY pipeline_simulator.py ./
COPY scenarios.json        ./

# Use the venv's Python and binaries by default
ENV PATH="/venv/bin:$PATH" \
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
assert r['trust_score'] > 0" \
    || exit 1

# Default: run self-test then stay alive (responds to SIGTERM)
CMD ["python3", "-c", "\
import signal, logging\n\
logging.basicConfig(level=logging.INFO, format='%(asctime)s [TRUST ENGINE] %(message)s')\n\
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
