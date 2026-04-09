// =============================================================================
//  Jenkinsfile — Context-Aware Trust-Based DevOps Framework
//  Clean, fully error-proof declarative pipeline for local + CI use
// =============================================================================

pipeline {

    agent any

    // ── Build parameters ──────────────────────────────────────────────────────
    parameters {
        choice(name: 'DEPLOYER_ROLE',
               choices: ['developer', 'admin', 'tester', 'guest', 'unknown'],
               description: 'Who is triggering this deployment?')
        choice(name: 'DEPLOY_LOCATION',
               choices: ['office', 'home', 'trusted', 'untrusted', 'blacklisted'],
               description: 'Where is the deployer located?')
        choice(name: 'DEVICE_STATUS',
               choices: ['secure', 'partially_secure', 'insecure', 'compromised'],
               description: 'Device security status')
        choice(name: 'NETWORK_CONDITION',
               choices: ['corporate_lan', 'corporate_vpn', 'home_network', 'public_wifi', 'unknown', 'tor_proxy'],
               description: 'Current network condition')
    }

    // ── Environment ──────────────────────────────────────────────────────────
    environment {
        APP_NAME = 'trust-devops-framework'
    }

    options {
        timestamps()
        timeout(time: 30, unit: 'MINUTES')
        buildDiscarder(logRotator(numToKeepStr: '20'))
        disableConcurrentBuilds()
    }

    // ── SCM polling fallback (webhook-less environments) ─────────────────────
    triggers {
        pollSCM('H/5 * * * *')
    }

    // ==========================================================================
    //  STAGES
    // ==========================================================================
    stages {

        // ── Stage 1: Checkout ─────────────────────────────────────────────────
        stage('Checkout') {
            steps {
                script {
                    // checkout scm is handled automatically by Declarative pipeline
                    // (the "Declarative: Checkout SCM" implicit stage).
                    // Here we just capture the commit SHA for tagging.
                    try {
                        env.IMAGE_TAG = sh(
                            script: 'git rev-parse --short HEAD 2>/dev/null || echo "local"',
                            returnStdout: true
                        ).trim()
                    } catch (e) {
                        env.IMAGE_TAG = "local-${env.BUILD_NUMBER}"
                    }
                }
                echo "✅ Checkout complete — Commit: ${env.IMAGE_TAG} | Build: #${env.BUILD_NUMBER}"
            }
        }

        // ── Stage 2: Build Docker Image ───────────────────────────────────────
        stage('Build') {
            steps {
                sh """
                    docker build \\
                        --tag ${env.APP_NAME}:${env.IMAGE_TAG} \\
                        --tag ${env.APP_NAME}:latest \\
                        --file Dockerfile \\
                        .
                    echo "✅ Built: ${env.APP_NAME}:${env.IMAGE_TAG}"
                """
            }
        }

        // ── Stage 3: Test ─────────────────────────────────────────────────────
        stage('Test') {
            parallel {

                stage('Module Validation') {
                    steps {
                        sh '''
                            pip3 install -r requirements.txt -q --break-system-packages 2>/dev/null || \
                            pip3 install -r requirements.txt -q || true

                            python3 -c "
import sys
sys.path.insert(0, '.')
from trust_engine import evaluate_trust
from policy_engine import evaluate_policy
ctx = {
    'user_role': 'admin', 'location': 'office',
    'device_status': 'secure', 'time_context': 'working_hours',
    'network_condition': 'corporate_lan'
}
r = evaluate_trust(ctx)
d = evaluate_policy(r, ctx)
assert r['trust_score'] > 0, 'Trust score must be > 0'
assert d['action'] in ['ALLOW','RESTRICT','BLOCK'], 'Invalid action'
print('Module validation PASSED')
print('Score:', r['trust_score'], '| Level:', r['trust_level'], '| Action:', d['action'])
"
                        '''
                    }
                }

                stage('Security Scan') {
                    steps {
                        sh '''
                            pip3 install bandit ruff -q --break-system-packages 2>/dev/null || \
                            pip3 install bandit ruff -q || true
                            echo "--- Bandit security scan ---"
                            bandit -r . -ll --exclude ./.git,./__pycache__ 2>/dev/null || true
                            echo "--- Ruff linting ---"
                            ruff check . 2>/dev/null || true
                            echo "✅ Security + lint scan complete"
                        '''
                    }
                }
            }
        }

        // ── Stage 4: Trust Evaluation (CORE) ──────────────────────────────────
        stage('Trust Evaluation') {
            steps {
                script {
                    // Auto-detect time context from UTC clock
                    def hour = sh(script: 'date -u +%H', returnStdout: true).trim().toInteger()
                    def dow  = sh(script: 'date -u +%u', returnStdout: true).trim().toInteger()
                    env.TIME_CONTEXT = (dow >= 6) ? 'off_hours'
                                     : (hour >= 9 && hour < 18) ? 'working_hours'
                                     : 'extended_hours'
                    echo "Time context: ${env.TIME_CONTEXT}"

                    // Write the evaluation script to a temp file (avoids shell escaping issues)
                    writeFile file: 'run_trust_eval.py', text: """
import json, sys, os, datetime
sys.path.insert(0, '.')
from trust_engine import evaluate_trust
from policy_engine import evaluate_policy

ctx = {
    'user_role':         os.environ.get('DEPLOYER_ROLE',     'developer'),
    'location':          os.environ.get('DEPLOY_LOCATION',   'office'),
    'device_status':     os.environ.get('DEVICE_STATUS',     'secure'),
    'time_context':      os.environ.get('TIME_CONTEXT',      'working_hours'),
    'network_condition': os.environ.get('NETWORK_CONDITION', 'corporate_lan'),
}

trust  = evaluate_trust(ctx)
policy = evaluate_policy(trust, ctx)

print('TRUST_SCORE='   + str(trust['trust_score']))
print('TRUST_LEVEL='   + trust['trust_level'])
print('DEPLOY_ACTION=' + policy['action'])
print('DEPLOY_TARGET=' + policy['target'])

audit = {
    'build_number': os.environ.get('BUILD_NUMBER', '?'),
    'commit_sha':   os.environ.get('GIT_COMMIT', '?'),
    'branch':       os.environ.get('GIT_BRANCH', '?'),
    'context':      ctx,
    'trust_score':  trust['trust_score'],
    'trust_level':  trust['trust_level'],
    'action':       policy['action'],
    'target':       policy['target'],
    'overrides':    [o['rule_id'] for o in policy.get('overrides_fired', [])],
    'timestamp':    datetime.datetime.utcnow().isoformat() + 'Z',
}
with open('trust_audit.json', 'w') as f:
    json.dump(audit, f, indent=2)
print('Audit log written.')
"""
                    def out = sh(
                        script: """
                            DEPLOYER_ROLE=${params.DEPLOYER_ROLE ?: 'developer'} \\
                            DEPLOY_LOCATION=${params.DEPLOY_LOCATION ?: 'office'} \\
                            DEVICE_STATUS=${params.DEVICE_STATUS ?: 'secure'} \\
                            TIME_CONTEXT=${env.TIME_CONTEXT} \\
                            NETWORK_CONDITION=${params.NETWORK_CONDITION ?: 'corporate_lan'} \\
                            BUILD_NUMBER=${env.BUILD_NUMBER} \\
                            GIT_COMMIT=${env.GIT_COMMIT ?: 'local'} \\
                            GIT_BRANCH=${env.GIT_BRANCH ?: 'local'} \\
                            python3 run_trust_eval.py
                        """,
                        returnStdout: true
                    ).trim()

                    echo "=== Trust Engine Output ===\n${out}\n==========================="

                    // Parse key=value pairs from script output
                    out.split('\n').each { line ->
                        if (line.contains('=') && !line.startsWith('#')) {
                            def parts = line.split('=', 2)
                            if (parts.length == 2) {
                                env[parts[0].trim()] = parts[1].trim()
                            }
                        }
                    }

                    echo "Trust Score  : ${env.TRUST_SCORE}/100"
                    echo "Trust Level  : ${env.TRUST_LEVEL}"
                    echo "Deploy Action: ${env.DEPLOY_ACTION}"
                    echo "Deploy Target: ${env.DEPLOY_TARGET}"

                    // Hard-stop if BLOCKED
                    if (env.DEPLOY_ACTION == 'BLOCK') {
                        archiveArtifacts artifacts: 'trust_audit.json', allowEmptyArchive: true
                        error("🚫 BLOCKED — Trust score ${env.TRUST_SCORE}/100 is too low.")
                    }
                }

                archiveArtifacts artifacts: 'trust_audit.json', allowEmptyArchive: true
            }
        }

        // ── Stage 5: Push to Docker Registry ─────────────────────────────────
        stage('Push to Registry') {
            steps {
                script {
                    // Default: use local image name for deploy (no registry prefix)
                    env.DEPLOY_IMAGE = "${env.APP_NAME}:${env.IMAGE_TAG}"

                    try {
                        withCredentials([usernamePassword(
                            credentialsId: 'docker-credentials',
                            usernameVariable: 'DOCKER_USR',
                            passwordVariable: 'DOCKER_PSW'
                        )]) {
                            sh """
                                echo "\${DOCKER_PSW}" | docker login -u "\${DOCKER_USR}" --password-stdin
                                docker tag ${env.APP_NAME}:${env.IMAGE_TAG} \${DOCKER_USR}/${env.APP_NAME}:${env.IMAGE_TAG}
                                docker tag ${env.APP_NAME}:${env.IMAGE_TAG} \${DOCKER_USR}/${env.APP_NAME}:latest
                                docker push \${DOCKER_USR}/${env.APP_NAME}:${env.IMAGE_TAG}
                                docker push \${DOCKER_USR}/${env.APP_NAME}:latest
                                echo "✅ Pushed: \${DOCKER_USR}/${env.APP_NAME}:${env.IMAGE_TAG}"
                                printf '%s' "\${DOCKER_USR}" > .docker_usr.txt
                            """
                            // If push succeeded, use the registry image for deploy
                            def usr = sh(script: 'cat .docker_usr.txt', returnStdout: true).trim()
                            env.DEPLOY_IMAGE = "${usr}/${env.APP_NAME}:${env.IMAGE_TAG}"
                        }
                    } catch (e) {
                        echo "⚠️  Registry push skipped: ${e.message}"
                        echo "    Add 'docker-credentials' in Jenkins → Manage Credentials to enable."
                        // Keep DEPLOY_IMAGE as local image (set above)
                    }
                    echo "Deploy image: ${env.DEPLOY_IMAGE}"
                }
            }
        }

        // ── Stage 6a: Deploy — Production (HIGH trust) ───────────────────────
        stage('Deploy — Production') {
            when { expression { env.DEPLOY_TARGET == 'production' } }
            steps {
                echo "✅ Trust: ${env.TRUST_LEVEL} (${env.TRUST_SCORE}/100) → Deploying to PRODUCTION"
                sh """
                    docker stop trust-devops-prod 2>/dev/null || true
                    docker rm   trust-devops-prod 2>/dev/null || true
                    docker run -d \\
                        --name trust-devops-prod \\
                        --restart unless-stopped \\
                        -e APP_ENV=production \\
                        -e DEPLOYER_ROLE=${params.DEPLOYER_ROLE ?: 'developer'} \\
                        -e DEPLOY_LOCATION=${params.DEPLOY_LOCATION ?: 'office'} \\
                        -e DEVICE_STATUS=${params.DEVICE_STATUS ?: 'secure'} \\
                        -e NETWORK_CONDITION=${params.NETWORK_CONDITION ?: 'corporate_lan'} \\
                        ${env.DEPLOY_IMAGE}
                    echo "✅ Production deployment complete"
                """
            }
        }

        // ── Stage 6b: Deploy — Staging (MEDIUM trust) ────────────────────────
        stage('Deploy — Staging') {
            when { expression { env.DEPLOY_TARGET == 'staging' } }
            steps {
                echo "⚠️  Trust: ${env.TRUST_LEVEL} (${env.TRUST_SCORE}/100) → Deploying to STAGING only"
                sh """
                    docker stop trust-devops-staging 2>/dev/null || true
                    docker rm   trust-devops-staging 2>/dev/null || true
                    docker run -d \\
                        --name trust-devops-staging \\
                        --restart unless-stopped \\
                        -e APP_ENV=staging \\
                        -e DEPLOYER_ROLE=${params.DEPLOYER_ROLE ?: 'developer'} \\
                        -e DEPLOY_LOCATION=${params.DEPLOY_LOCATION ?: 'office'} \\
                        -e DEVICE_STATUS=${params.DEVICE_STATUS ?: 'secure'} \\
                        -e NETWORK_CONDITION=${params.NETWORK_CONDITION ?: 'corporate_lan'} \\
                        ${env.DEPLOY_IMAGE}
                    echo "⚠️  Staging deployment complete — awaiting manual promotion to production"
                """
            }
        }

    }

    // ==========================================================================
    //  POST ACTIONS
    //  All sh / archiveArtifacts steps are wrapped in node('') {} so they
    //  always have a workspace context — even when an earlier stage failed and
    //  released the node before post{} ran.
    // ==========================================================================
    post {

        always {
            node('') {
                sh """
                    echo "========================================"
                    echo "  PIPELINE SUMMARY  Build #${BUILD_NUMBER}"
                    echo "  Commit     : ${env.IMAGE_TAG ?: 'N/A'}"
                    echo "  Branch     : ${env.GIT_BRANCH ?: 'N/A'}"
                    echo "  Trust Score: ${env.TRUST_SCORE ?: 'N/A'}/100"
                    echo "  Trust Level: ${env.TRUST_LEVEL ?: 'N/A'}"
                    echo "  Action     : ${env.DEPLOY_ACTION ?: 'N/A'}"
                    echo "  Target     : ${env.DEPLOY_TARGET ?: 'N/A'}"
                    echo "  Timestamp  : \$(date -u +%Y-%m-%dT%H:%M:%SZ)"
                    echo "========================================"
                """
                sh 'docker image prune -f 2>/dev/null || true'
                archiveArtifacts artifacts: 'trust_audit.json', allowEmptyArchive: true
            }
        }

        success {
            script {
                echo "✅ Pipeline SUCCESS — ${env.DEPLOY_ACTION ?: 'N/A'} → ${env.DEPLOY_TARGET ?: 'N/A'}"
                try {
                    node('') {
                        withCredentials([string(credentialsId: 'slack-webhook', variable: 'SLACK_URL')]) {
                            sh """
                                curl -s -X POST "\${SLACK_URL}" \\
                                    -H 'Content-type: application/json' \\
                                    -d '{"text":"✅ Build #${BUILD_NUMBER} SUCCESS | Trust: ${env.TRUST_SCORE ?: 'N/A'}/100 (${env.TRUST_LEVEL ?: 'N/A'}) | Deployed: ${env.DEPLOY_TARGET ?: 'N/A'}"}' \\
                                    || true
                            """
                        }
                    }
                } catch (e) {
                    echo "Slack not configured — skipping"
                }
            }
        }

        failure {
            script {
                echo "❌ Pipeline FAILED — check Console Output and trust_audit.json"
                try {
                    node('') {
                        withCredentials([string(credentialsId: 'slack-webhook', variable: 'SLACK_URL')]) {
                            sh """
                                curl -s -X POST "\${SLACK_URL}" \\
                                    -H 'Content-type: application/json' \\
                                    -d '{"text":"❌ Build #${BUILD_NUMBER} FAILED | Branch: ${env.GIT_BRANCH ?: 'N/A'} | Trust: ${env.TRUST_SCORE ?: 'BLOCKED'}"}' \\
                                    || true
                            """
                        }
                    }
                } catch (e) {
                    echo "Slack not configured — skipping"
                }
            }
        }

        cleanup {
            node('') {
                sh "docker rmi trust-devops-framework:${env.IMAGE_TAG ?: 'latest'} trust-devops-framework:latest 2>/dev/null || true"
                script {
                    try { cleanWs() } catch (e) {
                        echo "cleanWs() skipped (install 'Workspace Cleanup' plugin to enable)"
                    }
                }
            }
        }
    }
}
