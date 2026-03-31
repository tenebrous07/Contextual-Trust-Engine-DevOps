"""
=============================================================================
  Policy Engine
  Project: Trust-Based DevOps Framework for Disconnected/Untrusted Environments
=============================================================================
  Translates trust level + trust score into a deployment decision.

  Decision Matrix:
  ┌──────────────┬────────────────────────────────────────────┐
  │ Trust Level  │ Deployment Action                          │
  ├──────────────┼────────────────────────────────────────────┤
  │ HIGH (≥75)   │ ALLOW → Full production deployment         │
  │ MEDIUM (≥40) │ RESTRICT → Canary / staging only           │
  │ LOW  (<40)   │ BLOCK → Pipeline halted, alert raised      │
  └──────────────┴────────────────────────────────────────────┘
=============================================================================
"""

import json
import logging
import datetime

logger = logging.getLogger(__name__)

# ─── Policy Definitions ───────────────────────────────────────────────────────
POLICIES = {
    "HIGH": {
        "action":      "ALLOW",
        "target":      "production",
        "description": "Full deployment to production environment.",
        "steps": [
            "Deploy to production servers",
            "Run smoke tests on production",
            "Update load balancer",
            "Notify team of successful deployment",
        ],
        "alert_level": "INFO",
    },
    "MEDIUM": {
        "action":      "RESTRICT",
        "target":      "staging",
        "description": "Canary/staging deployment only. Production deployment blocked.",
        "steps": [
            "Deploy to staging environment",
            "Run integration tests on staging",
            "Send alert to DevOps team for manual review",
            "Await human approval before production promotion",
        ],
        "alert_level": "WARNING",
    },
    "LOW": {
        "action":      "BLOCK",
        "target":      "none",
        "description": "Deployment blocked. Security incident logged.",
        "steps": [
            "Halt pipeline immediately",
            "Log security event",
            "Send critical alert to security team",
            "Require re-authentication and re-evaluation",
        ],
        "alert_level": "CRITICAL",
    },
}

# ─── Override Rules (fine-grained) ───────────────────────────────────────────
# These rules can downgrade a decision even within a trust level
OVERRIDE_RULES = [
    {
        "id":          "RULE-001",
        "name":        "Compromised Device Block",
        "condition":   lambda ctx: ctx.get("device_status") == "compromised",
        "force_level": "LOW",
        "reason":      "Compromised device detected — deployment blocked regardless of score.",
    },
    {
        "id":          "RULE-002",
        "name":        "Blacklisted Location Block",
        "condition":   lambda ctx: ctx.get("location") == "blacklisted",
        "force_level": "LOW",
        "reason":      "Blacklisted location detected — deployment blocked.",
    },
    {
        "id":          "RULE-003",
        "name":        "Tor/Proxy Network Downgrade",
        "condition":   lambda ctx: ctx.get("network_condition") == "tor_proxy",
        "force_level": "LOW",
        "reason":      "Anonymizing proxy detected — deployment blocked.",
    },
    {
        "id":          "RULE-004",
        "name":        "Off-Hours Medium Cap",
        "condition":   lambda ctx: ctx.get("time_context") == "off_hours",
        "force_level": "MEDIUM",   # Cannot be higher than MEDIUM during off-hours
        "reason":      "Off-hours deployment restricted to staging only.",
        "cap_only":    True,       # Only apply if current level would be higher
    },
]


