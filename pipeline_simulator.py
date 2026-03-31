"""
=============================================================================
  CI/CD Pipeline Simulator
  Project: Trust-Based DevOps Framework for Disconnected/Untrusted Environments
=============================================================================
  Simulates the full pipeline flow:
    1. Code Commit Trigger
    2. Build
    3. Test
    4. Trust Evaluation
    5. Policy Decision
    6. Conditional Deployment
    7. Monitoring & Audit Log
=============================================================================
"""

import time
import json
import datetime
import sys
import os

# Add current directory to path so imports work
sys.path.insert(0, os.path.dirname(__file__))

from trust_engine import evaluate_trust, print_trust_report
from policy_engine import evaluate_policy, print_policy_decision

# ─── ANSI Color codes for nicer output ───────────────────────────────────────
class Color:
    RESET  = "\033[0m"
    BOLD   = "\033[1m"
    GREEN  = "\033[92m"
    YELLOW = "\033[93m"
    RED    = "\033[91m"
    CYAN   = "\033[96m"
    BLUE   = "\033[94m"
    GREY   = "\033[90m"

def colorize(text, color):
    return f"{color}{text}{Color.RESET}"

# ─── Audit Log Store (in-memory for prototype) ────────────────────────────────
AUDIT_LOG = []

# ─── Simulate pipeline stages ────────────────────────────────────────────────
def pipeline_stage(stage_num: int, name: str, duration: float = 0.3):
    """Simulates a pipeline stage with a short delay."""
    print(f"\n  {colorize(f'[Stage {stage_num}]', Color.CYAN)} {colorize(name, Color.BOLD)}")
    print(f"  {Color.GREY}{'─'*50}{Color.RESET}")
    time.sleep(duration)

def simulate_build(commit_sha: str, branch: str) -> bool:
    """Simulate the build stage."""
    print(f"    📦 Building commit {colorize(commit_sha[:8], Color.BLUE)} from branch '{branch}'...")
    time.sleep(0.3)
    print(f"    ✔  Dependencies resolved")
    print(f"    ✔  Source compiled successfully")
    print(f"    ✔  Docker image built: myapp:{commit_sha[:8]}")
    return True

def simulate_tests() -> dict:
    """Simulate running tests."""
    tests = [
        ("Unit Tests",        32, 0,  "PASS"),
        ("Integration Tests", 12, 0,  "PASS"),
        ("Security Scan",      5, 0,  "PASS"),
        ("Code Coverage",      0, 0,  "87% (threshold: 80%)"),
    ]
    all_passed = True
    for name, passed, failed, note in tests:
        status = colorize("✔ PASS", Color.GREEN) if "PASS" in note else colorize(note, Color.YELLOW)
        print(f"    {status}  {name}: {note if 'PASS' not in note else f'{passed} passed, {failed} failed'}")
        if failed > 0:
            all_passed = False
    return {"passed": all_passed, "total_tests": sum(t[1] for t in tests)}

def simulate_deployment(target: str, commit_sha: str):
    """Simulate deployment to a target environment."""
    env_icons = {"production": "🚀", "staging": "🧪", "none": "🚫"}
    icon = env_icons.get(target, "📤")

    print(f"    {icon} Deploying to {colorize(target.upper(), Color.GREEN if target == 'production' else Color.YELLOW)}...")
    time.sleep(0.3)

    if target == "production":
        print(f"    ✔  Rolling deployment started (3 replicas)")
        print(f"    ✔  Health checks passed on all pods")
        print(f"    ✔  Load balancer updated")
        print(f"    ✔  Production deployment complete: myapp:{commit_sha[:8]}")
        print(f"    📢 Notification sent to #deployments channel")
    elif target == "staging":
        print(f"    ✔  Deployed to staging environment")
        print(f"    ✔  Smoke tests passed on staging")
        print(f"    ⏳ Awaiting human approval for production promotion")
        print(f"    📧 Alert sent to DevOps team for manual review")
    elif target == "none":
        print(f"    🚫 Deployment BLOCKED — pipeline halted")
        print(f"    🔔 CRITICAL alert sent to Security team")
        print(f"    📋 Incident ticket created automatically")
        print(f"    🔒 Commit {commit_sha[:8]} flagged for review")

