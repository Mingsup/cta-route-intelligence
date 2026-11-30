from __future__ import annotations

from datetime import date
from pathlib import Path
import html
import json
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.data_loader import load_demo_data, validate_arrivals, validate_timetable
from src.decision_engine import evaluate_decision, risk_register
from src.reliability import analyze_reliability
from src.simulation import compare_schedules, sensitivity_analysis, simulate_waits, wait_metrics
from src.timetable import headways, normalize_departures, replace_departure

st.set_page_config(page_title="CTA Route Intelligence", page_icon="◉", layout="wide", initial_sidebar_state="expanded")

st.markdown("""
<style>
:root {--blue:#2563a6;--teal:#16867a;--orange:#c96b22;--red:#b6423c;--gray:#667085;--line:#d9e0e7;}
.stApp {background:#f6f8fa;color:#182230}
[data-testid="stSidebar"] {background:#ffffff;border-right:1px solid #d9e0e7}
[data-testid="stSidebar"] h1,[data-testid="stSidebar"] h2,[data-testid="stSidebar"] h3,[data-testid="stSidebar"] p,[data-testid="stSidebar"] label,[data-testid="stSidebar"] span {color:#344054!important;opacity:1!important}
[data-testid="stSidebar"] [role="radiogroup"] label {color:#344054!important;font-weight:520}
[data-testid="stSidebar"] [data-baseweb="radio"] div {opacity:1!important}
[data-testid="stSidebar"] [data-baseweb="select"]>div {background:#f8fafc!important;border-color:#aeb7c1!important;opacity:1!important}
[data-testid="stSidebar"] [data-baseweb="select"] * {color:#344054!important;opacity:1!important}
[data-testid="stSidebar"] button {color:#ffffff!important;background:#2563a6!important;border-color:#2563a6!important}
[data-testid="stSidebar"] button * {color:#ffffff!important}
[data-testid="stSidebar"] hr {border-color:#d0d7de!important}
.block-container {padding-top:1.25rem;max-width:1440px}
h1,h2,h3 {letter-spacing:-.015em;color:#182230}.hero {padding:18px 4px 16px;border-bottom:2px solid #d9e0e7;margin-bottom:14px}
.eyebrow {color:#2563a6;font-size:.75rem;font-weight:750;letter-spacing:.08em;text-transform:uppercase}.hero h1{margin:.25rem 0;font-size:1.85rem;line-height:1.25}.hero p{color:#52606d;margin:0;font-size:.95rem}
.metric-card {background:#ffffff;border:1px solid #d9e0e7;border-radius:7px;padding:14px 15px;min-height:104px}
.metric-label{font-size:.72rem;color:#667085;text-transform:uppercase;letter-spacing:.05em}.metric-value{font-size:1.55rem;font-weight:720;margin:.18rem 0;color:#182230}.metric-note{font-size:.76rem;color:#52606d;line-height:1.35}
.provenance {border-left:4px solid #2563a6;background:#edf4fb;padding:10px 14px;border-radius:4px;color:#344054;font-size:.84rem;margin-bottom:12px}
.verdict {padding:16px;border-radius:7px;border:1px solid #e4b06f;background:#fff8ed}
.insight {background:#ffffff;border:1px solid #d9e0e7;border-left:4px solid #16867a;padding:12px 14px;border-radius:5px;margin:10px 0 16px;color:#344054}
[data-testid="stMetric"] {background:#ffffff;border:1px solid #d9e0e7;padding:12px;border-radius:7px}
[data-testid="stDataFrame"] {border:1px solid #d9e0e7;border-radius:6px;overflow:hidden}
.stButton>button,.stDownloadButton>button {border-radius:5px;border:1px solid #2563a6;font-weight:650}
[data-testid="stPlotlyChart"] {background:#ffffff;border:1px solid #e2e7ec;border-radius:6px;padding:4px}
</style>
""", unsafe_allow_html=True)

BLUE, TEAL, ORANGE, RED, MUTED = "#2563a6", "#16867a", "#c96b22", "#b6423c", "#7a8491"


