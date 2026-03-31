"""
=============================================================================
  Context-Aware Trust Evaluation Engine
  Project: Trust-Based DevOps Framework for Disconnected/Untrusted Environments
=============================================================================
  This module evaluates a trust score based on contextual inputs:
    - User Role
    - Location
    - Device Status
    - Time Context
    - Network Condition

  Output: Trust Score (0–100) + Trust Level (HIGH / MEDIUM / LOW)
=============================================================================
"""

import json
import datetime
import logging

# ─── Logging Setup ──────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [TRUST ENGINE] %(levelname)s → %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
logger = logging.getLogger(__name__)


# ─── Scoring Weights (must sum to 100) ──────────────────────────────────────
WEIGHTS = {
    "user_role":         25,   # Who is the user?
    "location":          20,   # Where are they?
    "device_status":     25,   # Is the device secure?
    "time_context":      15,   # Working hours or off-hours?
    "network_condition": 15,   # What network are they on?
}

# ─── Score Tables per Factor ─────────────────────────────────────────────────
SCORE_TABLES = {
    "user_role": {
        "admin":     1.0,    # Full trust
        "developer": 0.8,    # High trust
        "tester":    0.6,    # Medium trust
        "guest":     0.2,    # Low trust
        "unknown":   0.0,    # No trust
    },
    "location": {
        "office":      1.0,   # Fully trusted location
        "trusted":     1.0,   # Explicitly trusted
        "home":        0.7,   # Generally trusted
        "untrusted":   0.3,   # Unknown/untrusted zone
        "blacklisted": 0.0,   # Blocked location
    },
    "device_status": {
        "secure":          1.0,   # Managed, patched, compliant
        "partially_secure": 0.6,  # Some issues but manageable
        "insecure":        0.2,   # Unknown/unmanaged device
        "compromised":     0.0,   # Known bad device
    },
    "time_context": {
        "working_hours": 1.0,    # Standard business hours
        "extended_hours": 0.7,   # Slightly outside normal hours
        "off_hours":     0.4,    # Late night / weekend
        "holiday":       0.3,    # Public holiday deployment
    },
    "network_condition": {
        "corporate_vpn":  1.0,   # Fully trusted network
        "corporate_lan":  1.0,   # Internal LAN
        "home_network":   0.7,   # Personal broadband
        "public_wifi":    0.2,   # Coffee shop, airport, etc.
        "unknown":        0.1,   # Unidentified network
        "tor_proxy":      0.0,   # Anonymizing proxy
    },
}

# ─── Trust Level Thresholds ──────────────────────────────────────────────────
TRUST_THRESHOLDS = {
    "HIGH":   75,   # Score >= 75 → HIGH
    "MEDIUM": 40,   # Score >= 40 → MEDIUM
    "LOW":     0,   # Score <  40 → LOW
}


