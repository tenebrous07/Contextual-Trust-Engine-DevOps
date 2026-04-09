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
        // FIX: DOCKER_CREDS was moved OUT of the top-level environment{} block.
        // Having credentials('docker-credentials') here caused the ENTIRE pipeline
        // to fail at startup if the credential didn't exist in Jenkins — even
        // before Stage 1 ran. It is now bound inside the Push stage via
        // withCredentials() so only that stage fails if the cred is missing.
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
        // FIX: checkout scm requires the Jenkins job to have SCM configured.
        // If you created the job as "Pipeline script" (inline), you MUST either:
        //   (a) Switch to "Pipeline script from SCM" and point to your Git repo, OR
        //   (b) In the job config, add a Git SCM pointing to:
        //         file:///path/to/your/DevOPs  (for local dev)
        //         https://github.com/your-org/your-repo.git  (for GitHub)
        // The try/catch below lets the pipeline continue in local dev mode if
        // files are already present in the workspace (e.g. copied manually).
        stage('Checkout') {
            steps {
                script {
                    try {
                        checkout scm
                        echo "SCM checkout succeeded"
                    } catch (e) {
                        echo "WARNING: checkout scm failed (${e.message}). " +
                             "Configure SCM in job settings to fix this. " +
                             "Continuing with files already in workspace..."
                    }
                    try {
                        env.IMAGE_TAG = sh(
                            script: 'git rev-parse --short HEAD 2>/dev/null || echo "local-build"',
                            returnStdout: true
                        ).trim()
                    } catch (e) {
                        env.IMAGE_TAG = "local-build"
                    }
                }
                echo "Branch : ${env.GIT_BRANCH ?: 'local'}"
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
                        // FIX: added --break-system-packages to pip3 install.
                        // Modern Debian/Ubuntu (Python 3.12+, PEP 668) blocks pip
                        // from writing to the system Python without this flag.
                        // The ENV PIP_BREAK_SYSTEM_PACKAGES=1 in jenkins.Dockerfile
                        // covers this globally, but the flag here is a safety net.
                        sh '''
                            pip3 install -r requirements.txt -q --break-system-packages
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
                        // FIX: added --break-system-packages for same PEP 668 reason
                        sh '''
                            pip3 install bandit ruff -q --break-system-packages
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
        // FIX: credentials binding moved here from the top-level environment{}
        // block. This way the pipeline doesn't crash at startup if the
        // 'docker-credentials' credential is missing — only this stage fails.
        // To enable: add a "Username with Password" credential in Jenkins with
        // ID = "docker-credentials" (your Docker Hub username + token).
        stage('Push to Registry') {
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
                                docker tag ${APP_NAME}:${env.IMAGE_TAG} \${DOCKER_USR}/${APP_NAME}:${env.IMAGE_TAG}
                                docker tag ${APP_NAME}:${env.IMAGE_TAG} \${DOCKER_USR}/${APP_NAME}:latest
                                docker push \${DOCKER_USR}/${APP_NAME}:${env.IMAGE_TAG}
                                docker push \${DOCKER_USR}/${APP_NAME}:latest
                                echo "Pushed: \${DOCKER_USR}/${APP_NAME}:${env.IMAGE_TAG}"
                                echo "\${DOCKER_USR}" > .docker_usr.txt
                            """
                            env.DOCKER_CREDS_USR = sh(script: 'cat .docker_usr.txt', returnStdout: true).trim()
                        }
                    } catch (e) {
                        echo "WARNING: Push to registry skipped — ${e.message}"
                        echo "To enable: add 'docker-credentials' in Jenkins → Manage Credentials"
                        env.DOCKER_CREDS_USR = APP_NAME
                    }
                }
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

                    docker run -d \\
                        --name trust-devops-prod \\
                        --restart unless-stopped \\
                        -e APP_ENV=production \\
                        -e DEPLOYER_ROLE=${params.DEPLOYER_ROLE ?: 'developer'} \\
                        -e DEPLOY_LOCATION=${params.DEPLOY_LOCATION ?: 'office'} \\
                        -e DEVICE_STATUS=${params.DEVICE_STATUS ?: 'secure'} \\
                        -e NETWORK_CONDITION=${params.NETWORK_CONDITION ?: 'corporate_lan'} \\
                        ${env.DOCKER_CREDS_USR}/${APP_NAME}:${env.IMAGE_TAG}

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
                    docker tag ${APP_NAME}:${env.IMAGE_TAG} ${env.DOCKER_CREDS_USR}/${APP_NAME}:staging-${env.IMAGE_TAG}
                    docker push ${env.DOCKER_CREDS_USR}/${APP_NAME}:staging-${env.IMAGE_TAG}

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
                        ${env.DOCKER_CREDS_USR}/${APP_NAME}:staging-${env.IMAGE_TAG}

                    echo "Staging deployment complete — awaiting manual approval for production"
                """
            }
        }

    }

    // ==========================================================================
    //  POST ACTIONS
    // ==========================================================================
    //
    // FIX: All sh / archiveArtifacts / withCredentials steps are wrapped in
    // node('') {} blocks.  When the Declarative Checkout SCM stage fails early,
    // Jenkins closes the node context before post{} runs, which causes:
    //   - MissingContextVariableException (FilePath missing) for sh steps
    //   - MissingPropertyException for bare ${APP_NAME} Groovy references
    // Wrapping in node('') allocates a fresh executor/workspace for each
    // post block, so every step has the context it needs regardless of where
    // the pipeline failed.
    //
    post {

        always {
            node('') {
                sh """
                    echo "================================================"
                    echo "  PIPELINE SUMMARY — Build #${BUILD_NUMBER}"
                    echo "  Commit     : ${env.IMAGE_TAG ?: 'N/A'}"
                    echo "  Branch     : ${env.GIT_BRANCH ?: 'N/A'}"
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
        }

        success {
            script {
                echo "Pipeline SUCCESS — ${env.DEPLOY_ACTION ?: 'N/A'} to ${env.DEPLOY_TARGET ?: 'N/A'}"
                try {
                    node('') {
                        withCredentials([string(credentialsId: 'slack-webhook', variable: 'SLACK_URL')]) {
                            sh """
                                curl -s -X POST "\${SLACK_URL}" \\
                                    -H 'Content-type: application/json' \\
                                    -d '{"text":"Build #${BUILD_NUMBER} succeeded | Trust: ${env.TRUST_SCORE ?: 'N/A'}/100 (${env.TRUST_LEVEL ?: 'N/A'}) | Deployed: ${env.DEPLOY_TARGET ?: 'N/A'}"}' \\
                                    || true
                            """
                        }
                    }
                } catch (e) {
                    echo "Slack not configured — skipping notification"
                }
            }
        }

        failure {
            script {
                echo "Pipeline FAILED — check trust_audit.json for details"
                try {
                    node('') {
                        withCredentials([string(credentialsId: 'slack-webhook', variable: 'SLACK_URL')]) {
                            sh """
                                curl -s -X POST "\${SLACK_URL}" \\
                                    -H 'Content-type: application/json' \\
                                    -d '{"text":"Build #${BUILD_NUMBER} FAILED | Trust: ${env.TRUST_SCORE ?: 'BLOCKED'} | Branch: ${env.GIT_BRANCH ?: 'N/A'}"}' \\
                                    || true
                            """
                        }
                    }
                } catch (e) {
                    echo "Slack not configured — skipping notification"
                }
            }
        }

        cleanup {
            // FIX: use node('') so cleanup always has a workspace context.
            // FIX: replaced bare ${APP_NAME} (unresolved Groovy binding after
            // node context is lost) with the literal string 'trust-devops-framework'.
            node('') {
                sh "docker rmi trust-devops-framework:${env.IMAGE_TAG ?: 'latest'} trust-devops-framework:latest || true"
                script {
                    try {
                        cleanWs()
                    } catch (e) {
                        echo "cleanWs() skipped — install 'Workspace Cleanup' plugin to enable"
                    }
                }
            }
        }
    }
}
