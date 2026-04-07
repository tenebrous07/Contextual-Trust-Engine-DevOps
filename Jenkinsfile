// =============================================================================
//  Jenkinsfile  —  Declarative Pipeline
//  Project: Context-Aware Trust-Based DevOps Framework
// =============================================================================
//  Prerequisites (Jenkins Credentials Store):
//    1. ID: "docker-credentials"  → Type: Username with Password
//       (your Docker Hub username + password/token)
//    2. ID: "slack-webhook"       → Type: Secret text  [OPTIONAL]
//       (Slack incoming webhook URL)
//
//  No other credentials needed — GitHub auth is handled by the SCM config.
//
//  Stages:
//    1. Checkout         — Pull code from GitHub
//    2. Build            — Build Docker image
//    3. Test             — Validate modules + security scan (parallel)
//    4. Trust Evaluation — Run trust_engine + policy_engine (CORE)
//    5. Push to Registry — Push image to Docker Hub (if not BLOCKED)
//    6. Deploy           — Conditional: production / staging / blocked
//    7. Monitor & Audit  — Summary + cleanup
// =============================================================================

pipeline {

    agent any

    // ── Build parameters — choose trust context per run ───────────────────────
    parameters {
        choice(
            name: 'DEPLOYER_ROLE',
            choices: ['developer', 'admin', 'tester', 'guest', 'unknown'],
            description: 'Who is triggering this deployment?'
        )
        choice(
            name: 'DEPLOY_LOCATION',
            choices: ['office', 'home', 'trusted', 'untrusted', 'blacklisted'],
            description: 'Where is the deployer located?'
        )
        choice(
            name: 'DEVICE_STATUS',
            choices: ['secure', 'partially_secure', 'insecure', 'compromised'],
            description: 'Device security status'
        )
        choice(
            name: 'NETWORK_CONDITION',
            choices: ['corporate_lan', 'corporate_vpn', 'home_network', 'public_wifi', 'unknown', 'tor_proxy'],
            description: 'Current network condition'
        )
    }

    // ── Trigger: poll GitHub every 5 minutes as webhook fallback ──────────────
    triggers {
        pollSCM('H/5 * * * *')
    }

    // ── Non-secret environment variables ──────────────────────────────────────
    environment {
        APP_NAME = 'trust-devops-framework'
        // Credentials — ONE Username/Password credential covers both docker vars
        // This auto-creates DOCKER_CREDS_USR and DOCKER_CREDS_PSW
        DOCKER_CREDS = credentials('docker-credentials')
    }

    options {
        timestamps()
        timeout(time: 30, unit: 'MINUTES')
        buildDiscarder(logRotator(numToKeepStr: '20'))
        disableConcurrentBuilds()
    }

    // ==========================================================================
    //  STAGES
    // ==========================================================================
    stages {

        // ── Stage 1: Checkout ─────────────────────────────────────────────────
        stage('Checkout') {
            steps {
                checkout scm
                script {
                    // FIX: get short SHA via git command, not env.GIT_COMMIT?.take()
                    env.IMAGE_TAG = sh(
                        script: 'git rev-parse --short HEAD',
                        returnStdout: true
                    ).trim()
                }
                echo "Branch : ${env.GIT_BRANCH}"
                echo "Commit : ${env.IMAGE_TAG}"
                echo "Build  : #${env.BUILD_NUMBER}"
            }
        }

        // ── Stage 2: Build Docker Image ───────────────────────────────────────
        stage('Build') {
            steps {
                sh """
                    docker build \\
                        --tag ${APP_NAME}:${env.IMAGE_TAG} \\
                        --tag ${APP_NAME}:latest \\
                        --file Dockerfile \\
                        .
                    echo "Built: ${APP_NAME}:${env.IMAGE_TAG}"
                """
            }
        }

        // ── Stage 3: Test (parallel) ──────────────────────────────────────────
        stage('Test') {
            parallel {

                stage('Module Validation') {
                    steps {
                        // FIX: run Python directly on the agent (python3 installed in jenkins.Dockerfile)
                        // instead of trying to run docker with complex escaping
                        sh '''
                            pip3 install -r requirements.txt -q
                            python3 -c "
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
                            pip3 install bandit==1.9.4 ruff==0.15.9 -q
                            echo "--- Bandit security scan ---"
                            bandit -r . -ll --exclude ./.git,./__pycache__,./tests || true
                            echo "--- Ruff linting ---"
                            ruff check . --exclude .git,__pycache__ || true
                            echo "Security + lint scan complete"
                        '''
                    }
                }

            }
        }

        // ── Stage 4: Trust Evaluation (CORE) ──────────────────────────────────
        stage('Trust Evaluation') {
            steps {
                script {
                    // Auto-detect time context from system clock
                    def hour = sh(script: 'date -u +%H', returnStdout: true).trim().toInteger()
                    def dow  = sh(script: 'date -u +%u', returnStdout: true).trim().toInteger()
                    if (dow >= 6) {
                        env.TIME_CONTEXT = 'off_hours'
                    } else if (hour >= 9 && hour < 18) {
                        env.TIME_CONTEXT = 'working_hours'
                    } else {
                        env.TIME_CONTEXT = 'extended_hours'
                    }
                    echo "Time context: ${env.TIME_CONTEXT}"

                    // FIX: write Python to a file to avoid heredoc/escaping issues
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

# Print key=value pairs — Jenkins will parse these
print('TRUST_SCORE='  + str(trust['trust_score']))
print('TRUST_LEVEL='  + trust['trust_level'])
print('DEPLOY_ACTION='+ policy['action'])
print('DEPLOY_TARGET='+ policy['target'])

# Write audit log directly to workspace (FIX: no Docker tmp copy needed)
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

print('Audit log written to trust_audit.json')
"""

                    // Run the trust evaluation script, capture stdout
                    def trustOutput = sh(
                        script: """
                            DEPLOYER_ROLE=${params.DEPLOYER_ROLE ?: 'developer'} \\
                            DEPLOY_LOCATION=${params.DEPLOY_LOCATION ?: 'office'} \\
                            DEVICE_STATUS=${params.DEVICE_STATUS ?: 'secure'} \\
                            TIME_CONTEXT=${env.TIME_CONTEXT} \\
                            NETWORK_CONDITION=${params.NETWORK_CONDITION ?: 'corporate_lan'} \\
                            BUILD_NUMBER=${env.BUILD_NUMBER} \\
                            GIT_COMMIT=${env.GIT_COMMIT ?: 'unknown'} \\
                            GIT_BRANCH=${env.GIT_BRANCH ?: 'unknown'} \\
                            python3 run_trust_eval.py
                        """,
                        returnStdout: true
                    ).trim()

                    echo "=== Trust Engine Output ==="
                    echo trustOutput
                    echo "==========================="

                    // Parse key=value lines into env vars
                    trustOutput.split('\n').each { line ->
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

                    // Fail the pipeline immediately if BLOCKED
                    if (env.DEPLOY_ACTION == 'BLOCK') {
                        archiveArtifacts artifacts: 'trust_audit.json', allowEmptyArchive: true
                        error("BLOCKED — Trust score ${env.TRUST_SCORE}/100 is too low for deployment.")
                    }
                }

                // Archive audit log (available in Jenkins build artifacts)
                archiveArtifacts artifacts: 'trust_audit.json', allowEmptyArchive: true
            }
        }

        // ── Stage 5: Push to Docker Registry ─────────────────────────────────
        stage('Push to Registry') {
            steps {
                sh """
                    # FIX: use DOCKER_CREDS_USR and DOCKER_CREDS_PSW (auto-created by credentials())
                    echo "${DOCKER_CREDS_PSW}" | docker login -u "${DOCKER_CREDS_USR}" --password-stdin

                    docker tag ${APP_NAME}:${env.IMAGE_TAG} ${DOCKER_CREDS_USR}/${APP_NAME}:${env.IMAGE_TAG}
                    docker tag ${APP_NAME}:${env.IMAGE_TAG} ${DOCKER_CREDS_USR}/${APP_NAME}:latest
                    docker push ${DOCKER_CREDS_USR}/${APP_NAME}:${env.IMAGE_TAG}
                    docker push ${DOCKER_CREDS_USR}/${APP_NAME}:latest

                    echo "Pushed: ${DOCKER_CREDS_USR}/${APP_NAME}:${env.IMAGE_TAG}"
                """
            }
        }

        // ── Stage 6a: Deploy to Production (trust = HIGH) ─────────────────────
        stage('Deploy — Production') {
            when {
                expression { env.DEPLOY_TARGET == 'production' }
            }
            steps {
                echo "Trust: ${env.TRUST_LEVEL} (${env.TRUST_SCORE}/100) → Deploying to PRODUCTION"
                sh """
                    docker stop trust-devops-prod 2>/dev/null || true
                    docker rm   trust-devops-prod 2>/dev/null || true

                    # FIX: pass env vars directly — no --env-file with placeholder values
                    docker run -d \\
                        --name trust-devops-prod \\
                        --restart unless-stopped \\
                        -e APP_ENV=production \\
                        -e DEPLOYER_ROLE=${params.DEPLOYER_ROLE ?: 'developer'} \\
                        -e DEPLOY_LOCATION=${params.DEPLOY_LOCATION ?: 'office'} \\
                        -e DEVICE_STATUS=${params.DEVICE_STATUS ?: 'secure'} \\
                        -e NETWORK_CONDITION=${params.NETWORK_CONDITION ?: 'corporate_lan'} \\
                        ${DOCKER_CREDS_USR}/${APP_NAME}:${env.IMAGE_TAG}

                    echo "Production deployment complete"
                """
            }
        }

        // ── Stage 6b: Deploy to Staging (trust = MEDIUM) ──────────────────────
        stage('Deploy — Staging') {
            when {
                expression { env.DEPLOY_TARGET == 'staging' }
            }
            steps {
                echo "Trust: ${env.TRUST_LEVEL} (${env.TRUST_SCORE}/100) → Deploying to STAGING only"
                sh """
                    docker tag ${APP_NAME}:${env.IMAGE_TAG} ${DOCKER_CREDS_USR}/${APP_NAME}:staging-${env.IMAGE_TAG}
                    docker push ${DOCKER_CREDS_USR}/${APP_NAME}:staging-${env.IMAGE_TAG}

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
                        ${DOCKER_CREDS_USR}/${APP_NAME}:staging-${env.IMAGE_TAG}

                    echo "Staging deployment complete — awaiting manual approval for production"
                """
            }
        }

    }

    // ==========================================================================
    //  POST ACTIONS
    // ==========================================================================
    post {

        always {
            sh """
                echo "================================================"
                echo "  PIPELINE SUMMARY — Build #${BUILD_NUMBER}"
                echo "  Commit     : ${env.IMAGE_TAG}"
                echo "  Branch     : ${env.GIT_BRANCH}"
                echo "  Trust Score: ${env.TRUST_SCORE ?: 'N/A'}/100"
                echo "  Trust Level: ${env.TRUST_LEVEL ?: 'N/A'}"
                echo "  Action     : ${env.DEPLOY_ACTION ?: 'N/A'}"
                echo "  Target     : ${env.DEPLOY_TARGET ?: 'N/A'}"
                echo "  Timestamp  : \$(date -u +%Y-%m-%dT%H:%M:%SZ)"
                echo "================================================"
            """
            sh 'docker image prune -f || true'
            archiveArtifacts artifacts: 'trust_audit.json', allowEmptyArchive: true
        }

        success {
            echo "Pipeline SUCCESS — ${env.DEPLOY_ACTION} to ${env.DEPLOY_TARGET}"
            // Optional Slack — only fires if credential exists
            script {
                try {
                    withCredentials([string(credentialsId: 'slack-webhook', variable: 'SLACK_URL')]) {
                        sh """
                            curl -s -X POST "\${SLACK_URL}" \\
                                -H 'Content-type: application/json' \\
                                -d '{"text":"Build #${BUILD_NUMBER} succeeded | Trust: ${env.TRUST_SCORE}/100 (${env.TRUST_LEVEL}) | Deployed: ${env.DEPLOY_TARGET}"}' \\
                                || true
                        """
                    }
                } catch (e) {
                    echo "Slack not configured — skipping notification"
                }
            }
        }

        failure {
            echo "Pipeline FAILED — check trust_audit.json for details"
            script {
                try {
                    withCredentials([string(credentialsId: 'slack-webhook', variable: 'SLACK_URL')]) {
                        sh """
                            curl -s -X POST "\${SLACK_URL}" \\
                                -H 'Content-type: application/json' \\
                                -d '{"text":"Build #${BUILD_NUMBER} FAILED | Trust: ${env.TRUST_SCORE ?: 'BLOCKED'} | Branch: ${env.GIT_BRANCH}"}' \\
                                || true
                        """
                    }
                } catch (e) {
                    echo "Slack not configured — skipping notification"
                }
            }
        }

        cleanup {
            sh "docker rmi ${APP_NAME}:${env.IMAGE_TAG} ${APP_NAME}:latest || true"
            cleanWs()
        }
    }
}