def simulate_monitoring(decision: dict, context: dict, user_name: str):
    """Log monitoring data and feedback loop info."""
    entry = {
        "timestamp":   decision["timestamp"],
        "user":        user_name,
        "context":     context,
        "trust_score": decision["trust_score"],
        "trust_level": decision["trust_level"],
        "action":      decision["action"],
        "target":      decision["target"],
        "overrides":   [o["rule_id"] for o in decision.get("overrides_fired", [])],
    }
    AUDIT_LOG.append(entry)

    print(f"    📊 Metrics pushed to monitoring dashboard")
    print(f"    📝 Audit log entry written:")
    print(f"       {Color.GREY}{decision['audit_log']}{Color.RESET}")
    print(f"    🔄 Feedback loop: Trust model updated with this decision")


# ─── Full Pipeline Run ────────────────────────────────────────────────────────
def run_pipeline(scenario: dict) -> dict:
    """
    Run a full simulated CI/CD pipeline for one scenario.

    Args:
        scenario (dict): {
            "name":       str,
            "commit_sha": str,
            "branch":     str,
            "context":    dict   (trust engine inputs)
        }

    Returns:
        dict: Final pipeline result
    """
    user_name  = scenario["name"]
    commit_sha = scenario.get("commit_sha", "abc123def456")
    branch     = scenario.get("branch", "main")
    context    = scenario["context"]

    print("\n" + colorize("=" * 65, Color.BOLD))
    print(colorize(f"  🔁 PIPELINE RUN: {user_name}", Color.BOLD))
    print(colorize("=" * 65, Color.RESET))
    print(f"  Commit   : {commit_sha}")
    print(f"  Branch   : {branch}")
    print(f"  Trigger  : Push event → GitHub Actions")
    print(f"  Started  : {datetime.datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC")

    # ── Stage 1: Code Commit ──
    pipeline_stage(1, "Code Commit Trigger")
    print(f"    ✔  Webhook received from GitHub")
    print(f"    ✔  Commit {commit_sha[:8]} on branch '{branch}'")
    print(f"    ✔  Pipeline triggered")

    # ── Stage 2: Build ──
    pipeline_stage(2, "Build")
    build_ok = simulate_build(commit_sha, branch)
    if not build_ok:
        print(colorize("    ✘ Build FAILED — pipeline aborted", Color.RED))
        return {"status": "FAILED", "reason": "Build failure"}

    # ── Stage 3: Test ──
    pipeline_stage(3, "Test")
    test_result = simulate_tests()
    if not test_result["passed"]:
        print(colorize("    ✘ Tests FAILED — pipeline aborted", Color.RED))
        return {"status": "FAILED", "reason": "Test failure"}

    # ── Stage 4: Trust Evaluation ──
    pipeline_stage(4, "Trust Evaluation  ← CORE STEP")
    print(f"    🔐 Collecting context for: {user_name}")
    for k, v in context.items():
        print(f"       {k:<22}: {colorize(v, Color.CYAN)}")
    print()
    trust_result = evaluate_trust(context)
    level_colors = {"HIGH": Color.GREEN, "MEDIUM": Color.YELLOW, "LOW": Color.RED}
    level_color  = level_colors.get(trust_result["trust_level"], Color.RESET)
    print(f"    Trust Score : {colorize(str(trust_result['trust_score']) + ' / 100', Color.BOLD)}")
    print(f"    Trust Level : {colorize(trust_result['trust_level'], level_color)}")

    # ── Stage 5: Policy Decision ──
    pipeline_stage(5, "Policy Engine Decision")
    decision = evaluate_policy(trust_result, context)
    action_colors = {"ALLOW": Color.GREEN, "RESTRICT": Color.YELLOW, "BLOCK": Color.RED}
    action_color  = action_colors.get(decision["action"], Color.RESET)
    print(f"    Decision    : {colorize(decision['action'], action_color)}  →  Target: {decision['target'].upper()}")
    print(f"    Reason      : {decision['description']}")
    if decision["overrides_fired"]:
        for ov in decision["overrides_fired"]:
            print(f"    ⚡ Override  : [{ov['rule_id']}] {ov['reason']}")

    # ── Stage 6: Conditional Deployment ──
    pipeline_stage(6, f"Deployment  ({decision['action']})")
    simulate_deployment(decision["target"], commit_sha)

    # ── Stage 7: Monitoring ──
    pipeline_stage(7, "Monitoring & Audit")
    simulate_monitoring(decision, context, user_name)

    print(f"\n  {colorize('Pipeline Complete', Color.BOLD)}  —  "
          f"Result: {colorize(decision['action'], action_color)}\n")

    return {
        "status":       "COMPLETE",
        "action":       decision["action"],
        "target":       decision["target"],
        "trust_score":  trust_result["trust_score"],
        "trust_level":  trust_result["trust_level"],
    }


