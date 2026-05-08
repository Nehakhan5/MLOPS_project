from __future__ import annotations

from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import func, select

from app.core import metrics
from app.db.models import AlertConfig, AlertEvent, AlertFeedback, ReportMetricHistory
from app.ml.champion_challenger import select_variant_configs
from app.schemas import MetricIn
from app.services.alert_engine import (
    build_alert_message,
    build_explainability,
    calculate_severity,
    check_alert,
)
from app.services.notification_service import notify_for_alert
from app.services.sla_service import acknowledge_with_sla, close_with_sla, sla_due_at, update_sla_status
from app.services.suppression_service import find_duplicate_alert, suppress_duplicate


def get_matching_active_configs(db: Session, metric: MetricIn) -> list[AlertConfig]:
    query = select(AlertConfig).where(
        AlertConfig.report_id == metric.report_id,
        AlertConfig.kpi_name == metric.kpi_name,
        AlertConfig.status == "active",
    )
    configs = db.execute(query).scalars().all()

    matched = []
    for cfg in configs:
        if cfg.branch_id and cfg.branch_id != metric.branch_id:
            continue
        if cfg.region_id and cfg.region_id != metric.region_id:
            continue
        if cfg.channel and cfg.channel != metric.channel:
            continue
        matched.append(cfg)
    return select_variant_configs(matched, metric)


def ingest_metric_and_generate_alerts(db: Session, metric: MetricIn) -> tuple[ReportMetricHistory, list[AlertEvent], list[AlertEvent]]:
    history = ReportMetricHistory(**metric.model_dump())
    db.add(history)
    db.commit()
    db.refresh(history)

    events: list[AlertEvent] = []
    suppressed: list[AlertEvent] = []
    configs = get_matching_active_configs(db, metric)

    with metrics.track_inference_latency():
        for cfg in configs:
            if not check_alert(metric.kpi_value, cfg.lower_threshold, cfg.upper_threshold):
                continue

            severity, anomaly_score = calculate_severity(
                actual=metric.kpi_value,
                expected_lower=cfg.lower_threshold,
                expected_upper=cfg.upper_threshold,
            )
            # Respect configured minimum severity if business owner selected it.
            severity_rank = {"low": 1, "medium": 2, "high": 3, "critical": 4}
            if severity_rank.get(cfg.severity, 2) > severity_rank.get(severity, 2):
                severity = cfg.severity

            duplicate = find_duplicate_alert(db, metric, severity)
            if duplicate:
                suppressed.append(suppress_duplicate(db, duplicate))
                continue

            created_at = datetime.utcnow()
            event = AlertEvent(
                alert_config_id=cfg.id,
                report_id=metric.report_id,
                kpi_name=metric.kpi_name,
                branch_id=metric.branch_id,
                region_id=metric.region_id,
                channel=metric.channel,
                actual_value=metric.kpi_value,
                expected_lower=cfg.lower_threshold,
                expected_upper=cfg.upper_threshold,
                anomaly_score=min(anomaly_score, 1.0),
                severity=severity,
                alert_message=build_alert_message(metric.kpi_name, metric.kpi_value, cfg.lower_threshold, cfg.upper_threshold, severity),
                explainability=build_explainability(metric.kpi_name, metric.kpi_value, cfg.lower_threshold, cfg.upper_threshold, cfg.method, history_count=180),
                model_version="threshold_engine_v2",
                experiment_group=cfg.variant_name,
                status="open",
                sla_due_at=sla_due_at(created_at, severity),
                created_at=created_at,
            )
            db.add(event)
            events.append(event)

    db.commit()
    for event in events:
        db.refresh(event)
        metrics.alert_generation_total.labels(severity=event.severity, kpi_name=event.kpi_name).inc()
        notify_for_alert(db, event)
    update_runtime_gauges(db)
    return history, events, suppressed


def acknowledge_alert(db: Session, alert_id: int, actor: str | None = None) -> AlertEvent | None:
    event = db.get(AlertEvent, alert_id)
    if not event:
        return None
    acknowledge_with_sla(event, actor)
    db.commit()
    db.refresh(event)
    update_runtime_gauges(db)
    return event


def close_alert(db: Session, alert_id: int, actor: str | None = None) -> AlertEvent | None:
    event = db.get(AlertEvent, alert_id)
    if not event:
        return None
    close_with_sla(event, actor)
    db.commit()
    db.refresh(event)
    update_runtime_gauges(db)
    return event


def update_runtime_gauges(db: Session) -> None:
    open_alerts = db.scalar(select(func.count(AlertEvent.id)).where(AlertEvent.status.in_(["open", "acknowledged"]))) or 0
    metrics.active_alerts_total.set(open_alerts)

    total_feedback = db.scalar(select(func.count(AlertFeedback.id))) or 0
    if total_feedback:
        false_like = db.scalar(
            select(func.count(AlertFeedback.id)).where(AlertFeedback.feedback.in_(["false_positive", "duplicate", "not_important"]))
        ) or 0
        metrics.false_positive_rate_gauge.set(false_like / total_feedback)
