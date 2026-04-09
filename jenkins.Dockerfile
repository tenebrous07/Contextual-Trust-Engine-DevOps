# =============================================================================
#  jenkins.Dockerfile
#  Custom Jenkins image for Context-Aware Trust-Based DevOps Framework
# =============================================================================
#
#  KEY DESIGN DECISIONS:
#
#  1. Docker CLI via COPY --from=docker:dind
#     The most reliable pattern for getting Docker CLI into a Jenkins image.
#     Zero apt/curl dependency — the binary is copied directly from Docker's
#     official image. Works on Intel (x86_64) AND Apple Silicon (aarch64)
#     automatically via Docker's multi-arch manifest. docker.io apt package
#     silently fails on Debian Bookworm — this approach has zero failure modes.
#
#  2. Python deps pre-installed in the image
#     All pipeline test/scan tools (pytest, bandit, ruff, etc.) are installed
#     here once at image build time, not during every pipeline run. This makes
#     the Test stage ~60s faster and independent of PyPI availability.
#
#  3. user: root in docker-compose.yml
#     Jenkins runs as root for local dev so it can access /var/run/docker.sock
#     without GID matching. The usermod step below is a safety net for any
#     non-root execution path.
# =============================================================================

# ── Stage 0: Docker CLI source ────────────────────────────────────────────────
# We don't run this image — we just copy the docker binary from it.
# docker:dind is multi-arch, so it resolves to the correct binary for
# the current build platform (x86_64 or aarch64).
FROM docker:dind AS docker-source

# ── Stage 1: Jenkins image ────────────────────────────────────────────────────
FROM jenkins/jenkins:lts-jdk21

USER root

# ── Install base system tools ─────────────────────────────────────────────────
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    ca-certificates \
    python3 \
    python3-pip \
    python3-dev \
    git \
    jq \
    && rm -rf /var/lib/apt/lists/*

# ── Copy Docker CLI from official Docker image ────────────────────────────────
# This is THE reliable way — no downloads, no apt, no version confusion.
COPY --from=docker-source /usr/local/bin/docker /usr/local/bin/docker
RUN chmod +x /usr/local/bin/docker && docker --version

# ── Docker group setup ────────────────────────────────────────────────────────
RUN groupadd -f docker && usermod -aG docker jenkins

# ── PEP 668: allow pip to install into system Python ─────────────────────────
ENV PIP_BREAK_SYSTEM_PACKAGES=1

# ── Pre-install ALL Python dependencies ──────────────────────────────────────
# Installing here means the Jenkinsfile NEVER needs to run pip install.
# This makes every build faster and independent of PyPI network access.
# NOTE: No pinned versions — let pip resolve latest stable.
#       Pinned versions in requirements.txt are for the app runtime, not for
#       the Jenkins image itself.
RUN pip3 install --no-cache-dir \
    pytest \
    pytest-cov \
    bandit \
    ruff \
    python-dateutil \
    requests

# Verify tools are available
RUN python3 --version && pytest --version && bandit --version && ruff --version

# ── Switch back to jenkins user ───────────────────────────────────────────────
USER jenkins
