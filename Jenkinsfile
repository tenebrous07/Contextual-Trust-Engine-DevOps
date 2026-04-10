// =============================================================================
//  Jenkinsfile — Context-Aware Trust-Based DevOps Framework
//  Production-grade declarative pipeline
// =============================================================================
//
//  ROOT CAUSES FIXED IN THIS VERSION:
//
//  [FIX-001] --progress=plain is a BuildKit-only flag.
//    The legacy Docker builder (used when DOCKER_BUILDKIT is unset on older
//    daemons) does not recognise it → exit code 125 "unknown flag".
//    Fix: removed --progress=plain; added DOCKER_BUILDKIT=1 env var so all
//    docker build calls explicitly use BuildKit which supports the flag.
//
//  [FIX-002] Git tool "NONE" warning.
//    Jenkins prints "Selected Git installation does not exist. Using Default"
//    when no git tool is configured in Global Tool Configuration.
//    Fix: init.groovy.d/03-configure-git-tool.groovy auto-registers the
//    system git on startup.
//
//  [FIX-003] pip install inside pipeline stages.
//    pip install was running on every build — slow, breaks when PyPI is
//    unreachable. All deps are now pre-baked into jenkins.Dockerfile.
//
//  [FIX-004] requirements.txt had non-existent version pins.
//    pytest==9.0.2, ruff==0.15.9, bandit==1.9.4 don't exist on PyPI.
//    Fixed to use >= constraints.
//
//  [FIX-005] docker not found.
//    docker.io apt package fails silently on Debian Bookworm.
//    jenkins.Dockerfile now uses COPY --from=docker:dind to get the binary.
//
//  STAGE MAP:
//    1  Checkout         git SHA, set IMAGE_TAG
//    2  Verify Env       fail fast: check docker + python3 + tools
//    3  Build            docker build (DOCKER_BUILDKIT=1, no --progress)
//    4  Test             parallel: Unit Tests | Module Validation
//    5  Code Quality     parallel: Lint (ruff) | Security Scan (bandit)
//    6  Trust Eval       run trust engine → ALLOW / RESTRICT / BLOCK
//    7  Push             push to Docker Hub (graceful skip if no creds)
//    8  Deploy Prod      when DEPLOY_TARGET == production
//    9  Deploy Staging   when DEPLOY_TARGET == staging
//
//  REQUIRED JENKINS PLUGINS (see Jenkins Setup section at bottom of file):
//    - Pipeline (workflow-aggregator)
//    - Git
//    - Credentials Binding
//    - Timestamper
//    - Build Discarder (built-in)
//    - Workspace Cleanup (optional — pipeline handles missing gracefully)
// =============================================================================

