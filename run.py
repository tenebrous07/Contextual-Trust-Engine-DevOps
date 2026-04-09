#!/usr/bin/env python3
"""
=============================================================================
  run.py  —  Single-file runner for the Trust-Based DevOps Framework
  Usage:  python3 run.py
=============================================================================
"""

import json
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

from trust_engine import evaluate_trust
from policy_engine import evaluate_policy

# ── Colour helpers ────────────────────────────────────────────────────────────
GREEN  = "\033[92m"
YELLOW = "\033[93m"
RED    = "\033[91m"
CYAN   = "\033[96m"
BOLD   = "\033[1m"
DIM    = "\033[2m"
RESET  = "\033[0m"

def col(text, colour): return f"{colour}{text}{RESET}"
def bar(score, width=20):
    filled = int(score / 100 * width)
    colour = GREEN if score >= 75 else (YELLOW if score >= 40 else RED)
    return col("█" * filled, colour) + col("░" * (width - filled), DIM)

# ── Menu ──────────────────────────────────────────────────────────────────────
def print_header():
    print()
    print(col("=" * 60, CYAN))
    print(col("  🔐  Context-Aware Trust-Based DevOps Framework", BOLD))
    print(col("=" * 60, CYAN))
    print()

def print_menu():
    print(col("  Choose what to run:", BOLD))
    print()
    print("  [1]  Run all 8 scenarios from scenarios.json")
    print("  [2]  Custom evaluation  (enter your own context)")
    print("  [3]  Trust Engine self-test  (3 built-in cases)")
    print("  [4]  Policy Engine self-test  (5 built-in cases)")
    print("  [0]  Exit")
    print()

# ── Shared result printer ─────────────────────────────────────────────────────
def print_result(trust, policy, name=""):
    score  = trust["trust_score"]
    level  = policy["trust_level"]
    action = policy["action"]
    target = policy["target"]

    level_col  = GREEN if level  == "HIGH"     else (YELLOW if level  == "MEDIUM"   else RED)
    action_col = GREEN if action == "ALLOW"    else (YELLOW if action == "RESTRICT" else RED)

    if name:
        print(f"\n  {col(name, BOLD)}")

    print(f"  Score   {bar(score)}  {col(f'{score}/100', BOLD)}")
    print(f"  Level   {col(level, level_col)}")
    print(f"  Action  {col(action, action_col)}  →  {target.upper()}")

    if policy.get("overrides_fired"):
        for ov in policy["overrides_fired"]:
            print(f"  {col('⚡ Override', YELLOW)}  [{ov['rule_id']}] {ov['reason']}")

    print(f"  {col(DIM + policy['description'] + RESET, '')}")