# ─── Test Scenarios ───────────────────────────────────────────────────────────
SCENARIOS = [
    {
        "name":       "Scenario 1 — Alice (Admin, Secure Office)",
        "commit_sha": "a1b2c3d4e5f6",
        "branch":     "main",
        "expected":   "ALLOW → production",
        "context": {
            "user_role":         "admin",
            "location":          "office",
            "device_status":     "secure",
            "time_context":      "working_hours",
            "network_condition": "corporate_lan",
        },
    },
    {
        "name":       "Scenario 2 — Bob (Developer, Public WiFi)",
        "commit_sha": "b7c8d9e0f1a2",
        "branch":     "feature/trust-engine",
        "expected":   "RESTRICT → staging",
        "context": {
            "user_role":         "developer",
            "location":          "untrusted",
            "device_status":     "partially_secure",
            "time_context":      "working_hours",
            "network_condition": "public_wifi",
        },
    },
    {
        "name":       "Scenario 3 — Unknown User, Insecure Device",
        "commit_sha": "c3d4e5f6a7b8",
        "branch":     "hotfix/urgent",
        "expected":   "BLOCK → none",
        "context": {
            "user_role":         "unknown",
            "location":          "untrusted",
            "device_status":     "insecure",
            "time_context":      "off_hours",
            "network_condition": "unknown",
        },
    },
    {
        "name":       "Scenario 4 — Admin on Tor (Override Block)",
        "commit_sha": "d4e5f6a7b8c9",
        "branch":     "main",
        "expected":   "BLOCK (override: Tor proxy detected)",
        "context": {
            "user_role":         "admin",
            "location":          "trusted",
            "device_status":     "secure",
            "time_context":      "working_hours",
            "network_condition": "tor_proxy",
        },
    },
    {
        "name":       "Scenario 5 — Admin, Good Context but Off-Hours",
        "commit_sha": "e5f6a7b8c9d0",
        "branch":     "release/v2.0",
        "expected":   "RESTRICT → staging (off-hours cap)",
        "context": {
            "user_role":         "admin",
            "location":          "office",
            "device_status":     "secure",
            "time_context":      "off_hours",
            "network_condition": "corporate_vpn",
        },
    },
]


# ─── Main Entry Point ─────────────────────────────────────────────────────────
if __name__ == "__main__":
    print(colorize("""
╔══════════════════════════════════════════════════════════════╗
║   Context-Aware Trust-Based DevOps Framework                 ║
║   CI/CD Pipeline Simulator  —  Prototype / POC               ║
╚══════════════════════════════════════════════════════════════╝
    """, Color.BOLD))

    results = []
    for scenario in SCENARIOS:
        input("  ⏎  Press Enter to run next scenario...")
        result = run_pipeline(scenario)
        results.append({
            "name":     scenario["name"],
            "expected": scenario["expected"],
            "actual":   f"{result.get('action','?')} → {result.get('target','?')}",
            "score":    result.get("trust_score", "—"),
            "level":    result.get("trust_level", "—"),
        })

    # ── Summary Table ──
    print("\n\n" + colorize("=" * 65, Color.BOLD))
    print(colorize("  SIMULATION SUMMARY", Color.BOLD))
    print(colorize("=" * 65, Color.RESET))
    print(f"  {'Scenario':<42} {'Score':>6}  {'Level':<8} {'Action'}")
    print(f"  {'─'*42} {'─'*6}  {'─'*8} {'─'*25}")
    for r in results:
        name = r["name"][:42]
        level_colors = {"HIGH": Color.GREEN, "MEDIUM": Color.YELLOW, "LOW": Color.RED}
        lc = level_colors.get(r["level"], Color.RESET)
        print(f"  {name:<42} {str(r['score']):>6}  {colorize(r['level'], lc):<18} {r['actual']}")

    print("\n  ✅ All scenarios executed successfully.")
    print(f"  📋 Total audit log entries: {len(AUDIT_LOG)}")
    print()

    # Print full audit log
    print(colorize("  AUDIT LOG (JSON):", Color.BOLD))
    print(json.dumps(AUDIT_LOG, indent=4, default=str))
    print()
