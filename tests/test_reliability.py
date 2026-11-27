import pandas as pd
from src.reliability import analyze_reliability


def test_missing_gps_counted():
    df = pd.DataFrame({
        "scheduled_trip_id": ["a", "b"], "scheduled_departure": ["06:00", "06:10"],
        "actual_departure": ["06:01", None], "stop_id": ["s", "s"], "route_id": ["11", "11"],
        "observation_date": ["2026-01-01", "2026-01-01"]})
    _, metrics = analyze_reliability(df)
    assert metrics["missing_pct"] == 50
    assert metrics["coverage_pct"] == 50

