from __future__ import annotations

from datetime import datetime, timedelta
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import metrics
from app.db.models import AlertEvent

SLA_MINUTES = {
    "critical": 15,
    "high": 60,
    "medium": 240,
    "low": 1440,
}


def sla_due_at(created_at: datetime, severity: str) -> datetime:
    return created_at + timedelta(minutes=SLA_MINUTES.get(severity.lower(), 1440))


def update_sla_status(event: AlertEvent, now: datetime | None = None) -> AlertEvent:
    now = now or datetime.utcnow()
    if event.sla_due_at is None:
        event.sla_due_at = sla_due_at(event.created_at or now, event.severity)
    if event.acknowledged_at is None and now > event.sla_due_at:
        if not event.sla_breached:
            metrics.sla_breach_total.labels(severity=event.severity).inc()
        event.sla_breached = True
    return event


def acknowledge_with_sla(event: AlertEvent, actor: str | None = None) -> AlertEvent:
    now = datetime.utcnow()
    event.status = "acknowledged"
    event.acknowledged_at = now
    event.acknowledged_by = actor
    if event.created_at:
        event.time_to_ack_seconds = (now - event.created_at).total_seconds()
    if event.sla_due_at and now > event.sla_due_at:
        if not event.sla_breached:
            metrics.sla_breach_total.labels(severity=event.severity).inc()
        event.sla_breached = True
    return event


def close_with_sla(event: AlertEvent, actor: str | None = None) -> AlertEvent:
    now = datetime.utcnow()
    event.status = "closed"
    event.closed_at = now
    event.closed_by = actor
    if event.created_at:
        event.time_to_close_seconds = (now - event.created_at).total_seconds()
    return event


def refresh_open_sla_breaches(db: Session) -> int:
    open_events = db.execute(
        select(AlertEvent).where(AlertEvent.status.in_(["open", "acknowledged"]))
    ).scalars().all()
    breached = 0
    for event in open_events:
        old = event.sla_breached
        update_sla_status(event)
        if event.sla_breached and not old:
            breached += 1
    db.commit()
    return breached


def get_sla_summary(db: Session) -> dict:
    refresh_open_sla_breaches(db)
    total_open = db.scalar(select(func.count(AlertEvent.id)).where(AlertEvent.status.in_(["open", "acknowledged"]))) or 0
    breached = db.scalar(select(func.count(AlertEvent.id)).where(AlertEvent.sla_breached == True)) or 0  # noqa: E712
    by_severity = {}
    rows = db.execute(
        select(AlertEvent.severity, func.count(AlertEvent.id))
        .where(AlertEvent.status.in_(["open", "acknowledged"]))
        .group_by(AlertEvent.severity)
    ).all()
    for severity, count in rows:
        by_severity[severity] = count
    return {
        "total_open_or_acknowledged": total_open,
        "sla_breached_total": breached,
        "open_by_severity": by_severity,
        "sla_policy_minutes": SLA_MINUTES,
    }