def chart_style(fig, height=330):
    fig.update_layout(height=height, margin=dict(l=18, r=18, t=52, b=28), paper_bgcolor="#ffffff", plot_bgcolor="#ffffff", font_color="#344054", legend_title_text="", title_font_size=16, hoverlabel=dict(bgcolor="#ffffff", font_color="#182230"))
    fig.update_xaxes(gridcolor="#e7ebef", zerolinecolor="#cfd6dd", linecolor="#aeb7c1", ticks="outside", title_standoff=12)
    fig.update_yaxes(gridcolor="#e7ebef", zerolinecolor="#cfd6dd", linecolor="#aeb7c1", ticks="outside", title_standoff=12)
    return fig


def cards(items):
    cols = st.columns(len(items))
    for col, (label, value, note) in zip(cols, items):
        col.markdown(f'<div class="metric-card"><div class="metric-label">{label}</div><div class="metric-value">{value}</div><div class="metric-note">{note}</div></div>', unsafe_allow_html=True)


@st.cache_data
def demos():
    return {
        "Uniform arrivals": load_demo_data("passenger_arrivals_uniform.csv"),
        "Morning peak / clustered": load_demo_data("passenger_arrivals_peak.csv"),
        "Rail-transfer synchronized": load_demo_data("passenger_arrivals_transfer.csv"),
    }


@st.cache_data
def timetable_demo(): return validate_timetable(load_demo_data("route11_timetable.csv"))


@st.cache_data
def gps_demo(): return load_demo_data("gps_departures_demo.csv")


def fmt(value, suffix="", digits=1):
    return "—" if pd.isna(value) else f"{value:.{digits}f}{suffix}"


def timeline_figure(baseline, proposed):
    rows = []
    for label, departs in [("Published baseline", baseline), ("Proposed scenario", proposed)]:
        for i, d in enumerate(departs, 1): rows.append({"Schedule": label, "Departure": d, "Trip": f"Bus {i}"})
    frame = pd.DataFrame(rows)
    fig = px.scatter(frame, x="Departure", y="Schedule", color="Schedule", text="Trip", color_discrete_map={"Published baseline": BLUE, "Proposed scenario": TEAL})
    fig.update_traces(marker_size=16, textposition="top center")
    fig.update_xaxes(title="Departure time")
    fig.update_yaxes(title="")
    return chart_style(fig, 270)


if "proposed_minute" not in st.session_state: st.session_state.proposed_minute = 20
if "scenario_name" not in st.session_state: st.session_state.scenario_name = "Rail-transfer synchronized"

TRANSFER_LAB = "Five-Line Transfer Lab"
if "workspace" not in st.session_state:
    st.session_state.workspace = TRANSFER_LAB if st.query_params.get("lab") == "transfers" else "Operations Overview"


def open_transfer_lab():
    st.session_state.workspace = TRANSFER_LAB


with st.sidebar:
    st.markdown("### ◉ CTA Route Intelligence")
    st.caption("Decision support • classroom MVP")
    page = st.radio("Workspace", ["Operations Overview", "Timetable Scenario Lab", TRANSFER_LAB, "Service Reliability", "Equity & Risk Assessment", "Decision Center"], key="workspace", label_visibility="collapsed")
    st.divider()

if page == TRANSFER_LAB:
    st.sidebar.caption("Rail network case study · Blue, Brown, Red, Orange and Green lines")
    st.sidebar.caption("Real transfer stations · Synthetic riders and train times")
    lab_html = (Path(__file__).parent / "assets" / "five_line_transfer_lab.html").read_text(encoding="utf-8")
    if hasattr(st, "iframe"):
        st.iframe(lab_html, height="content")
    else:
        from streamlit.components.v1 import html as embed_html
        embed_html(lab_html, height=1100, scrolling=True)
    st.caption("Made by Mingrui · Special thanks to Wenjian Zhang and Yutian Jiang")
    st.stop()

with st.sidebar:
    st.selectbox("Route", ["11 — Lincoln"], disabled=True)
    st.selectbox("Direction", ["Northbound"], disabled=True)
    st.selectbox("Stop", ["Western Brown Line"], disabled=True)
    if st.button("↺ Reset demonstration", use_container_width=True):
        st.session_state.proposed_minute = 20
        st.session_state.scenario_name = "Rail-transfer synchronized"
        for k in list(st.session_state):
            if k.startswith("ready_"): st.session_state[k] = False
        st.rerun()
    st.markdown("---")
    st.markdown("<div class='eyebrow'>Data status</div>", unsafe_allow_html=True)
    st.caption("◉ Official historical timetable\n\n◆ Synthetic passenger + GPS data\n\n△ Team-proposed rules")

