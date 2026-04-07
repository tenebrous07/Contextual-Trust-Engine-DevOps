# =============================================================================
#  Dockerfile
#  Project: Context-Aware Trust-Based DevOps Framework
# =============================================================================
#  Multi-stage build:
#    Stage 1 (builder)  — install Python deps
#    Stage 2 (runtime)  — lean production image
#
#  Build:   docker build -t trust-devops-framework .
#  Run:     docker run --rm -e DEPLOYER_ROLE=admin trust-devops-framework
# =============================================================================

# ── Stage 1: Builder ──────────────────────────────────────────────────────────
FROM python:3.13-slim AS builder

WORKDIR /app

# Install dependencies into /install (keeps runtime layer clean)
COPY requirements.txt .
RUN pip install --upgrade pip \
    && pip install --no-cache-dir --prefix=/install -r requirements.txt


# ── Stage 2: Runtime ──────────────────────────────────────────────────────────
FROM python:3.13-slim AS runtime

WORKDIR /app

# Create non-root user
RUN groupadd -r appuser && useradd -r -g appuser appuser

# Copy installed packages from builder stage
COPY --from=builder /install /usr/local

# Copy only the application source files
COPY trust_engine.py       ./trust_engine.py
COPY policy_engine.py      ./policy_engine.py
COPY pipeline_simulator.py ./pipeline_simulator.py
COPY scenarios.json        ./scenarios.json

# Runtime environment defaults
# Credentials are NEVER baked in — inject at runtime via:
#   docker run --env-file credentials.env.local ...
#   docker run -e DEPLOYER_ROLE=admin ...
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    APP_ENV=production \
    LOG_LEVEL=INFO

USER appuser

# Healthcheck: runs a quick trust evaluation to verify the engine works
# FIX: use python3 (not python) consistent with the base image
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD python3 -c "\
from trust_engine import evaluate_trust; \
r = evaluate_trust({'user_role':'admin','location':'office','device_status':'secure','time_context':'working_hours','network_condition':'corporate_lan'}); \
assert r['trust_score'] > 0" || exit 1

# FIX: pipeline_simulator.py uses input() and blocks — use a non-interactive CMD.
# Runs a self-test on startup then keeps the container alive (responds to SIGTERM).
CMD ["python3", "-c", "\
import signal, logging\n\
logging.basicConfig(level=logging.INFO, format='%(asctime)s [TRUST ENGINE] %(message)s')\n\
from trust_engine import evaluate_trust\n\
from policy_engine import evaluate_policy\n\
ctx = {'user_role':'admin','location':'office','device_status':'secure','time_context':'working_hours','network_condition':'corporate_lan'}\n\
r = evaluate_trust(ctx)\n\
d = evaluate_policy(r, ctx)\n\
logging.info(f'Self-test OK | Score: {r[\"trust_score\"]} | Level: {r[\"trust_level\"]} | Action: {d[\"action\"]}')\n\
logging.info('Trust Engine ready. Container running.')\n\
signal.pause()\n\
"]
