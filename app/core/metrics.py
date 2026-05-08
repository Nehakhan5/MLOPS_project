from __future__ import annotations

import time
from contextlib import contextmanager

from prometheus_client import Counter, Gauge, Histogram, generate_latest, CONTENT_TYPE_LATEST

alert_generation_total = Counter(
    "alert_generation_total",
    "Total generated alert events",
    ["severity", "kpi_name"],
)
alert_suppression_total = Counter(
    "alert_suppression_total",
    "Total duplicate alerts suppressed",
    ["severity", "kpi_name"],
)
model_inference_latency_seconds = Histogram(
    "model_inference_latency_seconds",
    "Latency of alert/model inference in seconds",
)
false_positive_rate_gauge = Gauge(
    "false_positive_rate",
    "Feedback-derived false positive rate",
)
active_alerts_total = Gauge(
    "active_alerts_total",
    "Currently open or acknowledged alerts",
)
sla_breach_total = Counter(
    "sla_breach_total",
    "Total SLA breaches",
    ["severity"],
)
model_retraining_total = Counter(
    "model_retraining_total",
    "Total model retraining attempts",
    ["status"],
)
model_rollback_total = Counter(
    "model_rollback_total",
    "Total model rollback actions",
)
notification_total = Counter(
    "notification_total",
    "Total notification attempts",
    ["channel", "status"],
)


@contextmanager
def track_inference_latency():
    start = time.perf_counter()
    try:
        yield
    finally:
        model_inference_latency_seconds.observe(time.perf_counter() - start)


def prometheus_response_bytes() -> bytes:
    return generate_latest()
