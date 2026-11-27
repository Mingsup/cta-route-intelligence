import pandas as pd
import pytest
from src.simulation import compare_schedules, simulate_waits, wait_metrics

BASE = ["06:00", "06:22", "06:40"]
PROP = ["06:00", "06:20", "06:40"]


@pytest.mark.parametrize("arrival,base,prop", [("06:19", 3, 1), ("06:21", 1, 19), ("06:20", 2, 0)])
def test_required_wait_cases(arrival, base, prop):
    df = pd.DataFrame({"arrival_time": [arrival]})
    assert simulate_waits(df, BASE).iloc[0].wait_minutes == base
    assert simulate_waits(df, PROP).iloc[0].wait_minutes == prop


def test_unchanged_schedule_zero_difference():
    impact, metrics = compare_schedules(pd.DataFrame({"arrival_time": ["06:19"]}), BASE, BASE)
    assert impact.iloc[0].change_minutes == 0
    assert metrics["total_passenger_minutes_change"] == 0


def test_weighted_mean():
    df = pd.DataFrame({"arrival_time": ["06:19", "06:21"], "passenger_count": [3, 1]})
    assert wait_metrics(simulate_waits(df, BASE))["average"] == 2.5


def test_no_future_departure_is_unserved():
    result = simulate_waits(pd.DataFrame({"arrival_time": ["06:41"]}), BASE)
    assert not result.iloc[0].served
    assert pd.isna(result.iloc[0].wait_minutes)


def test_exact_departure_zero_wait():
    assert simulate_waits(pd.DataFrame({"arrival_time": ["06:22"]}), BASE).iloc[0].wait_minutes == 0