page_questions = {
    "Operations Overview": "What is happening on this route?",
    "Timetable Scenario Lab": "What changes if we adjust the timetable?",
    "Service Reliability": "How reliable is the actual service?",
    "Equity & Risk Assessment": "Who benefits, who loses, and what could go wrong?",
    "Decision Center": "Is there enough evidence to proceed?",
}
st.markdown(f"<div class='hero'><div class='eyebrow'>{page} · Route 11 Lincoln</div><h1>{page_questions[page]}</h1><p>Northbound at Western Brown Line · Historical schedule case study with clearly labeled synthetic evidence.</p></div>", unsafe_allow_html=True)
st.markdown("<div class='provenance'><b>Provenance:</b> departures come from a CTA timetable effective September 3, 2017. Passenger and GPS observations are synthetic. The 6:20 departure is a team scenario—not a current schedule or authorized change.</div>", unsafe_allow_html=True)

tt = timetable_demo()
baseline_strings = tt["departure_time"].tolist()
baseline = normalize_departures(baseline_strings)
proposed = replace_departure(baseline_strings, 1, f"06:{st.session_state.proposed_minute:02d}")
arrival_sets = demos()
arrivals = arrival_sets[st.session_state.scenario_name]
impact, comparison = compare_schedules(arrivals, baseline, proposed)
gps_analyzed, reliability = analyze_reliability(gps_demo())

if page == "Operations Overview":
    st.subheader("Route performance at a glance")
    base_sim = simulate_waits(arrivals, baseline)
    base_metrics = wait_metrics(base_sim)
    cards([
        ("Passenger observations", f"{base_metrics['observations']:.0f}", "Synthetic weighted sample"),
        ("Average wait", fmt(base_metrics["average"], " min"), "Modeled from published baseline"),
        ("Median wait", fmt(base_metrics["median"], " min"), "Weighted median"),
        ("90th percentile", fmt(base_metrics["p90"], " min"), "Tail experience"),
    ])
    st.write("")
    cards([
        ("Wait over 15 min", fmt(base_metrics["over_15_pct"], "%"), "Among served riders"),
        ("Avg. headway", fmt(np.mean(headways(baseline)), " min"), "Historical schedule"),
        ("Departure punctuality", fmt(reliability["on_time_pct"], "%"), "Synthetic GPS; 0–5 min late"),
        ("Data completeness", fmt(reliability["coverage_pct"], "%"), "Synthetic GPS records"),
    ])
    c1, c2 = st.columns([1.1, 1])
    with c1:
        counts = arrivals.copy(); counts["arrival_dt"] = pd.to_datetime(counts["arrival_time"], format="%H:%M")
        fig = px.bar(counts, x="arrival_dt", y="passenger_count", color="passenger_group", title="When do modeled passengers arrive?", labels={"arrival_dt":"Passenger arrival time","passenger_count":"Weighted passengers","passenger_group":"Passenger group"}, color_discrete_sequence=[BLUE, TEAL, ORANGE])
        st.plotly_chart(chart_style(fig), use_container_width=True)
    with c2: st.plotly_chart(timeline_figure(baseline, proposed), use_container_width=True)
    c3, c4 = st.columns(2)
    with c3:
        fig = px.histogram(base_sim[base_sim.served], x="wait_minutes", y="passenger_count", nbins=12, title="How long do passengers wait under the baseline?", labels={"wait_minutes":"Wait time (minutes)","passenger_count":"Weighted passengers"}, color_discrete_sequence=[BLUE])
        st.plotly_chart(chart_style(fig), use_container_width=True)
    with c4:
        hw = pd.DataFrame({"Segment": ["Bus 1→2", "Bus 2→3"] * 2, "Minutes": headways(baseline) + headways(proposed), "Schedule": ["Baseline"]*2+["Proposed"]*2})
        st.plotly_chart(chart_style(px.bar(hw, x="Segment", y="Minutes", color="Schedule", barmode="group", title="How does departure spacing change?", labels={"Minutes":"Scheduled headway (minutes)"}, color_discrete_map={"Baseline":BLUE,"Proposed":TEAL})), use_container_width=True)
    daily = gps_analyzed.groupby("observation_date", as_index=False)["delay_minutes"].mean()
    st.plotly_chart(chart_style(px.line(daily, x="observation_date", y="delay_minutes", markers=True, title="Synthetic reliability trend · mean departure delay", color_discrete_sequence=[ORANGE]), 300), use_container_width=True)

