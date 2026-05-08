# AI Powered Alert Management on MIS Platform — Production MLOps v2

Banking MIS platforms show operational reports and KPIs such as transaction volume, failed transactions, ATM cash balance, deposits, loan disbursement, and revenue. This project adds an AI-powered alert management layer that learns historical KPI behavior, recommends alert rules, detects anomalies, suppresses duplicate alerts, tracks SLA, collects feedback, monitors drift, and supports retraining/rollback.

> Demo data is synthetic because real banking MIS data is confidential. The sample data simulates realistic bank report KPIs for branches, regions, channels, and dates.

---

## What is implemented

### Core MIS + AI alerting

- FastAPI backend
- MIS reports and KPI catalog
- Historical KPI data ingestion
- Dynamic AI threshold recommendation
- Rolling percentile threshold
- Mean/std threshold
- Alert configuration approval workflow
- Active alert rule evaluation
- Alert event generation
- Severity scoring: low, medium, high, critical
- Explainable alert reason
- Alert acknowledge and close
- Feedback loop: true alert, false positive, duplicate, not important
- Audit logs

### Production-grade additions in v2

1. **Scheduled retraining**
   - Airflow DAG: `airflow/dags/retraining_dag.py`
   - GitHub Actions cron: `.github/workflows/retrain.yml`
   - Local script: `scripts/run_retraining.py`
   - API: `POST /models/retrain`

2. **Data drift detection before retraining**
   - PSI-based drift check
   - API: `GET /monitoring/drift`
   - API: `GET /monitoring/drift/all`
   - Retraining is skipped when no drift or feedback trigger exists.

3. **Model rollback**
   - Champion model tracking
   - New model promotion gate
   - Automatic rollback if false-positive rate increases or precision drops
   - API: `POST /models/rollback`

4. **Champion/challenger A/B testing**
   - 90/10 or custom traffic split
   - Deterministic routing by KPI/report/branch/date
   - API: `POST /alerts/ab-tests`
   - API: `GET /alerts/ab-tests/metrics`
   - API: `PUT /alerts/ab-tests/{id}/complete`

5. **Alert SLA tracking**
   - Critical: 15 minutes
   - High: 1 hour
   - Medium: 4 hours
   - Low: 24 hours
   - API: `GET /alerts/sla/summary`
   - API: `POST /alerts/sla/refresh`

6. **Prometheus metrics export**
   - API: `GET /metrics`
   - Metrics include:
     - `alert_generation_total`
     - `alert_suppression_total`
     - `model_inference_latency_seconds`
     - `false_positive_rate`
     - `active_alerts_total`
     - `sla_breach_total`
     - `model_retraining_total`
     - `model_rollback_total`
     - `notification_total`

7. **Duplicate alert suppression**
   - Same report + KPI + branch/region/channel + severity within 30 minutes is suppressed.
   - Existing alert duplicate/suppressed counters are updated instead of creating 100 duplicate alerts.

8. **Notification channels**
   - Slack dry-run
   - Email dry-run
   - PagerDuty/OpsGenie-style webhook placeholder
   - Notification logs saved to database
   - API: `POST /ops/notifications/test`

9. **Historical backfill pipeline**
   - Backfill CSV to DB
   - Batch ID tracking
   - Date partition output: `year=YYYY/month=MM/day=DD/`
   - API: `POST /ops/backfill/historical`
   - Script: `scripts/backfill_historical_data.py`

10. **JWT/API key authentication + RBAC**
    - JWT token endpoint: `POST /auth/token`
    - API key support with `X-API-Key`
    - Local demo header fallback with `X-User` and `X-Role`
    - Roles: Admin, Business Analyst, Risk Officer, Viewer, ML Engineer, Auditor

11. **Unit test coverage report**
    - `pytest-cov` integrated
    - CI coverage threshold: 80%
    - Current coverage command passes with 85% on selected core modules

12. **Separate model performance dashboard**
    - Feedback-based precision
    - False positive rate
    - Confusion-matrix proxy
    - Model registry
    - Retraining history
    - Champion/challenger metrics

---

## Folder structure

