import os
import requests
import streamlit as st

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")
HEADERS = {"X-User": "dashboard_user", "X-Role": "Admin"}

st.set_page_config(page_title="AI Alert Management", layout="wide")
st.title("AI Powered Alert Management - MIS Platform")
st.caption("Banking MIS alert recommendation, approval, detection, feedback, SLA, MLOps and monitoring dashboard")


def api_get(path: str, params: dict | None = None):
    r = requests.get(f"{API_BASE_URL}{path}", params=params, headers=HEADERS, timeout=30)
    r.raise_for_status()
    return r.json()


def api_post(path: str, payload: dict):
    r = requests.post(f"{API_BASE_URL}{path}", json=payload, headers=HEADERS, timeout=60)
    r.raise_for_status()
    return r.json()


def api_put(path: str):
    r = requests.put(f"{API_BASE_URL}{path}", headers=HEADERS, timeout=30)
    r.raise_for_status()
    return r.json()

page = st.sidebar.radio(
    "Navigation",
    [
        "Reports",
        "AI Recommendations",
        "Active Alerts",
        "Ingest Demo Data",
        "SLA & Operations",
        "MLOps Monitoring",
        "Model Performance",
        "Backfill & Notifications",
    ],
)

if page == "Reports":
    st.subheader("MIS Reports")
    reports = api_get("/reports")
    st.dataframe(reports, use_container_width=True)
    if reports:
        report_id = st.selectbox("Select report", [r["id"] for r in reports], format_func=lambda x: next(r["name"] for r in reports if r["id"] == x))
        kpis = api_get(f"/reports/{report_id}/kpis")
        st.subheader("KPIs")
        st.dataframe(kpis, use_container_width=True)

elif page == "AI Recommendations":
    st.subheader("Generate AI Alert Recommendation")
    reports = api_get("/reports")
    report_id = st.selectbox("Report", [r["id"] for r in reports], format_func=lambda x: next(r["name"] for r in reports if r["id"] == x))
    kpis = api_get(f"/reports/{report_id}/kpis")
    kpi_name = st.selectbox("KPI", [k["kpi_name"] for k in kpis])
    branch_id = st.text_input("Branch ID", "B001")
    channel = st.selectbox("Channel", ["Mobile", "ATM", "Branch"])
    sensitivity = st.selectbox("Sensitivity", ["low", "medium", "high"], index=1)
    method = st.selectbox("Method", ["rolling_percentile", "mean_std"])

    if st.button("Generate Recommendation"):
        payload = {
            "report_id": report_id,
            "kpi_name": kpi_name,
            "dimension_level": "branch",
            "branch_id": branch_id,
            "channel": channel,
            "sensitivity": sensitivity,
            "method": method,
        }
        rec = api_post("/alerts/recommend", payload)
        st.success("Recommendation generated")
        st.json(rec)

    st.subheader("Pending Recommendations")
    pending = api_get("/alerts/recommendations", params={"status": "pending"})
    st.dataframe(pending, use_container_width=True)
    config_id = st.number_input("Config ID to approve/reject", min_value=1, step=1)
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Approve Config"):
            st.json(api_put(f"/alerts/config/{int(config_id)}/approve"))
    with col2:
        if st.button("Reject Config"):
            st.json(api_put(f"/alerts/config/{int(config_id)}/reject"))

    st.subheader("Champion / Challenger A/B Test")
    with st.form("abtest"):
        exp_name = st.text_input("Experiment Name", "failed_tx_threshold_ab_test")
        champion_id = st.number_input("Champion Config ID", min_value=1, step=1, value=1)
        challenger_id = st.number_input("Challenger Config ID", min_value=1, step=1, value=2)
        challenger_pct = st.slider("Challenger Traffic %", 1, 50, 10)
        submitted = st.form_submit_button("Start A/B Test")
    if submitted:
        payload = {
            "name": exp_name,
            "report_id": report_id,
            "kpi_name": kpi_name,
            "champion_config_id": int(champion_id),
            "challenger_config_id": int(challenger_id),
            "champion_traffic_percent": 100 - challenger_pct,
            "challenger_traffic_percent": challenger_pct,
        }
        st.json(api_post("/alerts/ab-tests", payload))