# ─── Policy Evaluation ────────────────────────────────────────────────────────
def evaluate_policy(trust_result: dict, context: dict) -> dict:
    """
    Apply policy rules to a trust evaluation result.

    Args:
        trust_result (dict): Output from trust_engine.evaluate_trust()
        context (dict): Original context inputs

    Returns:
        dict: {
            "action":          str  (ALLOW / RESTRICT / BLOCK),
            "target":          str  (production / staging / none),
            "trust_level":     str  (HIGH / MEDIUM / LOW),
            "trust_score":     float,
            "policy_applied":  dict,
            "overrides_fired": list,
            "audit_log":       str,
            "timestamp":       str,
        }
    """
    trust_level = trust_result["trust_level"]
    trust_score = trust_result["trust_score"]
    overrides_fired = []

    logger.info("─" * 55)
    logger.info("Applying policy rules...")

    # ── Check override rules ──
    level_order = ["LOW", "MEDIUM", "HIGH"]

    for rule in OVERRIDE_RULES:
        if rule["condition"](context):
            forced = rule["force_level"]
            cap_only = rule.get("cap_only", False)

            if cap_only:
                # Only apply if current level is HIGHER than the cap
                if level_order.index(trust_level) > level_order.index(forced):
                    logger.warning(f"Override FIRED: [{rule['id']}] {rule['name']} — capping at {forced}")
                    trust_level = forced
                    overrides_fired.append({
                        "rule_id": rule["id"],
                        "rule_name": rule["name"],
                        "reason": rule["reason"],
                        "forced_level": forced,
                    })
            else:
                # Force the level regardless
                if level_order.index(forced) < level_order.index(trust_level):
                    logger.warning(f"Override FIRED: [{rule['id']}] {rule['name']} — forcing {forced}")
                    trust_level = forced
                    overrides_fired.append({
                        "rule_id": rule["id"],
                        "rule_name": rule["name"],
                        "reason": rule["reason"],
                        "forced_level": forced,
                    })

    # ── Get final policy ──
    policy = POLICIES[trust_level]

    # ── Build audit log entry ──
    override_summary = ""
    if overrides_fired:
        rules_str = ", ".join([r["rule_id"] for r in overrides_fired])
        override_summary = f" | Overrides fired: {rules_str}"

    audit_log = (
        f"[{datetime.datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')}] "
        f"Score={trust_score} | Level={trust_level} | "
        f"Action={policy['action']} | Target={policy['target']}"
        f"{override_summary}"
    )

    logger.info(f"Final Decision : {policy['action']} → {policy['target']}")
    logger.info(f"Audit Entry    : {audit_log}")
    logger.info("─" * 55)

    return {
        "action":         policy["action"],
        "target":         policy["target"],
        "description":    policy["description"],
        "steps":          policy["steps"],
        "alert_level":    policy["alert_level"],
        "trust_level":    trust_level,
        "trust_score":    trust_score,
        "overrides_fired": overrides_fired,
        "audit_log":      audit_log,
        "timestamp":      datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


# ─── Pretty Print Helper ─────────────────────────────────────────────────────
def print_policy_decision(decision: dict):
    """Print a formatted policy decision."""
    icons = {"ALLOW": "✅", "RESTRICT": "⚠️ ", "BLOCK": "🚫"}
    icon = icons.get(decision["action"], "❓")

    print("\n" + "─" * 60)
    print(f"  POLICY DECISION")
    print("─" * 60)
    print(f"  Action      : {icon} {decision['action']}")
    print(f"  Deploy To   : {decision['target'].upper()}")
    print(f"  Trust Level : {decision['trust_level']}  (Score: {decision['trust_score']}/100)")
    print(f"  Description : {decision['description']}")
    print()
    print("  Pipeline Steps:")
    for i, step in enumerate(decision["steps"], 1):
        print(f"    {i}. {step}")
    if decision["overrides_fired"]:
        print()
        print("  ⚡ Overrides Fired:")
        for ov in decision["overrides_fired"]:
            print(f"    [{ov['rule_id']}] {ov['rule_name']}: {ov['reason']}")
    print()
    print(f"  Audit Log   : {decision['audit_log']}")
    print("─" * 60)


# ─── Self-test ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    from trust_engine import evaluate_trust

    test_cases = [
        {
            "name": "Case 1 — Admin, secure office (HIGH expected)",
            "context": {
                "user_role": "admin", "location": "office",
                "device_status": "secure", "time_context": "working_hours",
                "network_condition": "corporate_lan"
            }
        },
        {
            "name": "Case 2 — Developer, public WiFi (MEDIUM expected)",
            "context": {
                "user_role": "developer", "location": "untrusted",
                "device_status": "partially_secure", "time_context": "working_hours",
                "network_condition": "public_wifi"
            }
        },
        {
            "name": "Case 3 — Unknown user, insecure device (LOW expected)",
            "context": {
                "user_role": "unknown", "location": "untrusted",
                "device_status": "insecure", "time_context": "off_hours",
                "network_condition": "unknown"
            }
        },
        {
            "name": "Case 4 — Admin but on Tor (Override: BLOCK)",
            "context": {
                "user_role": "admin", "location": "trusted",
                "device_status": "secure", "time_context": "working_hours",
                "network_condition": "tor_proxy"
            }
        },
        {
            "name": "Case 5 — Developer, good score but off-hours (Cap: MEDIUM)",
            "context": {
                "user_role": "admin", "location": "office",
                "device_status": "secure", "time_context": "off_hours",
                "network_condition": "corporate_vpn"
            }
        },
    ]

    for tc in test_cases:
        print(f"\n\n{'='*60}")
        print(f"  {tc['name']}")
        print(f"{'='*60}")
        trust_result = evaluate_trust(tc["context"])
        decision = evaluate_policy(trust_result, tc["context"])
        print_policy_decision(decision)
