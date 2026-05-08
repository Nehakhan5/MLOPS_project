"""Standalone Streamlit page for model performance.
Run with: streamlit run dashboard/streamlit_app.py
"""
import os
import requests
import streamlit as st

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")
HEADERS = {"X-User": "dashboard_user", "X-Role": "Admin"}

st.title("Model Performance Dashboard")
response = requests.get(f"{API_BASE_URL}/models/performance", headers=HEADERS, timeout=30)
response.raise_for_status()
perf = response.json()

col1, col2, col3 = st.columns(3)
col1.metric("Precision", perf.get("precision", 0))
col2.metric("False Positive Rate", perf.get("false_positive_rate", 0))
col3.metric("Feedback Total", perf.get("feedback_total", 0))
st.json(perf)
