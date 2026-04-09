# =============================================================================
#  jenkins.Dockerfile
#  Custom Jenkins image with Docker CLI + Python3 pre-installed
#  Used by docker-compose.yml to build the Jenkins service
# =============================================================================
#  Why a custom image?
#    The official jenkins/jenkins:lts-jdk21 image has no Docker CLI or Python.
#    The pipeline needs both — Docker to build/run containers, Python to run
#    trust_engine.py + policy_engine.py directly on the agent.
#
#  FIX (docker: not found):
#    docker.io from apt is unreliable on Debian Bookworm — it sometimes
#    fails silently or is missing from the default apt cache. We now install
#    Docker CLI as an official static binary directly from download.docker.com.
#    This approach:
#      ✅  Works on Intel (x86_64) AND Apple Silicon (aarch64)
#      ✅  No apt dependency or version conflicts
#      ✅  Always produces /usr/local/bin/docker
#      ✅  Verified with `docker --version` at build time
# =============================================================================

FROM jenkins/jenkins:lts-jdk21

USER root

# ── Step 1: Base tools ────────────────────────────────────────────────────────
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    ca-certificates \
    python3 \
    python3-pip \
    python3-dev \
    git \
    && rm -rf /var/lib/apt/lists/*

# ── Step 2: Docker CLI — static binary (architecture-aware) ──────────────────
# We extract ONLY the `docker` client binary from the official release tarball.
# No daemon, no docker-compose, just the CLI that the Jenkinsfile needs.
RUN set -eux; \
    ARCH=$(uname -m); \
    DOCKER_VERSION="27.3.1"; \
    echo "Installing Docker CLI ${DOCKER_VERSION} for ${ARCH}..."; \
    curl -fsSL "https://download.docker.com/linux/static/stable/${ARCH}/docker-${DOCKER_VERSION}.tgz" \
        | tar -xz --strip-components=1 -C /usr/local/bin docker/docker; \
    chmod +x /usr/local/bin/docker; \
    docker --version

# ── Step 3: Add jenkins user to the docker group ─────────────────────────────
# This lets the jenkins user talk to the mounted Docker socket.
# (docker-compose.yml also sets user: root as a safety net for local dev)
RUN groupadd -f docker && usermod -aG docker jenkins

# ── Step 4: PEP 668 — allow pip to install into the system Python ─────────────
# Modern Debian marks the system Python as "externally managed".
# Without this, any `pip3 install` in the Jenkinsfile fails with:
#   "error: externally-managed-environment"
ENV PIP_BREAK_SYSTEM_PACKAGES=1

# ── Step 5: Pre-install Python test/scan tools so pipeline stages are fast ───
# Installing here (once at image build) is faster than installing every run.
RUN pip3 install --no-cache-dir pytest pytest-cov bandit ruff

# Switch back to jenkins user (docker-compose overrides this with user: root)
USER jenkins
