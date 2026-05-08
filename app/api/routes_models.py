from __future__ import annotations

import json
from datetime import datetime
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import select

from app.core.config import get_settings
from app.core.security import CurrentUser, get_current_user, require_roles
from app.db.database import get_db
from app.db.models import ModelRegistry, RetrainingRun
from app.ml.model_evaluation import feedback_metrics
from app.ml.model_rollback import rollback_to_previous_champion
from app.ml.retraining_orchestrator import run_retraining_pipeline
from app.ml.train import train_isolation_forest
from app.schemas import RollbackRequest, RetrainRequest, RetrainResponse, TrainResponse
from app.services.audit_service import write_audit_log

router = APIRouter(prefix="/models", tags=["Model lifecycle"])


@router.post("/train", response_model=TrainResponse)
def train_model(db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    require_roles(user, {"Admin", "ML Engineer"})
    settings = get_settings()
    result = train_isolation_forest(model_dir=settings.model_dir)
    version = f"v{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
    existing_champion = db.execute(
        select(ModelRegistry).where(ModelRegistry.model_name == "isolation_forest", ModelRegistry.status == "champion")
    ).scalar_one_or_none()
    status = "challenger" if existing_champion else "champion"
    registry = ModelRegistry(
        model_name="isolation_forest",
        model_version=version,
        model_path=result["model_path"],
        metrics_json=json.dumps({**result["metrics"], **feedback_metrics(db)}),
        status=status,
        is_active=status == "champion",
        traffic_percent=100 if status == "champion" else 10,
        promoted_at=datetime.utcnow() if status == "champion" else None,
    )
    db.add(registry)
    db.commit()
    db.refresh(registry)
    write_audit_log(db, user.username, "TRAIN_MODEL", "ModelRegistry", str(registry.id), result)
    return {
        "model_name": "isolation_forest",
        "model_version": version,
        "model_path": result["model_path"],
        "metrics": json.loads(registry.metrics_json or "{}"),
    }


@router.post("/retrain", response_model=RetrainResponse)
def retrain_model(payload: RetrainRequest, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    require_roles(user, {"Admin", "ML Engineer"})
    result = run_retraining_pipeline(db, force=payload.force, trigger_type=payload.trigger_type)
    write_audit_log(db, user.username, "RUN_RETRAINING", "RetrainingRun", str(result["run_id"]), result)
    return result


@router.post("/rollback")
def rollback_model(payload: RollbackRequest, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    require_roles(user, {"Admin", "ML Engineer", "Risk Officer"})
    result = rollback_to_previous_champion(db, payload.model_name, payload.reason)
    write_audit_log(db, user.username, "ROLLBACK_MODEL", "ModelRegistry", payload.model_name, result)
    return result


@router.get("/status")
def model_status(db: Session = Depends(get_db)):
    rows = db.execute(select(ModelRegistry).order_by(ModelRegistry.created_at.desc()).limit(20)).scalars().all()
    return [
        {
            "id": row.id,
            "model_name": row.model_name,
            "model_version": row.model_version,
            "model_path": row.model_path,
            "status": row.status,
            "traffic_percent": row.traffic_percent,
            "is_active": row.is_active,
            "metrics": json.loads(row.metrics_json or "{}"),
            "created_at": row.created_at,
        }
        for row in rows
    ]


@router.get("/retraining-runs")
def retraining_runs(db: Session = Depends(get_db)):
    rows = db.execute(select(RetrainingRun).order_by(RetrainingRun.started_at.desc()).limit(50)).scalars().all()
    return [
        {
            "id": row.id,
            "trigger_type": row.trigger_type,
            "trigger_reason": row.trigger_reason,
            "drift_detected": row.drift_detected,
            "max_psi_score": row.max_psi_score,
            "old_model_version": row.old_model_version,
            "new_model_version": row.new_model_version,
            "action_taken": row.action_taken,
            "status": row.status,
            "started_at": row.started_at,
            "finished_at": row.finished_at,
        }
        for row in rows
    ]


@router.get("/performance")
def model_performance(db: Session = Depends(get_db)):
    return feedback_metrics(db)
