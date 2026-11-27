from __future__ import annotations


def evaluate_decision(comparison: dict, reliability: dict, readiness: dict, min_coverage: float = 90) -> dict:
    reasons, requirements = [], []
    if reliability.get("coverage_pct", 0) < min_coverage:
        reasons.append(f"GPS coverage is below the team-proposed {min_coverage:.0f}% target.")
        requirements.append("Collect sufficient GPS observations")
    if comparison.get("harmed", 0) > 0:
        reasons.append(f"{comparison['harmed']:.0f} weighted riders are harmed in the modeled sample.")
        requirements.append("Complete passenger impact and equity review")
    missing = [label for label, done in readiness.items() if not done]
    if missing:
        requirements.extend(missing)
    if not readiness.get("Sponsor approval obtained", False):
        outcome = "Operational approval required"
    elif reasons or missing:
        outcome = "Additional evidence required"
    else:
        outcome = "Candidate for further review"
    if reliability.get("coverage_pct", 0) < 50:
        outcome = "Do not implement under current conditions"
    return {"outcome": outcome, "reasons": reasons or ["No quantitative stop trigger was detected."],
            "requirements": list(dict.fromkeys(requirements)),
            "rule_summary": "No schedule is automatically approved; evidence, equity, operations, and sponsor review are required."}


def risk_register(coverage_pct: float, observations: float, harmed: float) -> list[dict]:
    return [
        {"Risk": "Unsafe operator layover", "Severity": "Critical", "Evidence": "Human review required", "Trigger": "Operations flags unsafe layover", "Action": "Pause change and restore approved departure", "Owner": "Operations", "Status": "Review required", "Type": "Human"},
        {"Risk": "Loss of essential transfer", "Severity": "High", "Evidence": "Transfer data unavailable", "Trigger": "Potential connection loss", "Action": "Investigate and escalate", "Owner": "Service Planning", "Status": "Insufficient evidence", "Type": "Human"},
        {"Risk": "Insufficient GPS coverage", "Severity": "High", "Evidence": f"Coverage {coverage_pct:.1f}%", "Trigger": "Coverage < 90%", "Action": "Hold evaluation", "Owner": "Data Team", "Status": "Triggered" if coverage_pct < 90 else "Clear", "Type": "Automated"},
        {"Risk": "Service-hour budget overrun", "Severity": "High", "Evidence": "Cost data unavailable", "Trigger": "Budget exceeds authorization", "Action": "Sponsor review", "Owner": "Finance", "Status": "Review required", "Type": "Human"},
        {"Risk": "Unequal passenger impacts", "Severity": "High", "Evidence": f"{harmed:.0f} weighted riders harmed", "Trigger": "Material group disparity", "Action": "Require equity review", "Owner": "Equity Lead", "Status": "Triggered" if harmed else "Monitor", "Type": "Mixed"},
        {"Risk": "Insufficient observations", "Severity": "Medium", "Evidence": f"{observations:.0f} weighted observations", "Trigger": "Sample below 30", "Action": "Collect more evidence", "Owner": "Data Team", "Status": "Triggered" if observations < 30 else "Clear", "Type": "Automated"},
    ]

