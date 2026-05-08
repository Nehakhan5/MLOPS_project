from __future__ import annotations

from datetime import datetime, timedelta
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core import metrics
from app.db.models import AlertEvent
from app.schemas import MetricIn


def find_duplicate_alert(
    db: Session,
    metric: MetricIn,
    severity: str,
    window_minutes: int | None = None,
) -> AlertEvent | None:
    settings = get_settings()
    window = timedelta(minutes=window_minutes or settings.alert_suppression_minutes)
    since = datetime.utcnow() - window
    query = (
        select(AlertEvent)
        .where(
            AlertEvent.report_id == metric.report_id,
            AlertEvent.kpi_name == metric.kpi_name,
            AlertEvent.severity == severity,
            AlertEvent.status.in_(["open", "acknowledged"]),
            AlertEvent.created_at >= since,
        )
        .order_by(AlertEvent.created_at.desc())
    )
    candidates = db.execute(query).scalars().all()
    for event in candidates:
        if event.branch_id == metric.branch_id and event.region_id == metric.region_id and event.channel == metric.channel:
            return event
    return None


def suppress_duplicate(db: Session, existing_event: AlertEvent) -> AlertEvent:
    existing_event.duplicate_count += 1
    existing_event.suppressed_count += 1
    existing_event.last_suppressed_at = datetime.utcnow()
    metrics.alert_suppression_total.labels(
        severity=existing_event.severity,
        kpi_name=existing_event.kpi_name,
    ).inc()
    db.commit()
    db.refresh(existing_event)
    return existing_event
