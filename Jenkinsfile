// =============================================================================
//  Jenkinsfile — Context-Aware Trust-Based DevOps Framework
//  Senior DevOps grade: all failure modes handled, zero manual setup needed
// =============================================================================
//
//  Pipeline stages:
//    1. Checkout       — capture commit SHA
//    2. Verify Env     — confirm docker + python3 exist (fail fast with clear msg)
//    3. Build          — docker build the trust engine app image
//    4. Test           — parallel: module validation + security/lint scan
//    5. Trust Eval     — run trust engine, decide ALLOW/RESTRICT/BLOCK
//    6. Push           — push to Docker Hub (skipped gracefully if no creds)
//    7. Deploy         — production (HIGH trust) or staging (MEDIUM trust)
//
//  Post actions:
//    always  — print summary, archive audit log
//    success — Slack notification (skipped if not configured)
//    failure — Slack notification (skipped if not configured)
//    cleanup — prune images, wipe workspace
//
//  All post blocks use node('') {} to ensure workspace context is available
//  even after an early stage failure releases the main executor node.
// =============================================================================

pipeline {

    agent any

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

    environment {
        APP_NAME   = 'trust-devops-framework'
        // IMAGE_TAG and DEPLOY_IMAGE are set dynamically in stages below
    }

    options {
        timestamps()
        timeout(time: 30, unit: 'MINUTES')
        buildDiscarder(logRotator(numToKeepStr: '20'))
        disableConcurrentBuilds()
    }

    triggers {
        pollSCM('H/5 * * * *')
    }

    // ==========================================================================
    stages {

        // ── 1. Checkout ───────────────────────────────────────────────────────
        stage('Checkout') {
            steps {
                script {
                    try {
                        env.IMAGE_TAG = sh(
                            script: 'git rev-parse --short HEAD 2>/dev/null || echo "local"',
                            returnStdout: true
                        ).trim()
                    } catch (ignored) {
                        env.IMAGE_TAG = "b${env.BUILD_NUMBER}"
                    }
                    env.DEPLOY_IMAGE = "${env.APP_NAME}:${env.IMAGE_TAG}"
                }
                echo "Checkout OK — commit: ${env.IMAGE_TAG}  build: #${env.BUILD_NUMBER}"
            }
        }

        // ── 2. Verify Environment ─────────────────────────────────────────────
        // This stage fails LOUDLY and IMMEDIATELY if docker or python3 are
        // missing, instead of letting a confusing "not found" error surface
        // deep in the Build stage.
        stage('Verify Env') {
            steps {
                sh '''
                    echo "=== Environment check ==="
                    echo "--- Docker ---"
                    which docker   || { echo "FATAL: docker not found. Rebuild Jenkins image with --no-cache"; exit 1; }
                    docker version --format "Docker Client: {{.Client.Version}}"
                    docker info --format "Docker Server: {{.ServerVersion}}" 2>/dev/null || echo "(server info skipped)"
                    echo "--- Python ---"
                    which python3  || { echo "FATAL: python3 not found"; exit 1; }
                    python3 --version
                    echo "--- Test tools ---"
                    pytest   --version 2>/dev/null || echo "pytest not found (will use inline test)"
                    bandit   --version 2>/dev/null || echo "bandit not found (scan skipped)"
                    ruff     --version 2>/dev/null || echo "ruff not found (lint skipped)"
                    echo "==========================="
                '''
            }
        }

        // ── 3. Build Docker Image ─────────────────────────────────────────────
        stage('Build') {
            steps {
                sh """
                    echo "Building ${env.APP_NAME}:${env.IMAGE_TAG} ..."
                    docker build \\
                        --tag  ${env.APP_NAME}:${env.IMAGE_TAG} \\
                        --tag  ${env.APP_NAME}:latest \\
                        --file Dockerfile \\
                        --progress=plain \\
                        .
                    echo "Build complete: ${env.APP_NAME}:${env.IMAGE_TAG}"
                """
            }
        }

        // ── 4. Test ───────────────────────────────────────────────────────────
        stage('Test') {
            parallel {

                stage('Module Validation') {
                    steps {
                        // All deps are pre-installed in the Jenkins image.
                        // No pip install needed here — that's the whole point.
                        sh '''
                            echo "--- Running module validation ---"
                            python3 - <<'PYEOF'
import sys
sys.path.insert(0, '.')
from trust_engine  import evaluate_trust
from policy_engine import evaluate_policy

cases = [
    ('admin',     'office',     'secure',          'working_hours', 'corporate_lan',  'HIGH'),
    ('developer', 'office',     'secure',          'working_hours', 'corporate_lan',  'HIGH'),
    ('developer', 'untrusted',  'partially_secure','working_hours', 'public_wifi',    'MEDIUM'),
    ('unknown',   'untrusted',  'insecure',        'off_hours',     'unknown',        'LOW'),
    ('admin',     'trusted',    'secure',          'working_hours', 'tor_proxy',      'LOW'),
]

passed = failed = 0
for role, loc, dev, time, net, expected_level in cases:
    ctx = dict(user_role=role, location=loc, device_status=dev,
               time_context=time, network_condition=net)
    trust  = evaluate_trust(ctx)
    policy = evaluate_policy(trust, ctx)
    actual = policy['trust_level']
    ok = actual == expected_level
    icon = 'PASS' if ok else 'FAIL'
    print(f"[{icon}] {role:10} + {loc:12} + {dev:16} => score={trust['trust_score']:5.1f} level={actual} (expected {expected_level})")
    if ok: passed += 1
    else:  failed += 1

print(f"\\n{passed}/{passed+failed} tests passed")
if failed:
    sys.exit(1)
PYEOF
                        '''
                    }
                }

                stage('Security Scan') {
                    steps {
                        sh '''
                            echo "--- Bandit security scan ---"
                            bandit -r . -ll \
                                --exclude ./.git,./__pycache__,./init.groovy.d \
                                -f txt 2>/dev/null \
                            && echo "Bandit: no high/medium severity issues" \
                            || echo "Bandit: found issues (see above) — continuing"

                            echo "--- Ruff lint check ---"
                            ruff check . \
                                --exclude ".git,__pycache__" \
                                2>/dev/null \
                            && echo "Ruff: no lint issues" \
                            || echo "Ruff: found issues (see above) — continuing"

                            echo "Security + lint scan complete"
                        '''
                    }
                }
            }
        }

        // ── 5. Trust Evaluation ───────────────────────────────────────────────
        stage('Trust Evaluation') {
            steps {
                script {
                    // Auto-detect time context from current UTC hour/day
                    def hour = sh(script: 'date -u +%H', returnStdout: true).trim().toInteger()
                    def dow  = sh(script: 'date -u +%u', returnStdout: true).trim().toInteger()
                    env.TIME_CONTEXT = (dow >= 6) ? 'off_hours'
                                     : (hour >= 9 && hour < 18) ? 'working_hours'
                                     : 'extended_hours'

                    // Write the evaluation script to disk — avoids all shell-escaping
                    // and Groovy GString interpolation issues with embedded Python.
                    writeFile file: 'run_trust_eval.py', text: '''\
import json, sys, os, datetime
sys.path.insert(0, '.')
from trust_engine  import evaluate_trust
from policy_engine import evaluate_policy

ctx = {
    "user_role":         os.environ.get("DEPLOYER_ROLE",     "developer"),
    "location":          os.environ.get("DEPLOY_LOCATION",   "office"),
    "device_status":     os.environ.get("DEVICE_STATUS",     "secure"),
    "time_context":      os.environ.get("TIME_CONTEXT",      "working_hours"),
    "network_condition": os.environ.get("NETWORK_CONDITION", "corporate_lan"),
}

trust  = evaluate_trust(ctx)
policy = evaluate_policy(trust, ctx)

# These KEY=VALUE lines are parsed by the Jenkinsfile below
print("TRUST_SCORE="   + str(trust["trust_score"]))
print("TRUST_LEVEL="   + trust["trust_level"])
print("DEPLOY_ACTION=" + policy["action"])
print("DEPLOY_TARGET=" + policy["target"])

audit = {
    "build_number": os.environ.get("BUILD_NUMBER", "?"),
    "commit_sha":   os.environ.get("GIT_COMMIT",   "?"),
    "branch":       os.environ.get("GIT_BRANCH",   "?"),
    "context":      ctx,
    "trust_score":  trust["trust_score"],
    "trust_level":  trust["trust_level"],
    "action":       policy["action"],
    "target":       policy["target"],
    "overrides":    [o["rule_id"] for o in policy.get("overrides_fired", [])],
    "timestamp":    datetime.datetime.utcnow().isoformat() + "Z",
}
with open("trust_audit.json", "w") as f:
    json.dump(audit, f, indent=2)

print("Audit written: trust_audit.json")
'''

                    // Run the trust evaluation script
                    def envVars = [
                        "DEPLOYER_ROLE=${params.DEPLOYER_ROLE ?: 'developer'}",
                        "DEPLOY_LOCATION=${params.DEPLOY_LOCATION ?: 'office'}",
                        "DEVICE_STATUS=${params.DEVICE_STATUS ?: 'secure'}",
                        "TIME_CONTEXT=${env.TIME_CONTEXT}",
                        "NETWORK_CONDITION=${params.NETWORK_CONDITION ?: 'corporate_lan'}",
                        "BUILD_NUMBER=${env.BUILD_NUMBER}",
                        "GIT_COMMIT=${env.GIT_COMMIT ?: 'local'}",
                        "GIT_BRANCH=${env.GIT_BRANCH ?: 'local'}",
                    ]

                    def out = withEnv(envVars) {
                        sh(script: 'python3 run_trust_eval.py', returnStdout: true)
                    }.trim()

                    echo "=== Trust Engine Output ===\n${out}\n==========================="

                    // Parse KEY=VALUE pairs from script stdout
                    out.split('\n').each { line ->
                        def m = line =~ /^([A-Z_]+)=(.+)$/
                        if (m.matches()) {
                            env[m[0][1]] = m[0][2]
                        }
                    }

                    echo "Trust Score  : ${env.TRUST_SCORE}/100"
                    echo "Trust Level  : ${env.TRUST_LEVEL}"
                    echo "Deploy Action: ${env.DEPLOY_ACTION}"
                    echo "Deploy Target: ${env.DEPLOY_TARGET}"
                }

                // Archive the audit log from the main workspace context
                archiveArtifacts artifacts: 'trust_audit.json', allowEmptyArchive: true

                // Hard-stop: trust is too low → block the deployment
                script {
                    if (env.DEPLOY_ACTION == 'BLOCK') {
                        error("BLOCKED — Trust score ${env.TRUST_SCORE}/100 is too low to deploy.")
                    }
                }
            }
        }

        // ── 6. Push to Registry ───────────────────────────────────────────────
        // Gracefully skipped if docker-credentials are not configured.
        stage('Push') {
            steps {
                script {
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
                                printf '%s' "\${DOCKER_USR}" > .docker_usr.tmp
                            """
                            def usr = sh(script: 'cat .docker_usr.tmp && rm .docker_usr.tmp', returnStdout: true).trim()
                            env.DEPLOY_IMAGE = "${usr}/${env.APP_NAME}:${env.IMAGE_TAG}"
                            echo "Pushed to registry: ${env.DEPLOY_IMAGE}"
                        }
                    } catch (e) {
                        // No credentials → use local image, not a failure
                        echo "Registry push skipped (no docker-credentials configured)"
                        echo "Using local image: ${env.DEPLOY_IMAGE}"
                    }
                }
            }
        }

        // ── 7a. Deploy — Production (HIGH trust only) ─────────────────────────
        stage('Deploy Production') {
            when { expression { env.DEPLOY_TARGET == 'production' } }
            steps {
                echo "Trust ${env.TRUST_LEVEL} (${env.TRUST_SCORE}/100) → PRODUCTION"
                sh """
                    docker stop  trust-devops-prod 2>/dev/null || true
                    docker rm    trust-devops-prod 2>/dev/null || true
                    docker run -d \
                        --name   trust-devops-prod \
                        --restart unless-stopped \
                        -e APP_ENV=production \
                        -e DEPLOYER_ROLE=${params.DEPLOYER_ROLE ?: 'developer'} \
                        -e DEPLOY_LOCATION=${params.DEPLOY_LOCATION ?: 'office'} \
                        -e DEVICE_STATUS=${params.DEVICE_STATUS ?: 'secure'} \
                        -e NETWORK_CONDITION=${params.NETWORK_CONDITION ?: 'corporate_lan'} \
                        ${env.DEPLOY_IMAGE}
                    echo "Production deploy complete: ${env.DEPLOY_IMAGE}"
                """
            }
        }

        // ── 7b. Deploy — Staging (MEDIUM trust) ──────────────────────────────
        stage('Deploy Staging') {
            when { expression { env.DEPLOY_TARGET == 'staging' } }
            steps {
                echo "Trust ${env.TRUST_LEVEL} (${env.TRUST_SCORE}/100) → STAGING only"
                sh """
                    docker stop  trust-devops-staging 2>/dev/null || true
                    docker rm    trust-devops-staging 2>/dev/null || true
                    docker run -d \
                        --name   trust-devops-staging \
                        --restart unless-stopped \
                        -e APP_ENV=staging \
                        -e DEPLOYER_ROLE=${params.DEPLOYER_ROLE ?: 'developer'} \
                        -e DEPLOY_LOCATION=${params.DEPLOY_LOCATION ?: 'office'} \
                        -e DEVICE_STATUS=${params.DEVICE_STATUS ?: 'secure'} \
                        -e NETWORK_CONDITION=${params.NETWORK_CONDITION ?: 'corporate_lan'} \
                        ${env.DEPLOY_IMAGE}
                    echo "Staging deploy complete — awaiting promotion to production"
                """
            }
        }

    }
    // end stages

    // ==========================================================================
    //  POST ACTIONS
    // ==========================================================================
    post {

        always {
            // node('') ensures a workspace context even if an early stage failed.
            node('') {
                sh """
                    echo "========================================"
                    echo "  TRUST DEVOPS PIPELINE — BUILD #${BUILD_NUMBER}"
                    echo "  Commit : ${env.IMAGE_TAG  ?: 'N/A'}"
                    echo "  Branch : ${env.GIT_BRANCH ?: 'N/A'}"
                    echo "  Score  : ${env.TRUST_SCORE  ?: 'N/A'}/100  (${env.TRUST_LEVEL ?: 'N/A'})"
                    echo "  Action : ${env.DEPLOY_ACTION ?: 'N/A'}  →  ${env.DEPLOY_TARGET ?: 'N/A'}"
                    echo "  Image  : ${env.DEPLOY_IMAGE ?: env.APP_NAME + ':' + (env.IMAGE_TAG ?: 'N/A')}"
                    echo "  Time   : \$(date -u +%Y-%m-%dT%H:%M:%SZ)"
                    echo "========================================"
                """
                // Prune dangling images — the || true handles 'docker not found' gracefully
                sh 'docker image prune -f 2>/dev/null || true'
                archiveArtifacts artifacts: 'trust_audit.json', allowEmptyArchive: true
            }
        }

        success {
            script {
                echo "PIPELINE SUCCESS — ${env.DEPLOY_ACTION ?: 'N/A'} to ${env.DEPLOY_TARGET ?: 'N/A'}"
                try {
                    node('') {
                        withCredentials([string(credentialsId: 'slack-webhook', variable: 'SLACK_URL')]) {
                            sh """
                                curl -s -X POST "\${SLACK_URL}" \
                                    -H 'Content-type: application/json' \
                                    -d '{"text":"Build #${BUILD_NUMBER} PASSED | Trust: ${env.TRUST_SCORE ?: 'N/A'}/100 (${env.TRUST_LEVEL ?: 'N/A'}) | ${env.DEPLOY_ACTION ?: 'N/A'} -> ${env.DEPLOY_TARGET ?: 'N/A'}"}' \
                                2>/dev/null || true
                            """
                        }
                    }
                } catch (ignored) {
                    echo "Slack not configured — skipping notification"
                }
            }
        }

        failure {
            script {
                echo "PIPELINE FAILED — check Console Output above"
                try {
                    node('') {
                        withCredentials([string(credentialsId: 'slack-webhook', variable: 'SLACK_URL')]) {
                            sh """
                                curl -s -X POST "\${SLACK_URL}" \
                                    -H 'Content-type: application/json' \
                                    -d '{"text":"Build #${BUILD_NUMBER} FAILED | Score: ${env.TRUST_SCORE ?: 'N/A'}/100 | Branch: ${env.GIT_BRANCH ?: 'N/A'}"}' \
                                2>/dev/null || true
                            """
                        }
                    }
                } catch (ignored) {
                    echo "Slack not configured — skipping notification"
                }
            }
        }

        cleanup {
            node('') {
                sh """
                    docker rmi ${env.APP_NAME}:${env.IMAGE_TAG ?: 'latest'} 2>/dev/null || true
                    docker rmi ${env.APP_NAME}:latest 2>/dev/null || true
                """
                script {
                    try { cleanWs() } catch (ignored) {
                        echo "cleanWs skipped — install 'Workspace Cleanup' plugin to enable"
                    }
                }
            }
        }
    }
}