# ─── Main Evaluation Function ────────────────────────────────────────────────
def evaluate_trust(context: dict) -> dict:
    """
    Evaluate the trust level from contextual inputs.

    Args:
        context (dict): A dictionary containing:
            - user_role        : str  (admin / developer / tester / guest / unknown)
            - location         : str  (office / trusted / home / untrusted / blacklisted)
            - device_status    : str  (secure / partially_secure / insecure / compromised)
            - time_context     : str  (working_hours / extended_hours / off_hours / holiday)
            - network_condition: str  (corporate_vpn / corporate_lan / home_network /
                                       public_wifi / unknown / tor_proxy)

    Returns:
        dict: {
            "trust_score":  float (0–100),
            "trust_level":  str   (HIGH / MEDIUM / LOW),
            "factor_scores": dict  (breakdown per factor),
            "decision_reason": str (human-readable explanation),
            "timestamp":    str
        }
    """

    logger.info("─" * 55)
    logger.info("Evaluating trust context...")
    logger.info(f"Input context: {json.dumps(context, indent=2)}")

    factor_scores = {}
    raw_score = 0.0
    issues = []
    positives = []

    # ── Score each factor ──
    for factor, weight in WEIGHTS.items():
        value = context.get(factor, "unknown").lower()
        table = SCORE_TABLES.get(factor, {})
        factor_multiplier = table.get(value, 0.0)
        contribution = factor_multiplier * weight
        factor_scores[factor] = {
            "value":       value,
            "multiplier":  factor_multiplier,
            "weight":      weight,
            "contribution": round(contribution, 2),
        }
        raw_score += contribution

        # Collect commentary
        if factor_multiplier == 0.0:
            issues.append(f"ZERO trust for '{factor}' = '{value}'")
        elif factor_multiplier < 0.5:
            issues.append(f"Low score for '{factor}' = '{value}'")
        elif factor_multiplier >= 0.9:
            positives.append(f"'{factor}' = '{value}' is fully trusted")

    # ── Final Score (rounded to 1 decimal) ──
    trust_score = round(raw_score, 1)

    # ── Determine Trust Level ──
    if trust_score >= TRUST_THRESHOLDS["HIGH"]:
        trust_level = "HIGH"
    elif trust_score >= TRUST_THRESHOLDS["MEDIUM"]:
        trust_level = "MEDIUM"
    else:
        trust_level = "LOW"

    # ── Build reason string ──
    reason_parts = []
    if positives:
        reason_parts.append("Positives: " + "; ".join(positives))
    if issues:
        reason_parts.append("Issues: " + "; ".join(issues))
    decision_reason = " | ".join(reason_parts) if reason_parts else "Standard evaluation."

    result = {
        "trust_score":    trust_score,
        "trust_level":    trust_level,
        "factor_scores":  factor_scores,
        "decision_reason": decision_reason,
        "timestamp":      datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
    }

    logger.info(f"Trust Score : {trust_score} / 100")
    logger.info(f"Trust Level : {trust_level}")
    logger.info(f"Reason      : {decision_reason}")
    logger.info("─" * 55)

    return result


# ─── Pretty Print Helper ─────────────────────────────────────────────────────
def print_trust_report(user_name: str, context: dict, result: dict):
    """Print a formatted trust evaluation report."""
    level_icons = {"HIGH": "✅", "MEDIUM": "⚠️ ", "LOW": "🚫"}
    icon = level_icons.get(result["trust_level"], "❓")

    print("\n" + "=" * 60)
    print(f"  TRUST EVALUATION REPORT  —  {user_name}")
    print("=" * 60)
    print(f"  Timestamp   : {result['timestamp']}")
    print(f"  Trust Score : {result['trust_score']} / 100")
    print(f"  Trust Level : {icon} {result['trust_level']}")
    print()
    print("  Factor Breakdown:")
    print(f"  {'Factor':<22} {'Value':<20} {'Score':>6}")
    print("  " + "-" * 50)
    for factor, details in result["factor_scores"].items():
        print(f"  {factor:<22} {details['value']:<20} {details['contribution']:>5.1f}/{details['weight']}")
    print()
    print(f"  Reason: {result['decision_reason']}")
    print("=" * 60)


# ─── Quick Self-Test ─────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("\n🔐 Context-Aware Trust Evaluation Engine — Self Test\n")

    test_cases = [
        {
            "name": "User A — Admin on secure office network",
            "context": {
                "user_role":         "admin",
                "location":          "office",
                "device_status":     "secure",
                "time_context":      "working_hours",
                "network_condition": "corporate_lan",
            }
        },
        {
            "name": "User B — Developer on public WiFi",
            "context": {
                "user_role":         "developer",
                "location":          "untrusted",
                "device_status":     "partially_secure",
                "time_context":      "working_hours",
                "network_condition": "public_wifi",
            }
        },
        {
            "name": "User C — Unknown user with insecure device",
            "context": {
                "user_role":         "unknown",
                "location":          "untrusted",
                "device_status":     "insecure",
                "time_context":      "off_hours",
                "network_condition": "unknown",
            }
        },
    ]

    for tc in test_cases:
        result = evaluate_trust(tc["context"])
        print_trust_report(tc["name"], tc["context"], result)