elif page == "Active Alerts":
    st.subheader("Alert Events")
    status = st.selectbox("Status filter", ["", "open", "acknowledged", "closed"])
    params = {"status": status} if status else None
    alerts = api_get("/alerts/events", params=params)
    st.dataframe(alerts, use_container_width=True)
    alert_id = st.number_input("Alert ID", min_value=1, step=1)
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Acknowledge"):
            st.json(api_put(f"/alerts/events/{int(alert_id)}/acknowledge"))
    with col2:
        if st.button("Close"):
            st.json(api_put(f"/alerts/events/{int(alert_id)}/close"))

    st.subheader("Submit Feedback")
    feedback = st.selectbox("Feedback", ["true_alert", "false_positive", "duplicate", "not_important"])
    comment = st.text_area("Comment")
    if st.button("Submit Feedback"):
        st.json(api_post(f"/alerts/events/{int(alert_id)}/feedback", {"feedback": feedback, "comment": comment}))

elif page == "Ingest Demo Data":
    st.subheader("Ingest KPI Value")
    payload = {
        "report_id": st.number_input("Report ID", min_value=1, value=1),
        "kpi_name": st.text_input("KPI Name", "failed_transaction_count"),
        "kpi_value": st.number_input("KPI Value", value=1200.0),
        "report_date": st.text_input("Report Date", "2026-05-07"),
        "branch_id": st.text_input("Branch ID", "B001"),
        "region_id": st.text_input("Region ID", "R1"),
        "channel": st.selectbox("Channel", ["Mobile", "ATM", "Branch"]),
    }
    if st.button("Ingest and Evaluate"):
        result = api_post("/ingest/report-data", payload)
        st.success("Metric ingested")
        st.json(result)

elif page == "SLA & Operations":
    st.subheader("Alert SLA Tracking")
    st.json(api_get("/alerts/sla/summary"))
    if st.button("Refresh SLA Breaches"):
        st.json(api_post("/alerts/sla/refresh", {}))

    st.subheader("A/B Test Metrics")
    st.json(api_get("/alerts/ab-tests/metrics"))

elif page == "MLOps Monitoring":
    st.subheader("Data Drift Monitoring")
    report_id = st.number_input("Report ID", min_value=1, value=1)
    kpi_name = st.text_input("KPI Name", "failed_transaction_count")
    if st.button("Check Drift"):
        st.json(api_get("/monitoring/drift", params={"report_id": report_id, "kpi_name": kpi_name}))
    if st.button("Check All Drift Signals"):
        st.json(api_get("/monitoring/drift/all"))

    st.subheader("Drift-Aware Retraining")
    force = st.checkbox("Force retraining", value=False)
    if st.button("Run Retraining Pipeline"):
        st.json(api_post("/models/retrain", {"force": force, "trigger_type": "dashboard"}))

    st.subheader("Model Registry")
    st.dataframe(api_get("/models/status"), use_container_width=True)
    st.subheader("Retraining Runs")
    st.dataframe(api_get("/models/retraining-runs"), use_container_width=True)

elif page == "Model Performance":
    st.subheader("Feedback-Based Model Performance")
    perf = api_get("/models/performance")
    col1, col2, col3 = st.columns(3)
    col1.metric("Precision", perf.get("precision", 0))
    col2.metric("False Positive Rate", perf.get("false_positive_rate", 0))
    col3.metric("Feedback Total", perf.get("feedback_total", 0))
    st.json(perf)

    st.subheader("Confusion Matrix Proxy")
    st.caption("Anomaly feedback is unsupervised; this proxy treats true_alert as TP and false_positive/duplicate/not_important as FP.")
    counts = perf.get("counts", {})
    st.dataframe([
        {"Predicted Alert": "Alert", "Actual Feedback": "True Alert", "Count": counts.get("true_alert", 0)},
        {"Predicted Alert": "Alert", "Actual Feedback": "False Positive-like", "Count": perf.get("false_positive_like", 0)},
    ], use_container_width=True)

elif page == "Backfill & Notifications":
    st.subheader("Historical Backfill")
    csv_path = st.text_input("CSV Path", "data/sample_mis_data.csv")
    batch_id = st.text_input("Batch ID", "") or None
    if st.button("Run Historical Backfill"):
        st.json(api_post("/ops/backfill/historical", {"csv_path": csv_path, "batch_id": batch_id, "partition_output_dir": "data/backfill_partitions"}))

    st.subheader("Notification Dry Run")
    channel = st.selectbox("Channel", ["email", "slack", "pagerduty", "opsgenie"])
    target = st.text_input("Target", "") or None
    message = st.text_area("Message", "Test alert notification")
    if st.button("Send Test Notification"):
        st.json(api_post("/ops/notifications/test", {"channel": channel, "target": target, "message": message}))
