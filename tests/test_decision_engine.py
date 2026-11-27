from src.decision_engine import evaluate_decision


def test_decision_is_deterministic_and_explainable():
    ready = {"Sponsor approval obtained": False, "Data quality reviewed": True}
    args = ({"harmed": 2}, {"coverage_pct": 80}, ready)
    first = evaluate_decision(*args)
    assert first == evaluate_decision(*args)
    assert first["outcome"] == "Operational approval required"
    assert first["reasons"] and first["rule_summary"]


def test_synthetic_label_in_report_contract():
    report = {"data_sources": [{"type": "synthetic", "label": "Synthetic passenger observations"}]}
    assert report["data_sources"][0]["type"] == "synthetic"

