# CTA Route Intelligence

CTA Route Intelligence is an offline, interactive decision-support MVP for transit planning. Its demonstration case compares the published **6:22 AM** Route 11 northbound departure at Western Brown Line with a team-proposed **6:20 AM** scenario. It is a planning aid, not an automatic approval system.

## What is included

- Executive operations overview with passenger, schedule, and reliability KPIs
- Timetable scenario lab with weighted wait simulation and 6:15–6:30 sensitivity analysis
- Service reliability analytics with configurable early/on-time/late rules
- Group-level passenger impacts, risk register, and evidence thresholds
- Explainable decision center, readiness checklist, governance timeline, and CSV/HTML/JSON exports
- Validated arrival uploads and explicit unserved-passenger handling
- Automated coverage of required calculations and edge cases

## Install and run

Python 3.11+ is recommended. From this folder on Windows PowerShell or WSL2:

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# WSL2: source .venv/bin/activate
python -m pip install -r requirements.txt
streamlit run app.py
```

The app needs no API key and makes no network calls after its packages are installed.

## Data sources and provenance

| File | Meaning | Label |
|---|---|---|
| `route11_timetable.csv` | 6:00, 6:22, 6:40 Route 11 example | Official historical timetable, effective 2017-09-03 |
| `passenger_arrivals_*.csv` | Uniform, clustered, and rail-transfer arrival assumptions | Synthetic demonstration data |
| `gps_departures_demo.csv` | Scheduled and observed departure examples | Synthetic demonstration data |
| `rider_feedback_demo.csv` | Example public comments | Synthetic demonstration data |

The timetable is a historical case-study baseline from [CTA's Route 11 PDF](https://www.transitchicago.com/assets/1/6/bus-tt_11.pdf), not a verified current 2026 schedule. The proposed 6:20 departure is a student-team scenario. No actual pilot is claimed.

## Mathematical definitions

For passenger arrival `a`, waiting time is the first departure `d` at or after arrival:

`w(a, D) = min(d - a for d in D if d >= a)`

If there is no such departure, the passenger is marked unserved within the observation window. A weighted mean uses `sum(passenger_count × wait) / sum(passenger_count)`. Percentiles are weighted by passenger count. Passenger impact is `proposed wait − baseline wait`; a negative value is time saved.

The reliability demonstration classifies an observed departure as early when it precedes schedule, on time from schedule through the configured late threshold (five minutes by default), and late beyond it. This is a project-defined rule, not an official CTA standard.

## Data dictionary

### Timetable

| Column | Definition |
|---|---|
| `route_id`, `direction` | Route and travel direction |
| `stop_id`, `stop_name` | Stable stop key and display name |
| `trip_id` | Unique scheduled trip identifier |
| `departure_time` | Local time in `HH:MM` |
| `source_type`, `source_label` | Provenance category and description |

### Passenger arrivals

| Column | Definition |
|---|---|
| `passenger_id` | Observation identifier |
| `arrival_time` | Local arrival in `HH:MM` |
| `passenger_count` | Nonnegative observation weight |
| `passenger_group` | Optional supplied group; never inferred |
| `source_type` | Provenance category |

### GPS departures

Required columns are `scheduled_trip_id`, `scheduled_departure`, `actual_departure`, `stop_id`, `route_id`, and `observation_date`. Blank actual departures count as missing GPS records.

## Architecture

- `app.py`: Streamlit interface, navigation, visualizations, uploads, and exports
- `src/timetable.py`: parsing, chronological normalization, headways, schedule changes
- `src/simulation.py`: weighted wait simulation, comparisons, sensitivity analysis
- `src/reliability.py`: departure classification and coverage metrics
- `src/decision_engine.py`: deterministic risk and review-readiness rules
- `src/data_loader.py`: local loading and validation
- `tests/`: behavioral and boundary tests

All charts and metrics are generated from loaded data. Cached demo data avoids repeated disk reads.

## Decision rules

The engine never approves a service change. It returns one of four review states:

- **Candidate for further review** only when quantitative stop triggers are absent and every readiness item, including sponsor approval, is recorded.
- **Additional evidence required** when evidence or review items remain after sponsor approval.
- **Operational approval required** while sponsor approval is absent.
- **Do not implement under current conditions** when GPS coverage is below 50%.

Any harmed modeled riders trigger passenger-impact/equity review. GPS coverage below the team-proposed 90% target triggers more data collection. Layover safety, transfer protection, budget, accessibility, equity, and authorization remain human decisions.

## Tests

```bash
python -m pytest -q
```

Tests include the exact 6:19 and 6:21 tradeoffs, unchanged schedules, weighted means, unserved passengers, exact-departure arrivals, midnight rollover, invalid timetables, missing GPS observations, deterministic decision logic, and synthetic labeling.

## Assumptions and limitations

- Passenger-arrival and GPS datasets are synthetic and cannot establish CTA performance.
- The modeled window ends at the last provided departure; no future service is invented.
- The product does not contain operator layover, service-hour cost, accessibility audit, or actual transfer-linkage data.
- A synchronized-arrival scenario is an assumption, not measured transfer demand.
- The 90% GPS target and on-time rule are team proposals.
- Small demonstration samples are insufficient for a real service decision.

See [docs/demo_script.md](docs/demo_script.md) for the under-two-minute classroom walkthrough.