elif page == "Timetable Scenario Lab":
    top1, top2 = st.columns([1, 1])
    with top1:
        st.subheader("Scenario controls")
        source_choice = st.selectbox("Passenger arrival scenario", list(arrival_sets), key="scenario_name")
        uploaded = st.file_uploader("Or upload arrival observations (CSV)", type="csv", help="Required: arrival_time. Optional: passenger_count, passenger_group.")
        if uploaded:
            try:
                arrivals = validate_arrivals(pd.read_csv(uploaded)); impact, comparison = compare_schedules(arrivals, baseline, proposed)
                st.success("User-supplied arrival data validated.")
            except Exception as exc: st.error(str(exc))
        st.slider("Proposed middle departure", 15, 30, key="proposed_minute", format="6:%02d AM")
        proposed = replace_departure(baseline_strings, 1, f"06:{st.session_state.proposed_minute:02d}")
        impact, comparison = compare_schedules(arrivals, baseline, proposed)
        st.caption("Surrounding 6:00 and 6:40 departures remain fixed. Outcomes depend on the selected arrival distribution.")
    with top2:
        st.subheader("Published baseline")
        shown_tt = tt[["trip_id", "departure_time", "source_label"]].copy()
        st.dataframe(shown_tt, hide_index=True, use_container_width=True)
        st.markdown(f"**Proposed timetable:** 6:00 · 6:{st.session_state.proposed_minute:02d} · 6:40")
        st.markdown(f"**Headways:** {headways(proposed)[0]:.0f} / {headways(proposed)[1]:.0f} minutes")
    cards([
        ("Baseline avg.", fmt(comparison["baseline"]["average"], " min"), "Synthetic estimate"),
        ("Proposed avg.", fmt(comparison["proposed"]["average"], " min"), "Synthetic estimate"),
        ("Helped", f"{comparison['helped']:.0f}", "Weighted riders"),
        ("Harmed", f"{comparison['harmed']:.0f}", "Weighted riders"),
        ("Passenger-min change", fmt(comparison["total_passenger_minutes_change"], ""), "Negative is savings"),
    ])
    avg_delta = comparison["proposed"]["average"] - comparison["baseline"]["average"]
    avg_pct = 100 * avg_delta / comparison["baseline"]["average"] if comparison["baseline"]["average"] else np.nan
    p90_delta = comparison["proposed"]["p90"] - comparison["baseline"]["p90"]
    direction = "improvement" if avg_delta < 0 else "deterioration" if avg_delta > 0 else "no change"
    st.markdown(f"<div class='insight'><b>Immediate comparison:</b> Average wait changes by <b>{avg_delta:+.1f} minutes ({avg_pct:+.1f}%)</b>, a modeled {direction}. The 90th-percentile wait changes by <b>{p90_delta:+.1f} minutes</b>. Distributional impacts still matter: {comparison['helped']:.0f} weighted riders are helped and {comparison['harmed']:.0f} are harmed.</div>", unsafe_allow_html=True)
    comparison_table = pd.DataFrame([
        {"Measure":"Average wait (min)","Baseline":comparison["baseline"]["average"],"Proposed":comparison["proposed"]["average"],"Absolute change":avg_delta,"Percent change":avg_pct},
        {"Measure":"90th-percentile wait (min)","Baseline":comparison["baseline"]["p90"],"Proposed":comparison["proposed"]["p90"],"Absolute change":p90_delta,"Percent change":100*p90_delta/comparison["baseline"]["p90"] if comparison["baseline"]["p90"] else np.nan},
        {"Measure":"Wait over 15 minutes (%)","Baseline":comparison["baseline"]["over_15_pct"],"Proposed":comparison["proposed"]["over_15_pct"],"Absolute change":comparison["proposed"]["over_15_pct"]-comparison["baseline"]["over_15_pct"],"Percent change":np.nan},
    ])
    st.dataframe(comparison_table.style.format({"Baseline":"{:.1f}","Proposed":"{:.1f}","Absolute change":"{:+.1f}","Percent change":"{:+.1f}%"}), hide_index=True, use_container_width=True)
    st.plotly_chart(timeline_figure(baseline, proposed), use_container_width=True)
    c1, c2 = st.columns(2)
    melted = impact.melt(id_vars=["passenger_id", "passenger_count"], value_vars=["baseline_wait", "proposed_wait"], var_name="Schedule", value_name="Wait")
    with c1:
        st.plotly_chart(chart_style(px.histogram(melted, x="Wait", y="passenger_count", color="Schedule", barmode="overlay", title="How does the waiting-time distribution shift?", labels={"Wait":"Wait time (minutes)","passenger_count":"Weighted passengers"}, color_discrete_sequence=[BLUE,TEAL])), use_container_width=True)
    with c2:
        colors = [TEAL if x < 0 else RED if x > 0 else MUTED for x in impact.change_minutes.fillna(0)]
        fig = go.Figure(go.Bar(x=impact["passenger_id"], y=impact["change_minutes"], marker_color=colors))
        fig.update_layout(title="Per-observation impact · proposed minus baseline", yaxis_title="Wait change (minutes)")
        st.plotly_chart(chart_style(fig), use_container_width=True)
    st.subheader("Required passenger tradeoff")
    exact = pd.DataFrame({"passenger_id":["Arrives 6:19","Arrives 6:21"],"arrival_time":["06:19","06:21"],"passenger_count":[1,1]})
    demo_impact, _ = compare_schedules(exact, baseline, normalize_departures(["06:00","06:20","06:40"]))
    st.dataframe(demo_impact[["passenger_id","baseline_wait","proposed_wait","change_minutes"]].rename(columns={"change_minutes":"proposed_minus_baseline"}), hide_index=True, use_container_width=True)
    st.caption("6:19 saves 2 minutes; 6:21 waits 18 minutes longer. An even 20/20 schedule does not help every passenger.")
    st.subheader("Sensitivity analysis")
    sensitivity = sensitivity_analysis(arrivals, baseline_strings, 1)
    fig = px.line(sensitivity, x="departure_time", y="average_wait", markers=True, title="Which departure times reduce average wait—and at what cost?", labels={"departure_time":"Proposed middle departure","average_wait":"Average wait (minutes)"}, color_discrete_sequence=[TEAL])
    fig.add_trace(go.Bar(x=sensitivity.departure_time, y=sensitivity.harmed_over_5, name="Riders harmed >5 min", opacity=.28, yaxis="y2", marker_color=RED))
    fig.update_layout(yaxis2=dict(overlaying="y", side="right", title="Weighted riders harmed >5 min"))
    st.plotly_chart(chart_style(fig, 390), use_container_width=True)
    st.info("The lowest average is an analytical observation—not an automatic recommendation. Tail impacts, transfers, operations, equity, and approvals still matter.")
    st.button("Next case: Five-Line Transfer Lab →", on_click=open_transfer_lab)

