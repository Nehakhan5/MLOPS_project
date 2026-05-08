"""Weekly retraining DAG for the AI Alert Management project.

This DAG calls the API endpoint that performs:
1. Drift detection
2. Feedback-based false positive check
3. Retraining only when needed
4. Model promotion or rollback
"""
from __future__ import annotations

from datetime import datetime
import os

try:
    import requests
    from airflow import DAG
    from airflow.operators.python import PythonOperator
except Exception:  # Allows importing project without Airflow installed.
    DAG = None
    PythonOperator = None

API_BASE_URL = os.getenv("API_BASE_URL", "http://api:8000")
API_KEY = os.getenv("API_KEY", "demo-api-key")


def call_retraining_api():
    response = requests.post(
        f"{API_BASE_URL}/models/retrain",
        headers={"X-API-Key": API_KEY},
        json={"force": False, "trigger_type": "airflow_weekly"},
        timeout=120,
    )
    response.raise_for_status()
    return response.json()


if DAG is not None:
    with DAG(
        dag_id="ai_alert_weekly_retraining",
        description="Weekly drift-aware retraining for MIS alert model",
        start_date=datetime(2026, 1, 1),
        schedule="@weekly",
        catchup=False,
        tags=["mlops", "banking", "alerts"],
    ) as dag:
        PythonOperator(
            task_id="drift_aware_retraining",
            python_callable=call_retraining_api,
        )
