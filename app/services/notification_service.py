from __future__ import annotations

import json
import smtplib
from email.message import EmailMessage

import requests
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core import metrics
from app.db.models import AlertEvent, NotificationLog


def _record(db: Session, event: AlertEvent | None, channel: str, target: str | None, status: str, payload: dict, error: str | None = None) -> NotificationLog:
    row = NotificationLog(
        alert_event_id=event.id if event else None,
        channel=channel,
        target=target,
        status=status,
        payload_json=json.dumps(payload, default=str),
        error_message=error,
    )
    db.add(row)
    metrics.notification_total.labels(channel=channel, status=status).inc()
    return row


def route_channels_for_severity(severity: str) -> list[str]:
    severity = severity.lower()
    if severity == "critical":
        return ["pagerduty", "email", "slack"]
    if severity == "high":
        return ["email", "slack"]
    return ["slack"]


def send_notification(db: Session, event: AlertEvent, channel: str, target: str | None = None, message: str | None = None) -> NotificationLog:
    settings = get_settings()
    payload = {
        "alert_id": event.id,
        "severity": event.severity,
        "kpi_name": event.kpi_name,
        "message": message or event.alert_message,
    }
    target = target or _default_target(channel)

    if settings.notification_dry_run:
        log = _record(db, event, channel, target, "dry_run", payload)
        event.notification_status = "dry_run"
        db.commit()
        return log

    try:
        if channel == "slack":
            if not settings.slack_webhook_url:
                raise RuntimeError("SLACK_WEBHOOK_URL is not configured")
            requests.post(settings.slack_webhook_url, json={"text": payload["message"]}, timeout=10).raise_for_status()
        elif channel == "email":
            _send_email(settings.default_notification_email, "AI MIS Alert", payload["message"])
        elif channel in {"pagerduty", "opsgenie"}:
            # Demo-safe webhook placeholder. Replace with vendor API in production.
            if not settings.slack_webhook_url:
                raise RuntimeError(f"{channel} webhook is not configured; using SLACK_WEBHOOK_URL placeholder")
            requests.post(settings.slack_webhook_url, json=payload, timeout=10).raise_for_status()
        else:
            raise RuntimeError(f"Unsupported notification channel: {channel}")
        log = _record(db, event, channel, target, "sent", payload)
        event.notification_status = "sent"
    except Exception as exc:  # noqa: BLE001
        log = _record(db, event, channel, target, "failed", payload, error=str(exc))
        event.notification_status = "failed"
    db.commit()
    return log


def notify_for_alert(db: Session, event: AlertEvent) -> list[NotificationLog]:
    logs = []
    for channel in route_channels_for_severity(event.severity):
        logs.append(send_notification(db, event, channel))
    return logs


def _default_target(channel: str) -> str:
    settings = get_settings()
    if channel == "email":
        return settings.default_notification_email
    if channel == "slack":
        return settings.slack_webhook_url or "dry-run-slack"
    return f"dry-run-{channel}"


def _send_email(to_email: str, subject: str, body: str) -> None:
    settings = get_settings()
    if not settings.smtp_host:
        raise RuntimeError("SMTP_HOST is not configured")
    msg = EmailMessage()
    msg["From"] = settings.smtp_user or "alerts@example.com"
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as smtp:
        smtp.starttls()
        if settings.smtp_user and settings.smtp_password:
            smtp.login(settings.smtp_user, settings.smtp_password)
        smtp.send_message(msg)