elif page == "Service Reliability":
    threshold = st.slider("Project-defined late threshold (minutes)", 1, 10, 5)
    upload_gps = st.file_uploader("Upload GPS departure observations", type="csv")
    gps_source = gps_demo()
    if upload_gps:
        try: gps_source = pd.read_csv(upload_gps)
        except Exception as exc: st.error(f"Could not read file: {exc}")
    try: gps_analyzed, reliability = analyze_reliability(gps_source, threshold)
    except Exception as exc: st.error(str(exc)); st.stop()
    st.caption(f"Demonstration rule: early = before schedule; on time = schedule through {threshold} minutes late; late = more than {threshold} minutes late. This is not presented as CTA's official standard.")
    cards([("On-time rate",fmt(reliability['on_time_pct'],'%'),"Valid observations"),("Early rate",fmt(reliability['early_pct'],'%'),"Before schedule"),("Mean delay",fmt(reliability['mean_delay'],' min'),"Synthetic GPS"),("P90 delay",fmt(reliability['p90_delay'],' min'),"Synthetic GPS"),("GPS coverage",fmt(reliability['coverage_pct'],'%'),"Missing records explicit")])
    c1,c2 = st.columns(2)
    with c1:
        valid = gps_analyzed.dropna(subset=["actual_dt"])
        timeline = valid.melt(id_vars=["scheduled_trip_id","observation_date"], value_vars=["scheduled_dt","actual_dt"], var_name="Type",value_name="Departure")
        st.plotly_chart(chart_style(px.scatter(timeline,x="Departure",y="scheduled_trip_id",color="Type",title="Scheduled vs. actual departures",color_discrete_sequence=[BLUE,ORANGE])),use_container_width=True)
    with c2: st.plotly_chart(chart_style(px.histogram(valid,x="delay_minutes",color="status",title="How are departure delays distributed?",labels={"delay_minutes":"Departure delay (minutes)","count":"Records"},color_discrete_map={"Early":TEAL,"On time":BLUE,"Late":RED})),use_container_width=True)
    c3,c4 = st.columns(2)
    with c3:
        status = gps_analyzed.status.value_counts().rename_axis("Status").reset_index(name="Records")
        st.plotly_chart(chart_style(px.bar(status,x="Status",y="Records",color="Status",title="How many departures are early, on time, late, or missing?",color_discrete_map={"Early":TEAL,"On time":BLUE,"Late":RED,"Missing":MUTED})),use_container_width=True)
    with c4: st.plotly_chart(chart_style(px.box(valid,x="observation_date",y="actual_headway",title="Actual headway variability",color_discrete_sequence=[ORANGE])),use_container_width=True)
    st.dataframe(gps_analyzed[["observation_date","scheduled_trip_id","scheduled_departure","actual_departure","delay_minutes","status","actual_headway"]],hide_index=True,use_container_width=True)