```text
ai-alert-management-v2/
├── airflow/
│   └── dags/
│       └── retraining_dag.py
├── app/
│   ├── api/
│   │   ├── routes_auth.py
│   │   ├── routes_reports.py
│   │   ├── routes_alerts.py
│   │   ├── routes_models.py
│   │   ├── routes_monitoring.py
│   │   └── routes_operations.py
│   ├── core/
│   │   ├── config.py
│   │   ├── metrics.py
│   │   └── security.py
│   ├── db/
│   │   ├── database.py
│   │   └── models.py
│   ├── ml/
│   │   ├── train.py
│   │   ├── model_evaluation.py
│   │   ├── model_rollback.py
│   │   ├── champion_challenger.py
│   │   └── retraining_orchestrator.py
│   ├── services/
│   │   ├── alert_service.py
│   │   ├── sla_service.py
│   │   ├── suppression_service.py
│   │   ├── notification_service.py
│   │   ├── backfill_service.py
│   │   └── monitoring_service.py
│   ├── schemas.py
│   └── main.py
├── dashboard/
│   ├── streamlit_app.py
│   └── pages/
│       └── 01_Model_Performance.py
├── scripts/
│   ├── generate_sample_data.py
│   ├── seed_db.py
│   ├── run_training.py
│   ├── run_retraining.py
│   ├── backfill_historical_data.py
│   └── demo_flow.py
├── tests/
├── .github/workflows/
│   ├── ci.yml
│   └── retrain.yml
├── requirements.txt
├── docker-compose.yml
├── Dockerfile
├── dvc.yaml
└── README.md
```

---

## Quick start

```bash
cd ai-alert-management-v2
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Generate synthetic banking MIS data:

```bash
python scripts/generate_sample_data.py
```

Create and seed database:

```bash
python scripts/seed_db.py
```

Train initial model:

```bash
python scripts/run_training.py
```

Run API:

```bash
uvicorn app.main:app --reload
```

Open API docs:

```text
http://127.0.0.1:8000/docs
```

Run dashboard:

```bash
streamlit run dashboard/streamlit_app.py
```

---

## Demo login

JWT token endpoint:

```bash
curl -X POST http://127.0.0.1:8000/auth/token \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"admin123"}'
```

Demo users:

| Username | Password | Role |
|---|---|---|
| admin | admin123 | Admin |
| analyst | analyst123 | Business Analyst |
| risk | risk123 | Risk Officer |
| viewer | viewer123 | Viewer |
| ml | ml123 | ML Engineer |
| auditor | auditor123 | Auditor |

For local demo you can also use headers:

```bash
-H "X-User: demo_admin" -H "X-Role: Admin"
```

---

## Demo flow

Run the API first, then:

```bash
python scripts/demo_flow.py
```

The demo flow does this:

1. Generates AI recommendation
2. Approves the alert config
3. Ingests abnormal KPI value
4. Generates alert
5. Ingests duplicate value
6. Suppresses duplicate alert
7. Shows SLA summary
8. Shows model performance
9. Shows Prometheus metrics sample

---

## Important APIs

### Alert recommendation

```http
POST /alerts/recommend
```

### Approve alert config

```http
PUT /alerts/config/{config_id}/approve
```

### Ingest MIS report KPI data

```http
POST /ingest/report-data
```

### Active alerts

```http
GET /alerts/events
```

### Feedback

```http
POST /alerts/events/{alert_id}/feedback
```

### SLA summary

```http
GET /alerts/sla/summary
```

### Drift monitoring

```http
GET /monitoring/drift?report_id=1&kpi_name=failed_transaction_count
```

### Retraining

```http
POST /models/retrain
```

### Rollback

```http
POST /models/rollback
```

### Prometheus metrics

```http
GET /metrics
```

### Historical backfill

```http
POST /ops/backfill/historical
```

---

## Testing

```bash
pytest -q
```

Coverage:

```bash
pytest --cov=app --cov-report=html --cov-report=term
coverage report --fail-under=80
```

Verified during packaging:

```text
12 passed
coverage: 85%
```

---

## Notes for bank production

This project is a production-style academic/POC implementation. For a real bank deployment, connect these modules to:

- Bank MIS database or data warehouse
- Enterprise authentication such as AD/LDAP/OIDC/SAML
- Real SMTP/Slack/PagerDuty/OpsGenie credentials
- Centralized logs and SIEM
- Proper secrets management
- Kubernetes or approved on-prem deployment environment
- Formal model risk governance and audit review
