from __future__ import annotations

from datetime import datetime
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import metrics
from app.db.models import ModelRegistry


def rollback_to_previous_champion(db: Session, model_name: str = "isolation_forest", reason: str = "performance degradation") -> dict:
    rows = db.execute(
        select(ModelRegistry)
        .where(ModelRegistry.model_name == model_name)
        .order_by(ModelRegistry.created_at.desc())
    ).scalars().all()
    if len(rows) < 2:
        return {"rolled_back": False, "message": "No previous model version exists."}

    current = next((r for r in rows if r.status in {"champion", "challenger", "registered"}), rows[0])
    previous = next((r for r in rows if r.id != current.id and r.status not in {"rolled_back"}), None)
    if previous is None:
        return {"rolled_back": False, "message": "No eligible previous model found."}

    current.status = "rolled_back"
    current.is_active = False
    current.traffic_percent = 0
    current.rollback_from_version = previous.model_version

    previous.status = "champion"
    previous.is_active = True
    previous.traffic_percent = 100
    previous.promoted_at = datetime.utcnow()

    db.commit()
    metrics.model_rollback_total.inc()
    return {
        "rolled_back": True,
        "reason": reason,
        "rolled_back_from": current.model_version,
        "active_model_version": previous.model_version,
    }