elif page == "Equity & Risk Assessment":
    st.subheader("Passenger impact and group comparison")
    cards([("Helped",f"{comparison['helped']:.0f}","Weighted modeled riders"),("Harmed",f"{comparison['harmed']:.0f}","Weighted modeled riders"),("Avg. wait change",fmt(comparison['average_change'],' min'),"Proposed minus baseline"),("P90 change",fmt(comparison['proposed']['p90']-comparison['baseline']['p90'],' min'),"Synthetic estimate"),("Missed connections","Unavailable","No actual transfer linkage")])
    if "passenger_group" in impact:
        groups=[]
        for name, group in impact.groupby("passenger_group"):
            comparable=group.dropna(subset=["change_minutes"]); w=comparable.passenger_count
            groups.append({"Passenger group":name,"Weighted riders":w.sum(),"Average change":np.average(comparable.change_minutes,weights=w) if w.sum() else np.nan,"Helped":w[comparable.change_minutes<0].sum(),"Harmed":w[comparable.change_minutes>0].sum()})
        st.dataframe(pd.DataFrame(groups),hide_index=True,use_container_width=True)
    st.caption("Groups come only from supplied labels. The platform does not infer demographics from timestamps or counts.")
    st.subheader("Operational risk register")
    risks=pd.DataFrame(risk_register(reliability["coverage_pct"],comparison["baseline"]["observations"],comparison["harmed"]))
    st.dataframe(risks,hide_index=True,use_container_width=True,column_config={"Status":st.column_config.TextColumn("Status",help="Automated or human-review state")})
    st.warning("90% GPS coverage is a team-proposed evaluation target, not an official CTA requirement. Layover safety, budget, accessibility, and transfer protection require human review.")

