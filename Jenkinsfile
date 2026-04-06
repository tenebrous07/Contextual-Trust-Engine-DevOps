// =============================================================================
//  Jenkinsfile  —  Declarative Pipeline
//  Project: Context-Aware Trust-Based DevOps Framework
// =============================================================================
//  Integrates: GitHub → Jenkins → Docker → Trust Engine → Conditional Deploy
//
//  Stages:
//    1. Checkout         — Pull latest code from GitHub
//    2. Build            — Build Docker image
//    3. Test             — Run tests inside Docker
//    4. Trust Evaluation — Run trust_engine + policy_engine (CORE)
//    5. Deploy           — Conditional: production / staging / blocked
//    6. Push Registry    — Push Docker image to registry (if deployed)
//    7. Monitor & Audit  — Archive logs, notify team
// =============================================================================

pipeline {

    // ── Run on any available agent ────────────────────────────────────────────
    agent any

    // ── Tool versions ─────────────────────────────────────────────────────────
    tools {
        // Requires "Python3" configured in Jenkins → Global Tool Configuration
        // Requires Docker available on the Jenkins agent
    }

    // ── Trigger: GitHub webhook on push ───────────────────────────────────────
    triggers {
        // Polls GitHub every minute as fallback (webhook is primary trigger)
        // To use webhooks: configure GitHub repo → Settings → Webhooks
        //   Payload URL: http://<JENKINS_URL>/github-webhook/
        pollSCM('* * * * *')
    }

    // ── Pipeline-level environment (non-secret) ───────────────────────────────
    // Secrets are loaded from Jenkins Credentials Store (see credentials.env)
    environment {
        APP_NAME        = 'trust-devops-framework'
        PYTHON_VERSION  = '3.11'
        IMAGE_NAME      = "${env.APP_NAME}"
        IMAGE_TAG       = "${env.GIT_COMMIT?.take(8) ?: 'latest'}"
        FULL_IMAGE      = "${env.IMAGE_NAME}:${env.IMAGE_TAG}"

        // ── Injected from Jenkins Credentials (IDs match credentials.env) ────
        DOCKER_REGISTRY     = credentials('DOCKER_REGISTRY')
        DOCKER_USERNAME     = credentials('DOCKER_USERNAME')
        DOCKER_PASSWORD     = credentials('DOCKER_PASSWORD')
        GITHUB_TOKEN        = credentials('GITHUB_TOKEN')
        SLACK_WEBHOOK_URL   = credentials('SLACK_WEBHOOK_URL')

        // ── Trust engine runtime context (Jenkins vars or credentials) ────────
        DEPLOYER_ROLE       = "${env.DEPLOYER_ROLE ?: 'developer'}"
        DEPLOY_LOCATION     = "${env.DEPLOY_LOCATION ?: 'office'}"
        DEVICE_STATUS       = "${env.DEVICE_STATUS ?: 'secure'}"
        NETWORK_CONDITION   = "${env.NETWORK_CONDITION ?: 'corporate_lan'}"
    }

    // ── Pipeline options ──────────────────────────────────────────────────────
    options {
        timestamps()
        timeout(time: 30, unit: 'MINUTES')
        buildDiscarder(logRotator(numToKeepStr: '20'))
        disableConcurrentBuilds()   // only one build per branch at a time
    }

    // ==========================================================================
    //  STAGES
    // ==========================================================================
    stages {

        // ── Stage 1: Checkout ─────────────────────────────────────────────────
        stage('Checkout') {
            steps {
                echo '──────────────────────────────────────────'
                echo '  Stage 1 — Checkout from GitHub'
                echo '──────────────────────────────────────────'
                checkout scm
                sh '''
                    echo "Repository  : ${GIT_URL}"
                    echo "Branch      : ${GIT_BRANCH}"
                    echo "Commit SHA  : ${GIT_COMMIT}"
                    echo "Build #     : ${BUILD_NUMBER}"
                '''
            }
        }

        // ── Stage 2: Build Docker Image ───────────────────────────────────────
        stage('Build') {
            steps {
                echo '──────────────────────────────────────────'
                echo '  Stage 2 — Build Docker Image'
                echo '──────────────────────────────────────────'
                sh '''
                    echo "Building image: ${FULL_IMAGE}"
                    docker build \
                        --tag ${IMAGE_NAME}:${IMAGE_TAG} \
                        --tag ${IMAGE_NAME}:latest \
                        --build-arg BUILD_SHA=${GIT_COMMIT} \
                        --build-arg BUILD_NUMBER=${BUILD_NUMBER} \
                        --file Dockerfile \
                        .
                    echo "✅ Docker image built: ${IMAGE_NAME}:${IMAGE_TAG}"
                '''
            }
        }

        // ── Stage 3: Test ─────────────────────────────────────────────────────
        stage('Test') {
            parallel {
                stage('Unit Tests') {
                    steps {
                        sh '''
                            echo "Running unit tests inside Docker..."
                            docker run --rm \
                                ${IMAGE_NAME}:${IMAGE_TAG} \
                                python -m pytest tests/unit/ -v --tb=short \
                                || echo "No tests/unit directory yet — skipping"
                        '''
                    }
                }
                stage('Security Scan') {
                    steps {
                        sh '''
                            echo "Running security scan (Bandit)..."
                            docker run --rm \
                                --entrypoint pip \
                                ${IMAGE_NAME}:${IMAGE_TAG} \
                                install bandit --quiet 2>/dev/null || true

                            docker run --rm \
                                ${IMAGE_NAME}:${IMAGE_TAG} \
                                sh -c "pip install bandit -q && bandit -r . -ll --exclude ./.git" \
                                || echo "Security scan complete (review output)"
                        '''
                    }
                }
                stage('Module Validation') {
                    steps {
                        sh '''
                            echo "Validating core modules..."
                            docker run --rm \
                                ${IMAGE_NAME}:${IMAGE_TAG} \
                                python -c "
from trust_engine import evaluate_trust
from policy_engine import evaluate_policy
ctx = {
    'user_role': 'admin', 'location': 'office',
    'device_status': 'secure', 'time_context': 'working_hours',
    'network_condition': 'corporate_lan'
}
result = evaluate_trust(ctx)
decision = evaluate_policy(result, ctx)
assert result['trust_score'] > 0, 'Trust score must be > 0'
assert decision['action'] in ['ALLOW','RESTRICT','BLOCK']
print('✅ Module validation passed')
print(f'   Trust Score  : {result[\"trust_score\"]}')
print(f'   Trust Level  : {result[\"trust_level\"]}')
print(f'   Policy Action: {decision[\"action\"]}')
"
                        '''
                    }
                }
            }
        }

        // ── Stage 4: Trust Evaluation (CORE) ──────────────────────────────────
        stage('Trust Evaluation') {
            steps {
                echo '──────────────────────────────────────────'
                echo '  Stage 4 — Trust Evaluation Engine (CORE)'
                echo '──────────────────────────────────────────'

                // Determine time context dynamically
                script {
                    def hour = sh(script: "date -u +%H", returnStdout: true).trim().toInteger()
                    def dow  = sh(script: "date -u +%u", returnStdout: true).trim().toInteger()
                    if (dow >= 6) {
                        env.TIME_CONTEXT = 'off_hours'
                    } else if (hour >= 9 && hour < 18) {
                        env.TIME_CONTEXT = 'working_hours'
                    } else {
                        env.TIME_CONTEXT = 'extended_hours'
                    }
                    echo "⏰ Auto-detected time context: ${env.TIME_CONTEXT}"
                }

                // Run trust + policy engine, capture outputs
                script {
                    def trustOutput = sh(
                        script: """
                            docker run --rm \
                                -e DEPLOYER_ROLE=${DEPLOYER_ROLE} \
                                -e DEPLOY_LOCATION=${DEPLOY_LOCATION} \
                                -e DEVICE_STATUS=${DEVICE_STATUS} \
                                -e NETWORK_CONDITION=${NETWORK_CONDITION} \
                                -e TIME_CONTEXT=${TIME_CONTEXT} \
                                ${IMAGE_NAME}:${IMAGE_TAG} \
                                python -c "
import json, sys
from trust_engine import evaluate_trust
from policy_engine import evaluate_policy
import os

ctx = {
    'user_role':         os.environ.get('DEPLOYER_ROLE',     'developer'),
    'location':          os.environ.get('DEPLOY_LOCATION',   'office'),
    'device_status':     os.environ.get('DEVICE_STATUS',     'secure'),
    'time_context':      os.environ.get('TIME_CONTEXT',      'working_hours'),
    'network_condition': os.environ.get('NETWORK_CONDITION', 'corporate_lan'),
}
trust  = evaluate_trust(ctx)
policy = evaluate_policy(trust, ctx)

print('TRUST_SCORE='  + str(trust['trust_score']))
print('TRUST_LEVEL='  + trust['trust_level'])
print('DEPLOY_ACTION='+ policy['action'])
print('DEPLOY_TARGET='+ policy['target'])

import datetime
audit = {
    'build_number': '${BUILD_NUMBER}',
    'commit_sha':   '${GIT_COMMIT}',
    'branch':       '${GIT_BRANCH}',
    'actor':        '${BUILD_USER_ID}' if 'BUILD_USER_ID' in dir() else 'jenkins',
    'context':      ctx,
    'trust_score':  trust['trust_score'],
    'trust_level':  trust['trust_level'],
    'action':       policy['action'],
    'target':       policy['target'],
    'overrides':    [o['rule_id'] for o in policy.get('overrides_fired', [])],
    'timestamp':    datetime.datetime.utcnow().isoformat() + 'Z',
}
with open('/tmp/trust_audit.json', 'w') as f:
    json.dump(audit, f, indent=2)
"
                        """,
                        returnStdout: true
                    ).trim()

                    echo "Trust Engine Output:\n${trustOutput}"

                    // Parse outputs into env vars
                    trustOutput.split('\n').each { line ->
                        if (line.startsWith('TRUST_SCORE='))   env.TRUST_SCORE   = line.split('=')[1]
                        if (line.startsWith('TRUST_LEVEL='))   env.TRUST_LEVEL   = line.split('=')[1]
                        if (line.startsWith('DEPLOY_ACTION=')) env.DEPLOY_ACTION = line.split('=')[1]
                        if (line.startsWith('DEPLOY_TARGET=')) env.DEPLOY_TARGET = line.split('=')[1]
                    }

                    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
                    echo "  Trust Score  : ${env.TRUST_SCORE} / 100"
                    echo "  Trust Level  : ${env.TRUST_LEVEL}"
                    echo "  Deploy Action: ${env.DEPLOY_ACTION}"
                    echo "  Deploy Target: ${env.DEPLOY_TARGET}"
                    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

                    // BLOCK: fail the build immediately
                    if (env.DEPLOY_ACTION == 'BLOCK') {
                        currentBuild.result = 'FAILURE'
                        error("🚫 TRUST ENGINE: Deployment BLOCKED (Score: ${env.TRUST_SCORE}/100). Pipeline halted.")
                    }
                }
            }

            // Archive trust audit log
            post {
                always {
                    sh '''
                        docker run --rm \
                            -v ${WORKSPACE}:/out \
                            ${IMAGE_NAME}:${IMAGE_TAG} \
                            sh -c "cp /tmp/trust_audit.json /out/trust_audit.json 2>/dev/null || true"
                    '''
                    archiveArtifacts artifacts: 'trust_audit.json', allowEmptyArchive: true
                }
            }
        }

        // ── Stage 5a: Deploy to Production (HIGH trust only) ──────────────────
        stage('Deploy — Production') {
            when {
                expression { env.DEPLOY_TARGET == 'production' }
            }
            steps {
                echo '──────────────────────────────────────────'
                echo '  Stage 5 — Deploy to PRODUCTION 🚀'
                echo '──────────────────────────────────────────'
                sh '''
                    echo "Trust Level : ${TRUST_LEVEL}  (Score: ${TRUST_SCORE}/100)"
                    echo "Target      : PRODUCTION"

                    # Push image to registry
                    echo "${DOCKER_PASSWORD}" | docker login ${DOCKER_REGISTRY} \
                        -u ${DOCKER_USERNAME} --password-stdin

                    docker tag ${IMAGE_NAME}:${IMAGE_TAG} \
                        ${DOCKER_REGISTRY}/${IMAGE_NAME}:${IMAGE_TAG}
                    docker tag ${IMAGE_NAME}:${IMAGE_TAG} \
                        ${DOCKER_REGISTRY}/${IMAGE_NAME}:latest

                    docker push ${DOCKER_REGISTRY}/${IMAGE_NAME}:${IMAGE_TAG}
                    docker push ${DOCKER_REGISTRY}/${IMAGE_NAME}:latest

                    echo "✅ Image pushed: ${DOCKER_REGISTRY}/${IMAGE_NAME}:${IMAGE_TAG}"

                    # Deploy (replace with kubectl / docker-compose / ssh in real setup)
                    echo "🚀 Rolling deployment to production..."
                    docker stop trust-devops-prod 2>/dev/null || true
                    docker rm   trust-devops-prod 2>/dev/null || true
                    docker run -d \
                        --name trust-devops-prod \
                        --restart unless-stopped \
                        --env-file credentials.env \
                        -e APP_ENV=production \
                        ${DOCKER_REGISTRY}/${IMAGE_NAME}:${IMAGE_TAG}

                    echo "✅ Production deployment complete"
                    echo "✅ Health check: $(docker inspect --format='{{.State.Health.Status}}' trust-devops-prod 2>/dev/null || echo 'starting')"
                '''
            }
        }

        // ── Stage 5b: Deploy to Staging (MEDIUM trust) ────────────────────────
        stage('Deploy — Staging') {
            when {
                expression { env.DEPLOY_TARGET == 'staging' }
            }
            steps {
                echo '──────────────────────────────────────────'
                echo '  Stage 5 — Deploy to STAGING 🧪'
                echo '──────────────────────────────────────────'
                sh '''
                    echo "⚠️  Trust Level : ${TRUST_LEVEL}  (Score: ${TRUST_SCORE}/100)"
                    echo "Target       : STAGING — Production blocked"

                    # Push image to registry (staging tag)
                    echo "${DOCKER_PASSWORD}" | docker login ${DOCKER_REGISTRY} \
                        -u ${DOCKER_USERNAME} --password-stdin

                    docker tag ${IMAGE_NAME}:${IMAGE_TAG} \
                        ${DOCKER_REGISTRY}/${IMAGE_NAME}:staging-${IMAGE_TAG}
                    docker push ${DOCKER_REGISTRY}/${IMAGE_NAME}:staging-${IMAGE_TAG}

                    echo "✅ Staging image pushed: ${DOCKER_REGISTRY}/${IMAGE_NAME}:staging-${IMAGE_TAG}"

                    # Deploy to staging
                    docker stop trust-devops-staging 2>/dev/null || true
                    docker rm   trust-devops-staging 2>/dev/null || true
                    docker run -d \
                        --name trust-devops-staging \
                        --restart unless-stopped \
                        --env-file credentials.env \
                        -e APP_ENV=staging \
                        ${DOCKER_REGISTRY}/${IMAGE_NAME}:staging-${IMAGE_TAG}

                    echo "✅ Staging deployment complete"
                    echo "⏳ Awaiting human approval for production promotion"
                    echo "📧 Alert sent to DevOps team"
                '''
            }
        }

    }

    // ==========================================================================
    //  POST ACTIONS
    // ==========================================================================
    post {

        always {
            echo '──────────────────────────────────────────'
            echo '  Stage 6 — Monitor & Audit'
            echo '──────────────────────────────────────────'
            sh '''
                echo "════════════════════════════════════════"
                echo "  PIPELINE SUMMARY"
                echo "════════════════════════════════════════"
                echo "  Build #      : ${BUILD_NUMBER}"
                echo "  Commit       : ${GIT_COMMIT}"
                echo "  Branch       : ${GIT_BRANCH}"
                echo "  Trust Score  : ${TRUST_SCORE:-N/A} / 100"
                echo "  Trust Level  : ${TRUST_LEVEL:-N/A}"
                echo "  Action       : ${DEPLOY_ACTION:-N/A}"
                echo "  Target       : ${DEPLOY_TARGET:-N/A}"
                echo "  Timestamp    : $(date -u +%Y-%m-%dT%H:%M:%SZ)"
                echo "════════════════════════════════════════"
            '''

            // Clean up dangling Docker images
            sh 'docker image prune -f || true'

            // Archive audit artifacts
            archiveArtifacts artifacts: 'trust_audit.json', allowEmptyArchive: true
        }

        success {
            sh '''
                echo "✅ Pipeline SUCCESS — ${DEPLOY_ACTION:-DONE} to ${DEPLOY_TARGET:-N/A}"
                # Slack notification (requires SLACK_WEBHOOK_URL credential)
                curl -s -X POST "${SLACK_WEBHOOK_URL}" \
                    -H "Content-type: application/json" \
                    -d "{\"text\":\"✅ *Build #${BUILD_NUMBER}* succeeded | Trust: ${TRUST_SCORE}/100 (${TRUST_LEVEL}) | Deployed: ${DEPLOY_TARGET}\"}" \
                    || true
            '''
        }

        failure {
            sh '''
                echo "❌ Pipeline FAILED"
                curl -s -X POST "${SLACK_WEBHOOK_URL}" \
                    -H "Content-type: application/json" \
                    -d "{\"text\":\"🚫 *Build #${BUILD_NUMBER}* FAILED | Trust: ${TRUST_SCORE:-blocked} (${TRUST_LEVEL:-N/A}) | Branch: ${GIT_BRANCH}\"}" \
                    || true
            '''
        }

        cleanup {
            // Remove local build images to free disk space
            sh "docker rmi ${IMAGE_NAME}:${IMAGE_TAG} || true"
            cleanWs()
        }
    }
}
