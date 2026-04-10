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
#     every build faster and independent of PyPI network availability.
#
#  3. user: root in docker-compose.yml
#     Jenkins runs as root for local dev so it can access /var/run/docker.sock
#     without GID matching. The usermod step below is a safety net for any
#     non-root execution path.
#
#  4. PIP_BREAK_SYSTEM_PACKAGES=1
#     Modern Debian marks the system Python as "externally managed" (PEP 668).
#     This env var tells pip to install into it anyway — required inside
#     a container where there is no virtualenv around the system Python.
# =============================================================================

# ── Stage 0: Docker CLI source ────────────────────────────────────────────────
# We don't run this image — we ONLY use it to copy the docker binary.
# docker:dind is multi-arch, so it resolves to the correct binary
# for the build platform automatically (x86_64 or aarch64).
FROM docker:dind AS docker-source

# ── Stage 1: Jenkins image ────────────────────────────────────────────────────
FROM jenkins/jenkins:lts-jdk21

USER root

# ── System packages ───────────────────────────────────────────────────────────
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    ca-certificates \
    python3 \
    python3-pip \
    python3-dev \
    git \
    jq \
    && rm -rf /var/lib/apt/lists/*

# ── Docker CLI — copied from official Docker image (zero failure mode) ────────
# docker.io from apt silently fails on Debian Bookworm; this never does.
COPY --from=docker-source /usr/local/bin/docker /usr/local/bin/docker
RUN chmod +x /usr/local/bin/docker \
    && docker --version

# ── Docker group — allow jenkins user to use Docker socket ───────────────────
RUN groupadd -f docker && usermod -aG docker jenkins

# ── PEP 668 override — required for system pip installs inside containers ─────
ENV PIP_BREAK_SYSTEM_PACKAGES=1

# ── Pre-install ALL Python tool dependencies ──────────────────────────────────
# Installed once here so the Jenkinsfile NEVER needs to run pip install.
#
# NOTE: Do NOT run `pip install --upgrade pip` here.
#   The Debian apt-installed pip has no RECORD file, so pip cannot uninstall
#   itself to upgrade → "error: uninstall-no-record-file". The apt pip (25.x)
#   is already modern enough; no upgrade is needed.
#
# Explicit minimum versions for Python 3.13 AST/stdlib compatibility:
#   bandit  >= 1.7.7  — Python 3.13 AST support
#   pytest  >= 7.4.0  — stable on 3.12/3.13
#   ruff    >= 0.3.0  — fast Rust linter, full 3.13 support
RUN pip3 install --no-cache-dir \
        "pytest>=7.4.0" \
        "pytest-cov>=4.1.0" \
        "bandit>=1.7.7" \
        "ruff>=0.3.0" \
        "python-dateutil>=2.8.2" \
        "requests>=2.28.0"

# ── Verify all tools installed correctly ──────────────────────────────────────
RUN python3 --version \
    && pip3  --version \
    && pytest   --version \
    && bandit   --version \
    && ruff     --version \
    && docker   --version \
    && git      --version

# ── Drop back to the jenkins user for runtime ─────────────────────────────────
USER jenkins
