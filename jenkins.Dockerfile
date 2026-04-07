# =============================================================================
#  jenkins.Dockerfile
#  Custom Jenkins image with Docker CLI + Python3 pre-installed
#  Used by docker-compose.yml to build the Jenkins service
# =============================================================================
#  Why a custom image?
#    The official jenkins/jenkins:lts-jdk17 image has no Docker CLI or Python.
#    The pipeline needs both — Docker to build/run containers, Python to run
#    trust_engine.py + policy_engine.py directly on the agent.
# =============================================================================

# Java 17 reached EOL — using Java 21 LTS (current Jenkins recommended runtime)
FROM jenkins/jenkins:lts-jdk21

USER root

# Install Docker CLI + Python3 + pip
RUN apt-get update && apt-get install -y --no-install-recommends \
    docker.io \
    python3 \
    python3-pip \
    python3-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Add jenkins user to the docker group so it can run docker commands
# via the mounted socket /var/run/docker.sock
RUN usermod -aG docker jenkins

# Switch back to jenkins user
USER jenkins
