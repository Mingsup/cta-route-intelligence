from __future__ import annotations

import numpy as np
import pandas as pd


REQUIRED = {"scheduled_trip_id", "scheduled_departure", "actual_departure", "stop_id", "route_id", "observation_date"}


def analyze_reliability(data: pd.DataFrame, late_threshold: float = 5) -> tuple[pd.DataFrame, dict]:
    missing = REQUIRED - set(data.columns)
    if missing:
        raise ValueError(f"GPS data missing required columns: {', '.join(sorted(missing))}")
    result = data.copy()
    total = len(result)
    result["scheduled_dt"] = pd.to_datetime(result["observation_date"].astype(str) + " " + result["scheduled_departure"].astype(str), errors="coerce")
    result["actual_dt"] = pd.to_datetime(result["observation_date"].astype(str) + " " + result["actual_departure"].astype(str), errors="coerce")
    present = result["actual_dt"].notna() & result["scheduled_dt"].notna()
    result["delay_minutes"] = (result["actual_dt"] - result["scheduled_dt"]).dt.total_seconds() / 60
    result["status"] = np.select([result["delay_minutes"] < 0, result["delay_minutes"] > late_threshold], ["Early", "Late"], default="On time")
    result.loc[~present, "status"] = "Missing"
    valid = result[present]
    result["actual_headway"] = result.sort_values("actual_dt").groupby(["observation_date", "route_id", "stop_id"])["actual_dt"].diff().dt.total_seconds() / 60
    denom = len(valid)
    metrics = {
        "records": total, "missing_pct": 100 * (total - denom) / total if total else np.nan,
        "coverage_pct": 100 * denom / total if total else np.nan,
        "early_pct": 100 * (valid["status"] == "Early").mean() if denom else np.nan,
        "on_time_pct": 100 * (valid["status"] == "On time").mean() if denom else np.nan,
        "mean_delay": float(valid["delay_minutes"].mean()) if denom else np.nan,
        "median_delay": float(valid["delay_minutes"].median()) if denom else np.nan,
        "p90_delay": float(valid["delay_minutes"].quantile(.9)) if denom else np.nan,
        "threshold": late_threshold,
    }
    return result, metrics

