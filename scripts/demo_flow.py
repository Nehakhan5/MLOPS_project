import requests

BASE = "http://127.0.0.1:8000"
HEADERS = {"X-User": "demo_admin", "X-Role": "Admin"}

recommend_payload = {
    "report_id": 1,
    "kpi_name": "failed_transaction_count",
    "dimension_level": "branch",
    "branch_id": "B001",
    "channel": "Mobile",
    "sensitivity": "medium",
    "method": "rolling_percentile",
}

rec = requests.post(f"{BASE}/alerts/recommend", json=recommend_payload, headers=HEADERS, timeout=20).json()
print("Recommendation:", rec)

approved = requests.put(f"{BASE}/alerts/config/{rec['id']}/approve", headers=HEADERS, timeout=20).json()
print("Approved:", approved)

ingest_payload = {
    "report_id": 1,
    "kpi_name": "failed_transaction_count",
    "kpi_value": 1200,
    "report_date": "2026-05-07",
    "branch_id": "B001",
    "region_id": "R1",
    "channel": "Mobile",
}
result = requests.post(f"{BASE}/ingest/report-data", json=ingest_payload, headers=HEADERS, timeout=20).json()
print("Ingest result:", result)

# Duplicate suppression demo: same KPI/branch/severity within 30 minutes should be suppressed.
duplicate = requests.post(f"{BASE}/ingest/report-data", json=ingest_payload, headers=HEADERS, timeout=20).json()
print("Duplicate ingest result:", duplicate)

alerts = requests.get(f"{BASE}/alerts/events", timeout=20).json()
print("Latest alerts:", alerts[:3])

print("SLA summary:", requests.get(f"{BASE}/alerts/sla/summary", headers=HEADERS, timeout=20).json())
print("Model performance:", requests.get(f"{BASE}/models/performance", timeout=20).json())
print("Prometheus metrics sample:", requests.get(f"{BASE}/metrics", timeout=20).text.splitlines()[:5])
