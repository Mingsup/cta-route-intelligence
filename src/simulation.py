from __future__ import annotations

from datetime import datetime, timedelta
import numpy as np
import pandas as pd

from .timetable import normalize_departures, parse_time, replace_departure


def _align_arrival(value: str | datetime, departures: list[datetime]) -> datetime:
    arrival = parse_time(value)
    arrival = arrival.replace(year=departures[0].year, month=departures[0].month, day=departures[0].day)
    # An early-clock arrival belongs after a late-night first departure.
    if departures[0].hour >= 18 and arrival.hour < 12:
        arrival += timedelta(days=1)
    return arrival


def simulate_waits(arrivals: pd.DataFrame, departure_values, weight_col: str = "passenger_count") -> pd.DataFrame:
    if "arrival_time" not in arrivals:
        raise ValueError("Arrival data requires an 'arrival_time' column.")
    departures = normalize_departures(departure_values)
    result = arrivals.copy()
    if weight_col not in result:
        result[weight_col] = 1
    weights = pd.to_numeric(result[weight_col], errors="coerce")
    if weights.isna().any() or (weights < 0).any():
        raise ValueError("Passenger counts must be nonnegative numbers.")
    waits, next_buses = [], []
    for value in result["arrival_time"]:
        arrival = _align_arrival(value, departures)
        next_bus = next((d for d in departures if d >= arrival), None)
        waits.append(np.nan if next_bus is None else (next_bus - arrival).total_seconds() / 60)
        next_buses.append(None if next_bus is None else next_bus.strftime("%H:%M"))
    result["passenger_count"] = weights
    result["wait_minutes"] = waits
    result["next_departure"] = next_buses
    result["served"] = result["wait_minutes"].notna()
    return result


def weighted_percentile(values, weights, percentile: float) -> float:
    values, weights = np.asarray(values, float), np.asarray(weights, float)
    mask = np.isfinite(values) & np.isfinite(weights) & (weights > 0)
    if not mask.any():
        return float("nan")
    order = np.argsort(values[mask])
    vals, wts = values[mask][order], weights[mask][order]
    cutoff = percentile / 100 * wts.sum()
    return float(vals[np.searchsorted(np.cumsum(wts), cutoff, side="left")])


def wait_metrics(simulated: pd.DataFrame) -> dict:
    served = simulated[simulated["served"] & (simulated["passenger_count"] > 0)]
    total_observed = float(simulated["passenger_count"].sum())
    served_weight = float(served["passenger_count"].sum())
    if served.empty:
        return {"observations": total_observed, "served": 0, "unserved": total_observed, "average": np.nan,
                "median": np.nan, "p90": np.nan, "maximum": np.nan, "over_15_pct": np.nan}
    waits, weights = served["wait_minutes"], served["passenger_count"]
    return {
        "observations": total_observed, "served": served_weight, "unserved": total_observed - served_weight,
        "average": float(np.average(waits, weights=weights)),
        "median": weighted_percentile(waits, weights, 50),
        "p90": weighted_percentile(waits, weights, 90), "maximum": float(waits.max()),
        "over_15_pct": float(100 * weights[waits > 15].sum() / served_weight),
    }


def compare_schedules(arrivals: pd.DataFrame, baseline, proposed) -> tuple[pd.DataFrame, dict]:
    base = simulate_waits(arrivals, baseline).rename(columns={"wait_minutes": "baseline_wait", "served": "baseline_served", "next_departure": "baseline_bus"})
    prop = simulate_waits(arrivals, proposed)
    result = base.copy()
    result["proposed_wait"] = prop["wait_minutes"]
    result["proposed_served"] = prop["served"]
    result["proposed_bus"] = prop["next_departure"]
    comparable = result["baseline_served"] & result["proposed_served"]
    result["change_minutes"] = np.where(comparable, result["proposed_wait"] - result["baseline_wait"], np.nan)
    w = result["passenger_count"]
    helped = comparable & (result["change_minutes"] < 0)
    harmed = comparable & (result["change_minutes"] > 0)
    metrics = {
        "baseline": wait_metrics(base.rename(columns={"baseline_wait": "wait_minutes", "baseline_served": "served"})),
        "proposed": wait_metrics(prop),
        "helped": float(w[helped].sum()), "harmed": float(w[harmed].sum()),
        "unchanged": float(w[comparable & (result["change_minutes"] == 0)].sum()),
        "total_passenger_minutes_change": float((result.loc[comparable, "change_minutes"] * w[comparable]).sum()),
        "average_change": float(np.average(result.loc[comparable, "change_minutes"], weights=w[comparable])) if comparable.any() and w[comparable].sum() else np.nan,
    }
    return result, metrics


def sensitivity_analysis(arrivals: pd.DataFrame, baseline, index: int, candidates=range(15, 31)) -> pd.DataFrame:
    rows = []
    for minute in candidates:
        time = f"06:{minute:02d}"
        proposed = replace_departure(baseline, index, time)
        impact, metrics = compare_schedules(arrivals, baseline, proposed)
        rows.append({"departure_time": time, "average_wait": metrics["proposed"]["average"],
                     "p90_wait": metrics["proposed"]["p90"], "helped": metrics["helped"],
                     "harmed": metrics["harmed"],
                     "harmed_over_5": float(impact.loc[impact["change_minutes"] > 5, "passenger_count"].sum())})
    return pd.DataFrame(rows)

