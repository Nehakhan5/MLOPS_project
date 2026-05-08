from __future__ import annotations

import json
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import AlertEvent, AlertFeedback, ModelRegistry


def feedback_metrics(db: Session, model_version: str | None = None) -> dict:
    query = select(AlertFeedback.feedback, func.count(AlertFeedback.id)).join(
        AlertEvent, AlertFeedback.alert_event_id == AlertEvent.id
    )
    if model_version:
        query = query.where(AlertEvent.model_version == model_version)
    query = query.group_by(AlertFeedback.feedback)
    counts = {feedback: int(count) for feedback, count in db.execute(query).all()}
    total = sum(counts.values())
    true_alerts = counts.get("true_alert", 0)
    false_positive = counts.get("false_positive", 0) + counts.get("not_important", 0) + counts.get("duplicate", 0)
    precision = true_alerts / total if total else 0.0
    false_positive_rate = false_positive / total if total else 0.0
    return {
        "feedback_total": total,
        "true_alerts": true_alerts,
        "false_positive_like": false_positive,
        "precision": round(precision, 4),
        "false_positive_rate": round(false_positive_rate, 4),
        "counts": counts,
    }


def latest_champion(db: Session, model_name: str = "isolation_forest") -> ModelRegistry | None:
    return db.execute(
        select(ModelRegistry)
        .where(ModelRegistry.model_name == model_name, ModelRegistry.status == "champion")
        .order_by(ModelRegistry.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()


def latest_model(db: Session, model_name: str = "isolation_forest") -> ModelRegistry | None:
    return db.execute(
        select(ModelRegistry)
        .where(ModelRegistry.model_name == model_name)
        .order_by(ModelRegistry.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()


def parse_metrics(row: ModelRegistry | None) -> dict:
    if not row or not row.metrics_json:
        return {}
    try:
        return json.loads(row.metrics_json)
    except json.JSONDecodeError:
        return {}


def should_promote_new_model(old_metrics: dict, new_metrics: dict) -> tuple[bool, str]:
    # If there is no previous feedback metric, promote the new model as champion.
    old_fp = float(old_metrics.get("false_positive_rate", 1.0))
    new_fp = float(new_metrics.get("false_positive_rate", old_fp))
    old_precision = float(old_metrics.get("precision", 0.0))
    new_precision = float(new_metrics.get("precision", old_precision))

    if new_fp > old_fp + 0.05:
        return False, f"New model false positive rate increased from {old_fp:.3f} to {new_fp:.3f}."
    if new_precision + 0.05 < old_precision:
        return False, f"New model precision decreased from {old_precision:.3f} to {new_precision:.3f}."
    return True, "New model passed promotion gates."