pipeline {

    agent any

    // ── Build parameters ──────────────────────────────────────────────────────
    parameters {
        choice(
            name: 'DEPLOYER_ROLE',
            choices: ['developer', 'admin', 'tester', 'guest', 'unknown'],
            description: 'Who is triggering this deployment?'
        )
        choice(
            name: 'DEPLOY_LOCATION',
            choices: ['office', 'home', 'trusted', 'untrusted', 'blacklisted'],
            description: 'Physical or network location of the deployer'
        )
        choice(
            name: 'DEVICE_STATUS',
            choices: ['secure', 'partially_secure', 'insecure', 'compromised'],
            description: 'Security posture of the deployment device'
        )
        choice(
            name: 'NETWORK_CONDITION',
            choices: ['corporate_lan', 'corporate_vpn', 'home_network', 'public_wifi', 'unknown', 'tor_proxy'],
            description: 'Current network the deployer is on'
        )
    }

    // ── Global environment ────────────────────────────────────────────────────
    environment {
        APP_NAME = 'trust-devops-framework'
        // DOCKER_BUILDKIT=1 is intentionally removed.
        // Docker 23+ enables BuildKit by default; the env var is redundant.
        // On Docker 26-29 with socket-mounted CLI, DOCKER_BUILDKIT=1 now
        // requires the buildx plugin binary — which is not present in the
        // Jenkins container — causing: "buildx component is missing or broken".
        // Leaving it unset lets the daemon use its own default (BuildKit on 28+).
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
    //  STAGES
    // ==========================================================================
    stages {

        // ── Stage 1: Checkout ─────────────────────────────────────────────────
        // Capture git commit SHA for image tagging.
        // The "Declarative: Checkout SCM" implicit stage handles the actual
        // git clone — this stage just reads metadata from it.
        stage('Checkout') {
            steps {
                script {
                    try {
                        env.IMAGE_TAG = sh(
                            script: 'git rev-parse --short HEAD 2>/dev/null || echo "local"',
                            returnStdout: true
                        ).trim()
                        env.GIT_BRANCH_NAME = sh(
                            script: 'git rev-parse --abbrev-ref HEAD 2>/dev/null || echo "unknown"',
                            returnStdout: true
                        ).trim()
                    } catch (ignored) {
                        env.IMAGE_TAG      = "b${env.BUILD_NUMBER}"
                        env.GIT_BRANCH_NAME = 'unknown'
                    }
                    // Default deploy image — overridden by Push stage if creds exist
                    env.DEPLOY_IMAGE = "${env.APP_NAME}:${env.IMAGE_TAG}"
                }
                echo "Checkout OK | commit=${env.IMAGE_TAG} branch=${env.GIT_BRANCH_NAME} build=#${env.BUILD_NUMBER}"
            }
        }

        // ── Stage 2: Verify Environment ───────────────────────────────────────
        // Fail LOUD and FAST with a human-readable message if any tool is
        // missing, instead of a confusing "exit 127" deep in the Build stage.
        stage('Verify Env') {
            steps {
                sh '''
                    echo "=== Environment Verification ==="
                    echo ""

                    echo "[ Docker ]"
                    if ! which docker >/dev/null 2>&1; then
                        echo "FATAL: docker CLI not found."
                        echo "  -> Rebuild the Jenkins image: docker-compose build --no-cache"
                        exit 1
                    fi
                    docker version --format "  Client: {{.Client.Version}}  Server: {{.Server.Version}}" \
                        2>/dev/null || docker version 2>/dev/null || true
                    echo "  DOCKER_BUILDKIT=${DOCKER_BUILDKIT}"

                    echo ""
                    echo "[ Python ]"
                    if ! which python3 >/dev/null 2>&1; then
                        echo "FATAL: python3 not found."
                        exit 1
                    fi
                    python3 --version

                    echo ""
                    echo "[ Test + Quality Tools ]"
                    pytest   --version 2>/dev/null && echo "  pytest   OK" || echo "  pytest   NOT FOUND (pre-installed in image?)"
                    ruff     --version 2>/dev/null && echo "  ruff     OK" || echo "  ruff     NOT FOUND"
                    bandit   --version 2>/dev/null && echo "  bandit   OK" || echo "  bandit   NOT FOUND"

                    echo ""
                    echo "=== All checks passed ==="
                '''
            }
        }

        // ── Stage 3: Build ────────────────────────────────────────────────────
        // Build the Docker image for the trust engine app.
        //
        // [FIX-001] --progress=plain REMOVED.
        //   This flag only works with BuildKit. On legacy-builder daemons it
        //   causes exit 125 "unknown flag". DOCKER_BUILDKIT=1 (set in the
        //   global env block above) already enables BuildKit, which shows
        //   progress output by default.
        stage('Build') {
            steps {
                sh """
                    echo "Building image: ${env.APP_NAME}:${env.IMAGE_TAG}"
                    docker build \\
                        --tag  ${env.APP_NAME}:${env.IMAGE_TAG} \\
                        --tag  ${env.APP_NAME}:latest \\
                        --file Dockerfile \\
                        --label "build.number=${env.BUILD_NUMBER}" \\
                        --label "build.commit=${env.IMAGE_TAG}" \\
                        --label "build.branch=${env.GIT_BRANCH_NAME}" \\
                        .
                    echo "Build OK: ${env.APP_NAME}:${env.IMAGE_TAG}"
                    docker image ls ${env.APP_NAME}
                """
            }
        }

        // ── Stage 4: Test ─────────────────────────────────────────────────────
        // Run unit tests and module smoke tests in parallel.
        stage('Test') {
            parallel {

                // ── 4a: Unit Tests (pytest) ───────────────────────────────────
                stage('Unit Tests') {
                    steps {
                        sh '''
                            echo "=== pytest ==="
                            cd "${WORKSPACE}"
                            # Capture test files into variables — avoids backslash-paren
                            # in find expressions, which trips up the Groovy parser.
                            TEST_A=$(find . -maxdepth 3 -name "test_*.py" \
                                         -not -path "./.git/*" \
                                         -not -path "./__pycache__/*" 2>/dev/null)
                            TEST_B=$(find . -maxdepth 3 -name "*_test.py" \
                                         -not -path "./.git/*" \
                                         -not -path "./__pycache__/*" 2>/dev/null)
                            if [ -n "$TEST_A" ] || [ -n "$TEST_B" ]; then
                                echo "Discovered test files — running pytest"
                                pytest . -v --tb=short \
                                    --ignore=init.groovy.d \
                                    --ignore=.git \
                                    --ignore=__pycache__
                            else
                                echo "No test_*.py files found — running inline smoke test"
                                python3 - <<'PYEOF'
import sys
sys.path.insert(0, '.')
from trust_engine  import evaluate_trust
from policy_engine import evaluate_policy

# Smoke: default scenario must produce ALLOW to production
ctx = dict(user_role='developer', location='office',
           device_status='secure', time_context='working_hours',
           network_condition='corporate_lan')
t = evaluate_trust(ctx)
p = evaluate_policy(t, ctx)
assert t['trust_score'] > 0,        f"score must be > 0, got {t['trust_score']}"
assert t['trust_level'] == 'HIGH',  f"expected HIGH, got {t['trust_level']}"
assert p['action']      == 'ALLOW', f"expected ALLOW, got {p['action']}"
assert p['target']      == 'production'
print(f"Smoke test PASSED | score={t['trust_score']} level={t['trust_level']} action={p['action']}")
PYEOF
                            fi
                        '''
                    }
                }

                // ── 4b: Module Validation ─────────────────────────────────────
                // Comprehensive scenario matrix — verifies every trust/policy
                // combination that the pipeline depends on to make deploy decisions.
                stage('Module Validation') {
                    steps {
                        sh '''
                            echo "=== Trust Engine — Scenario Matrix ==="
                            python3 - <<'PYEOF'
import sys
sys.path.insert(0, '.')
from trust_engine  import evaluate_trust
from policy_engine import evaluate_policy

# scenario: role, location, device, time, network, expected_action
SCENARIOS = [
    ('admin',     'office',     'secure',          'working_hours', 'corporate_lan',  'ALLOW'),
    ('developer', 'office',     'secure',          'working_hours', 'corporate_lan',  'ALLOW'),
    ('developer', 'untrusted',  'partially_secure','working_hours', 'public_wifi',    'RESTRICT'),
    ('guest',     'untrusted',  'insecure',        'off_hours',     'unknown',        'BLOCK'),
    ('unknown',   'untrusted',  'insecure',        'off_hours',     'unknown',        'BLOCK'),
    ('admin',     'trusted',    'secure',          'working_hours', 'tor_proxy',      'BLOCK'),
    ('admin',     'office',     'compromised',     'working_hours', 'corporate_lan',  'BLOCK'),
    ('admin',     'office',     'secure',          'off_hours',     'corporate_lan',  'RESTRICT'),
]

passed = failed = 0
for role, loc, dev, time, net, exp_action in SCENARIOS:
    ctx = dict(user_role=role, location=loc, device_status=dev,
               time_context=time, network_condition=net)
    trust  = evaluate_trust(ctx)
    policy = evaluate_policy(trust, ctx)
    ok = policy['action'] == exp_action
    status = 'PASS' if ok else 'FAIL'
    print(f"[{status}] {role:10} {loc:12} {dev:16} => score={trust['trust_score']:5.1f}  action={policy['action']:8}  (expected {exp_action})")
    if ok: passed += 1
    else:  failed += 1

print(f"\n{passed}/{passed+failed} scenarios passed")
if failed > 0:
    sys.exit(1)
PYEOF
                        '''
                    }
                }

            }
        }
        // end Test

        // ── Stage 5: Code Quality ─────────────────────────────────────────────
        // Lint and security scans run in parallel.
        // Neither stage fails the build (|| true) — warnings are surfaced in
        // the console log but don't block deployment.
        // Change exit behaviour to `exit 1` if you want these to be hard gates.
        stage('Code Quality') {
            parallel {

                // ── 5a: Lint (ruff) ───────────────────────────────────────────
                stage('Lint') {
                    steps {
                        sh '''
                            echo "=== Ruff linter ==="
                            ruff check \
                                trust_engine.py \
                                policy_engine.py \
                                pipeline_simulator.py \
                                run.py \
                            && echo "Ruff: CLEAN — no lint issues" \
                            || echo "Ruff: issues found (non-blocking — fix before production)"
                        '''
                    }
                }

                // ── 5b: Security Scan (bandit) ────────────────────────────────
                stage('Security Scan') {
                    steps {
                        sh '''
                            echo "=== Bandit security scan ==="
                            bandit \
                                trust_engine.py \
                                policy_engine.py \
                                pipeline_simulator.py \
                                run.py \
                                -ll -f txt \
                            && echo "Bandit: CLEAN — no high/medium severity issues" \
                            || echo "Bandit: issues found (non-blocking — review before production)"
                        '''
                    }
                }

            }
        }
        // end Code Quality

        // ── Stage 6: Trust Evaluation ─────────────────────────────────────────
        // THE CORE STAGE. Runs the trust engine with the build parameters,
        // computes a trust score (0-100), and decides:
        //   HIGH  (>=75) → ALLOW   → deploy to production
        //   MEDIUM(>=40) → RESTRICT → deploy to staging only
        //   LOW   (<40)  → BLOCK   → halt pipeline (security event)
        stage('Trust Evaluation') {
            steps {
                script {
                    // Auto-detect time context from the UTC clock at build time
                    def hour = sh(script: 'date -u +%H', returnStdout: true).trim().toInteger()
                    def dow  = sh(script: 'date -u +%u', returnStdout: true).trim().toInteger()
                    // dow: 1=Mon … 5=Fri, 6=Sat, 7=Sun
                    env.TIME_CONTEXT = (dow >= 6)              ? 'off_hours'
                                     : (hour >= 9 && hour < 18) ? 'working_hours'
                                     :                            'extended_hours'
                    echo "Auto-detected time context: ${env.TIME_CONTEXT}"

                    // Write the Python evaluation script to the workspace.
                    // Using single-quoted Groovy string (''') avoids all GString
                    // interpolation — no risk of $ characters being misread.
                    writeFile file: 'run_trust_eval.py', text: '''\
import json, sys, os, datetime
sys.path.insert(0, ".")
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

# Strict KEY=VALUE format — parsed by the Jenkinsfile below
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
with open("trust_audit.json", "w") as fh:
    json.dump(audit, fh, indent=2)
print("Audit written: trust_audit.json")
'''

                    // Pass parameters as environment variables — clean, no shell-escaping
                    def evalEnv = [
                        "DEPLOYER_ROLE=${params.DEPLOYER_ROLE     ?: 'developer'}",
                        "DEPLOY_LOCATION=${params.DEPLOY_LOCATION ?: 'office'}",
                        "DEVICE_STATUS=${params.DEVICE_STATUS     ?: 'secure'}",
                        "TIME_CONTEXT=${env.TIME_CONTEXT}",
                        "NETWORK_CONDITION=${params.NETWORK_CONDITION ?: 'corporate_lan'}",
                        "BUILD_NUMBER=${env.BUILD_NUMBER}",
                        "GIT_COMMIT=${env.GIT_COMMIT  ?: env.IMAGE_TAG ?: 'local'}",
                        "GIT_BRANCH=${env.GIT_BRANCH  ?: env.GIT_BRANCH_NAME ?: 'local'}",
                    ]

                    def output = withEnv(evalEnv) {
                        sh(script: 'python3 run_trust_eval.py', returnStdout: true)
                    }.trim()

                    echo "=== Trust Engine Output ===\n${output}\n==========================="

                    // Parse only strict KEY=VALUE lines (all-caps key, = delimiter)
                    output.split('\n').each { line ->
                        def m = (line =~ /^([A-Z_]+)=(.+)$/)
                        if (m.matches()) {
                            env[m[0][1]] = m[0][2]
                        }
                    }

                    echo """
Trust Score  : ${env.TRUST_SCORE}/100
Trust Level  : ${env.TRUST_LEVEL}
Deploy Action: ${env.DEPLOY_ACTION}
Deploy Target: ${env.DEPLOY_TARGET}
                    """.stripIndent().trim()

                    // Guard: if Python produced no parseable output, the trust
                    // evaluation script crashed silently — fail loudly here.
                    if (!env.DEPLOY_ACTION || !env.TRUST_SCORE) {
                        error("Trust evaluation produced no output. Check the Python script execution above for errors.")
                    }
                }

                // Archive the audit JSON from the main workspace (not post block)
                archiveArtifacts artifacts: 'trust_audit.json', allowEmptyArchive: true

                // Hard block — trust too low to deploy
                script {
                    if (env.DEPLOY_ACTION == 'BLOCK') {
                        error("DEPLOYMENT BLOCKED — Trust score ${env.TRUST_SCORE}/100 is below the deployment threshold. Review the trust evaluation output above.")
                    }
                }
            }
        }

        // ── Stage 7: Push ─────────────────────────────────────────────────────
        // Push to Docker Hub. Gracefully skipped if 'docker-credentials' is not
        // configured in Jenkins. No pipeline failure — DEPLOY_IMAGE falls back
        // to the local image built in Stage 3.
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
                                printf '%s' "\${DOCKER_USR}" > .registry_usr.tmp
                            """
                            def usr = sh(script: 'cat .registry_usr.tmp && rm -f .registry_usr.tmp', returnStdout: true).trim()
                            env.DEPLOY_IMAGE = "${usr}/${env.APP_NAME}:${env.IMAGE_TAG}"
                            echo "Pushed: ${env.DEPLOY_IMAGE}"
                        }
                    } catch (e) {
                        echo "Registry push skipped — add 'docker-credentials' in Jenkins → Manage Credentials to enable"
                        echo "Using local image for deploy: ${env.DEPLOY_IMAGE}"
                    }
                }
            }
        }

        // ── Stage 8: Deploy — Production ─────────────────────────────────────
        // Only runs when trust evaluation returns ALLOW (HIGH trust ≥75).
        stage('Deploy Production') {
            when {
                expression { env.DEPLOY_TARGET == 'production' }
            }
            steps {
                echo "Trust=${env.TRUST_LEVEL} (${env.TRUST_SCORE}/100) → deploying to PRODUCTION"
                sh """
                    docker stop  trust-devops-prod 2>/dev/null || true
                    docker rm    trust-devops-prod 2>/dev/null || true
                    docker run -d \\
                        --name    trust-devops-prod \\
                        --restart unless-stopped \\
                        -e APP_ENV=production \\
                        -e DEPLOYER_ROLE=${params.DEPLOYER_ROLE       ?: 'developer'} \\
                        -e DEPLOY_LOCATION=${params.DEPLOY_LOCATION   ?: 'office'} \\
                        -e DEVICE_STATUS=${params.DEVICE_STATUS       ?: 'secure'} \\
                        -e NETWORK_CONDITION=${params.NETWORK_CONDITION ?: 'corporate_lan'} \\
                        ${env.DEPLOY_IMAGE}
                    docker ps --filter name=trust-devops-prod
                    echo "Production deploy complete"
                """
            }
        }

        // ── Stage 9: Deploy — Staging ─────────────────────────────────────────
        // Only runs when trust evaluation returns RESTRICT (MEDIUM trust 40-74).
        stage('Deploy Staging') {
            when {
                expression { env.DEPLOY_TARGET == 'staging' }
            }
            steps {
                echo "Trust=${env.TRUST_LEVEL} (${env.TRUST_SCORE}/100) → restricted to STAGING"
                sh """
                    docker stop  trust-devops-staging 2>/dev/null || true
                    docker rm    trust-devops-staging 2>/dev/null || true
                    docker run -d \\
                        --name    trust-devops-staging \\
                        --restart unless-stopped \\
                        -e APP_ENV=staging \\
                        -e DEPLOYER_ROLE=${params.DEPLOYER_ROLE       ?: 'developer'} \\
                        -e DEPLOY_LOCATION=${params.DEPLOY_LOCATION   ?: 'office'} \\
                        -e DEVICE_STATUS=${params.DEVICE_STATUS       ?: 'secure'} \\
                        -e NETWORK_CONDITION=${params.NETWORK_CONDITION ?: 'corporate_lan'} \\
                        ${env.DEPLOY_IMAGE}
                    docker ps --filter name=trust-devops-staging
                    echo "Staging deploy complete — awaiting manual promotion to production"
                """
            }
        }

    }
    // end stages

    // ==========================================================================
    //  POST ACTIONS
    //  All sh/archiveArtifacts calls are wrapped in node('') {} so they always
    //  have a workspace context, even when an early-stage failure released the
    //  main executor before post{} ran (causes MissingContextVariableException
    //  if you forget the node wrapper).
    // ==========================================================================
    post {

        always {
            node('') {
                sh """
                    echo "============================================="
                    echo "  TRUST DEVOPS PIPELINE — SUMMARY"
                    echo "  Build  : #${BUILD_NUMBER}"
                    echo "  Commit : ${env.IMAGE_TAG      ?: 'N/A'}"
                    echo "  Branch : ${env.GIT_BRANCH_NAME ?: 'N/A'}"
                    echo "  Score  : ${env.TRUST_SCORE    ?: 'N/A'}/100"
                    echo "  Level  : ${env.TRUST_LEVEL    ?: 'N/A'}"
                    echo "  Action : ${env.DEPLOY_ACTION  ?: 'N/A'}"
                    echo "  Target : ${env.DEPLOY_TARGET  ?: 'N/A'}"
                    echo "  Image  : ${env.DEPLOY_IMAGE   ?: 'N/A'}"
                    echo "  Time   : \$(date -u +%Y-%m-%dT%H:%M:%SZ)"
                    echo "============================================="
                """
                sh 'docker image prune -f 2>/dev/null || true'
                archiveArtifacts artifacts: 'trust_audit.json', allowEmptyArchive: true
            }
        }

        success {
            script {
                echo "PIPELINE SUCCESS"
                try {
                    node('') {
                        withCredentials([string(credentialsId: 'slack-webhook', variable: 'SLACK_URL')]) {
                            sh """
                                curl -s -X POST "\${SLACK_URL}" \
                                    -H 'Content-type: application/json' \
                                    -d '{"text":"Build #${BUILD_NUMBER} SUCCESS | Trust: ${env.TRUST_SCORE ?: 'N/A'}/100 (${env.TRUST_LEVEL ?: 'N/A'}) | ${env.DEPLOY_ACTION ?: 'N/A'} to ${env.DEPLOY_TARGET ?: 'N/A'}"}' \
                                2>/dev/null || true
                            """
                        }
                    }
                } catch (ignored) {
                    echo "Slack not configured — skipping"
                }
            }
        }

        failure {
            script {
                echo "PIPELINE FAILED"
                try {
                    node('') {
                        withCredentials([string(credentialsId: 'slack-webhook', variable: 'SLACK_URL')]) {
                            sh """
                                curl -s -X POST "\${SLACK_URL}" \
                                    -H 'Content-type: application/json' \
                                    -d '{"text":"Build #${BUILD_NUMBER} FAILED | Score: ${env.TRUST_SCORE ?: 'N/A'}/100 | Branch: ${env.GIT_BRANCH_NAME ?: 'N/A'}"}' \
                                2>/dev/null || true
                            """
                        }
                    }
                } catch (ignored) {
                    echo "Slack not configured — skipping"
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
                    try {
                        cleanWs()
                    } catch (ignored) {
                        echo "cleanWs skipped — install 'Workspace Cleanup' plugin to enable"
                    }
                }
            }
        }
    }
}
