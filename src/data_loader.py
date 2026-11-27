from __future__ import annotations

from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def load_demo_data(name: str) -> pd.DataFrame:
    path = ROOT / "data" / name
    if not path.exists():
        raise FileNotFoundError(f"Demo dataset not found: {name}")
    return pd.read_csv(path)


def validate_timetable(df: pd.DataFrame) -> pd.DataFrame:
    required = {"route_id", "direction", "stop_id", "stop_name", "trip_id", "departure_time", "source_type", "source_label"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Timetable is missing: {', '.join(sorted(missing))}")
    if df["trip_id"].duplicated().any():
        raise ValueError("Timetable contains duplicate trip identifiers.")
    parsed = pd.to_datetime(df["departure_time"], format="%H:%M", errors="coerce")
    if parsed.isna().any():
        raise ValueError("Departure times must use HH:MM format.")
    return df


def validate_arrivals(df: pd.DataFrame) -> pd.DataFrame:
    if "arrival_time" not in df:
        raise ValueError("Arrival data requires an 'arrival_time' column.")
    parsed = pd.to_datetime(df["arrival_time"], format="%H:%M", errors="coerce")
    if parsed.isna().any():
        raise ValueError("Arrival times must use HH:MM format.")
    if "passenger_count" in df:
        counts = pd.to_numeric(df["passenger_count"], errors="coerce")
        if counts.isna().any() or (counts < 0).any():
            raise ValueError("Passenger counts must be nonnegative numbers.")
    else:
        df = df.assign(passenger_count=1)
    return df