# ── Option 1: Run all scenarios ───────────────────────────────────────────────
def run_all_scenarios():
    try:
        scenario_file = os.path.join(os.path.dirname(__file__), "scenarios.json")
        with open(scenario_file) as f:
            data = json.load(f)
    except FileNotFoundError:
        print(col("  ✗  scenarios.json not found", RED))
        return

    scenarios = data["scenarios"]
    passed = 0

    print(f"\n  {col('Running all ' + str(len(scenarios)) + ' scenarios...', BOLD)}")
    print(col("  " + "─" * 56, DIM))

    for sc in scenarios:
        trust  = evaluate_trust(sc["context"])
        policy = evaluate_policy(trust, sc["context"])

        # Compare against expected (use policy-level for override cases)
        ok = (
            policy["trust_level"] == sc["expected_trust_level"] and
            policy["action"]      == sc["expected_action"]      and
            policy["target"]      == sc["expected_target"]
        )
        status = col("  ✔ PASS", GREEN) if ok else col("  ✘ FAIL", RED)
        if ok:
            passed += 1

        print(f"\n  {col(sc['id'], CYAN)}  {sc['name']}")
        print(status)
        print_result(trust, policy)
        print(col("  " + "─" * 56, DIM))

    total = len(scenarios)
    summary_col = GREEN if passed == total else (YELLOW if passed >= total // 2 else RED)
    print(f"\n  {col(f'Results: {passed}/{total} passed', summary_col + BOLD)}\n")

# ── Option 2: Custom evaluation ───────────────────────────────────────────────
CHOICES = {
    "user_role":         ["admin", "developer", "tester", "guest", "unknown"],
    "location":          ["office", "trusted", "home", "untrusted", "blacklisted"],
    "device_status":     ["secure", "partially_secure", "insecure", "compromised"],
    "time_context":      ["working_hours", "extended_hours", "off_hours", "holiday"],
    "network_condition": ["corporate_lan", "corporate_vpn", "home_network", "public_wifi", "unknown", "tor_proxy"],
}

def pick(label, options):
    print(f"\n  {col(label, BOLD)}")
    for i, opt in enumerate(options, 1):
        print(f"    [{i}] {opt}")
    while True:
        raw = input(col("  → ", CYAN)).strip()
        if raw.isdigit() and 1 <= int(raw) <= len(options):
            return options[int(raw) - 1]
        print(col("  Invalid choice, try again.", RED))

def run_custom():
    print(f"\n  {col('Custom Trust Evaluation', BOLD)}")
    print(col("  " + "─" * 40, DIM))
    ctx = {factor: pick(factor.replace("_", " ").title(), opts) for factor, opts in CHOICES.items()}
    trust  = evaluate_trust(ctx)
    policy = evaluate_policy(trust, ctx)
    print(col("\n  " + "─" * 56, DIM))
    print_result(trust, policy, name="Your Evaluation Result")
    print(col("  " + "─" * 56, DIM))
    print()

# ── Option 3 & 4: Built-in self-tests ────────────────────────────────────────
def run_trust_selftest():
    print(f"\n  {col('Trust Engine — 3 built-in cases', BOLD)}\n")
    cases = [
        ("Admin · office · secure · working_hours · corporate_lan",
         {"user_role":"admin","location":"office","device_status":"secure",
          "time_context":"working_hours","network_condition":"corporate_lan"}),
        ("Developer · untrusted · partially_secure · working_hours · public_wifi",
         {"user_role":"developer","location":"untrusted","device_status":"partially_secure",
          "time_context":"working_hours","network_condition":"public_wifi"}),
        ("Unknown · untrusted · insecure · off_hours · unknown",
         {"user_role":"unknown","location":"untrusted","device_status":"insecure",
          "time_context":"off_hours","network_condition":"unknown"}),
    ]
    for name, ctx in cases:
        trust  = evaluate_trust(ctx)
        policy = evaluate_policy(trust, ctx)
        print_result(trust, policy, name=name)
        print(col("  " + "─" * 56, DIM))
    print()

def run_policy_selftest():
    print(f"\n  {col('Policy Engine — 5 override cases', BOLD)}\n")
    cases = [
        ("Admin · office · secure · working_hours · corporate_lan  [expect HIGH/ALLOW]",
         {"user_role":"admin","location":"office","device_status":"secure","time_context":"working_hours","network_condition":"corporate_lan"}),
        ("Developer · untrusted · partially_secure · working_hours · public_wifi  [expect MEDIUM/RESTRICT]",
         {"user_role":"developer","location":"untrusted","device_status":"partially_secure","time_context":"working_hours","network_condition":"public_wifi"}),
        ("Unknown · untrusted · insecure · off_hours · unknown  [expect LOW/BLOCK]",
         {"user_role":"unknown","location":"untrusted","device_status":"insecure","time_context":"off_hours","network_condition":"unknown"}),
        ("Admin · trusted · secure · working_hours · tor_proxy  [RULE-003 → BLOCK]",
         {"user_role":"admin","location":"trusted","device_status":"secure","time_context":"working_hours","network_condition":"tor_proxy"}),
        ("Admin · office · secure · off_hours · corporate_vpn  [RULE-004 → cap MEDIUM]",
         {"user_role":"admin","location":"office","device_status":"secure","time_context":"off_hours","network_condition":"corporate_vpn"}),
    ]
    for name, ctx in cases:
        trust  = evaluate_trust(ctx)
        policy = evaluate_policy(trust, ctx)
        print_result(trust, policy, name=name)
        print(col("  " + "─" * 56, DIM))
    print()

# ── Main loop ─────────────────────────────────────────────────────────────────
def main():
    # Silence the INFO logging from the engines for a cleaner output
    import logging
    logging.getLogger().setLevel(logging.WARNING)

    print_header()

    while True:
        print_menu()
        choice = input(col("  Enter choice: ", CYAN)).strip()
        print()

        if   choice == "1": run_all_scenarios()
        elif choice == "2": run_custom()
        elif choice == "3": run_trust_selftest()
        elif choice == "4": run_policy_selftest()
        elif choice == "0":
            print(col("  Bye!\n", DIM))
            break
        else:
            print(col("  Invalid choice — enter 0–4\n", RED))

if __name__ == "__main__":
    main()