elif page == "Decision Center":
    st.subheader("Readiness and governance")
    labels=["Data quality reviewed","Operational feasibility reviewed","Rider feedback collected","Accessibility and equity reviewed","Sponsor approval obtained"]
    cols=st.columns(2)
    readiness={}
    for i,label in enumerate(labels): readiness[label]=cols[i%2].checkbox(label,key=f"ready_{i}")
    decision=evaluate_decision(comparison,reliability,readiness)
    st.markdown(f"<div class='verdict'><div class='eyebrow'>Review readiness</div><h2>{decision['outcome']}</h2><p>{decision['rule_summary']}</p></div>",unsafe_allow_html=True)
    c1,c2=st.columns(2)
    with c1:
        st.markdown("#### Why this result")
        for reason in decision["reasons"]: st.write(f"• {reason}")
    with c2:
        st.markdown("#### Still required")
        if decision["requirements"]:
            for req in decision["requirements"]: st.write(f"• {req}")
        else: st.write("• Continue formal human review; this tool does not grant approval.")
    score=pd.DataFrame([
        ["Average waiting time",comparison["baseline"]["average"],comparison["proposed"]["average"],"Synthetic passenger model"],
        ["90th-percentile wait",comparison["baseline"]["p90"],comparison["proposed"]["p90"],"Synthetic passenger model"],
        ["Passenger-minute impact",0,comparison["total_passenger_minutes_change"],"Synthetic passenger model"],
        ["Harmed riders",0,comparison["harmed"],"Synthetic passenger model"],
        ["Headway spread",max(headways(baseline))-min(headways(baseline)),max(headways(proposed))-min(headways(proposed)),"Historical schedule + team scenario"],
        ["GPS coverage",reliability["coverage_pct"],reliability["coverage_pct"],"Synthetic GPS"],
    ],columns=["Measure","Baseline","Proposed","Provenance"])
    st.subheader("Scenario scorecard")
    st.dataframe(score,hide_index=True,use_container_width=True)
    st.subheader("12-week proposed pilot workflow")
    workflow=pd.DataFrame({"Period":["Weeks 1–2","Weeks 3–4","Weeks 5–6","Week 6 gate","Weeks 7–10","Weeks 11–12","Week 12 gate"],"Activity":["Data audit","Baseline observations","Community consultation + operations review","Sponsor: controlled pilot, revise, or retain baseline","Authorized trial and monitoring","Evaluation","Continue, revise, or restore"]})
    st.dataframe(workflow,hide_index=True,use_container_width=True)
    report={
        "product":"CTA Route Intelligence","evaluation_date":str(date.today()),"route":"11 Lincoln","direction":"Northbound","stop":"Western Brown Line",
        "baseline_departures":baseline_strings,"proposed_departures":[d.strftime("%H:%M") for d in proposed],"decision":decision,
        "metrics":comparison,"reliability":reliability,"readiness":readiness,
        "data_sources":[{"type":"official historical","label":"CTA timetable effective 2017-09-03"},{"type":"synthetic","label":st.session_state.scenario_name+" passenger observations"},{"type":"synthetic","label":"GPS departure demonstrations"},{"type":"proposed rule","label":"On-time and 90% coverage thresholds"}],
        "limitations":["Not a verified current 2026 timetable.","Passenger and GPS data are synthetic demonstrations.","No operator layover, cost, accessibility, or actual transfer-linkage data.","This report does not authorize a service change."]}
    report_json=json.dumps(report,indent=2,default=lambda x: float(x) if isinstance(x,(np.floating,np.integer)) else str(x))
    html_report=f"""<!doctype html><html><head><meta charset='utf-8'><title>CTA Route Intelligence Summary</title><style>body{{font-family:Arial;max-width:900px;margin:40px auto;color:#13263a}}h1{{color:#087bbf}}table{{border-collapse:collapse;width:100%}}td,th{{border:1px solid #ccd7e1;padding:8px}}</style></head><body><h1>CTA Route Intelligence</h1><h2>{html.escape(decision['outcome'])}</h2><p><b>Evaluation date:</b> {date.today()}</p><p><b>Scenario:</b> 6:22 → 6:{st.session_state.proposed_minute:02d}</p>{score.to_html(index=False)}<h3>Assumptions and limitations</h3><ul>{''.join(f'<li>{html.escape(x)}</li>' for x in report['limitations'])}</ul><p><b>Data sources:</b> Historical CTA timetable; synthetic passenger and GPS observations; team-proposed decision rules.</p><h2>Data informs. People decide.</h2></body></html>"""
    impact_export=impact.copy(); impact_export["data_source"]="Synthetic passenger observations / team scenario"
    b1,b2,b3,b4=st.columns(4)
    b1.download_button("Scenario CSV",score.to_csv(index=False),"scenario_comparison.csv","text/csv",use_container_width=True)
    b2.download_button("Passenger impacts",impact_export.to_csv(index=False),"passenger_impacts.csv","text/csv",use_container_width=True)
    b3.download_button("Executive HTML",html_report,"executive_summary.html","text/html",use_container_width=True)
    b4.download_button("JSON report",report_json,"decision_report.json","application/json",use_container_width=True)
    st.markdown("### Data informs. People decide.")

st.caption("CTA Route Intelligence · Northwestern MSDS classroom MVP · No CTA pilot or service change is claimed.")
st.caption("Made by Mingrui · Special thanks to Wenjian Zhang and Yutian Jiang")
