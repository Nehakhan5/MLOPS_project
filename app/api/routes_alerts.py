from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import select
from app.core.security import CurrentUser, get_current_user, require_roles
from app.db.database import get_db
from app.db.models import AlertConfig, AlertEvent
from app.schemas import (
    ABTestCreate,
    AlertConfigCreate,
    AlertConfigOut,
    AlertEventOut,
    AlertRecommendationRequest,
    FeedbackCreate,
    FeedbackOut,
)
from app.services.alert_service import acknowledge_alert, close_alert
from app.services.audit_service import write_audit_log
from app.services.feedback_service import create_feedback
from app.services.recommendation_service import recommend_alert_config
from app.ml.champion_challenger import create_ab_test, experiment_metrics, close_experiment_and_choose_winner
from app.services.sla_service import get_sla_summary, refresh_open_sla_breaches

router = APIRouter(prefix="/alerts", tags=["Alert management"])


@router.get("/sla/summary")
def sla_summary(db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    require_roles(user, {"Admin", "Risk Officer", "Business Analyst", "Auditor"})
    return get_sla_summary(db)


@router.post("/sla/refresh")
def refresh_sla(db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    require_roles(user, {"Admin", "Risk Officer"})
    breached = refresh_open_sla_breaches(db)
    return {"new_breaches_detected": breached}


@router.post("/ab-tests")
def start_ab_test(payload: ABTestCreate, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    require_roles(user, {"Admin", "ML Engineer", "Risk Officer"})
    experiment = create_ab_test(db, payload)
    write_audit_log(db, user.username, "CREATE_AB_TEST", "AlertRuleExperiment", str(experiment.id), payload.model_dump())
    return {"id": experiment.id, "name": experiment.name, "status": experiment.status}


@router.get("/ab-tests/metrics")
def ab_test_metrics(experiment_name: str | None = None, db: Session = Depends(get_db)):
    return experiment_metrics(db, experiment_name)


@router.put("/ab-tests/{experiment_id}/complete")
def complete_ab_test(experiment_id: int, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    require_roles(user, {"Admin", "ML Engineer", "Risk Officer"})
    result = close_experiment_and_choose_winner(db, experiment_id)
    write_audit_log(db, user.username, "COMPLETE_AB_TEST", "AlertRuleExperiment", str(experiment_id), result)
    return result


@router.post("/recommend", response_model=AlertConfigOut)
def recommend_alert(
    payload: AlertRecommendationRequest,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    config = recommend_alert_config(db, payload, created_by=user.username)
    write_audit_log(db, user.username, "AI_RECOMMEND_ALERT_CONFIG", "AlertConfig", str(config.id), config.__dict__)
    return config


@router.get("/recommendations", response_model=list[AlertConfigOut])
def get_recommendations(
    status: str = Query(default="pending"),
    db: Session = Depends(get_db),
):
    return db.execute(
        select(AlertConfig)
        .where(AlertConfig.is_ai_recommended == True, AlertConfig.status == status)  # noqa: E712
        .order_by(AlertConfig.created_at.desc())
    ).scalars().all()


@router.post("/config", response_model=AlertConfigOut)
def create_alert_config(
    payload: AlertConfigCreate,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    require_roles(user, {"Admin", "Business Analyst", "ML Engineer"})
    config = AlertConfig(**payload.model_dump(), status="pending", created_by=user.username)
    db.add(config)
    db.commit()
    db.refresh(config)
    write_audit_log(db, user.username, "CREATE_ALERT_CONFIG", "AlertConfig", str(config.id), payload.model_dump())
    return config


@router.get("/configs", response_model=list[AlertConfigOut])
def list_alert_configs(
    status: str | None = None,
    db: Session = Depends(get_db),
):
    query = select(AlertConfig).order_by(AlertConfig.created_at.desc())
    if status:
        query = query.where(AlertConfig.status == status)
    return db.execute(query).scalars().all()


@router.put("/config/{config_id}/approve", response_model=AlertConfigOut)
def approve_alert_config(
    config_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    require_roles(user, {"Admin", "Risk Officer"})
    config = db.get(AlertConfig, config_id)
    if not config:
        raise HTTPException(status_code=404, detail="Alert config not found.")
    config.status = "active"
    config.approved_by = user.username
    config.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(config)
    write_audit_log(db, user.username, "APPROVE_ALERT_CONFIG", "AlertConfig", str(config.id), {"status": "active"})
    return config


@router.put("/config/{config_id}/reject", response_model=AlertConfigOut)
def reject_alert_config(
    config_id: int,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    require_roles(user, {"Admin", "Risk Officer"})
    config = db.get(AlertConfig, config_id)
    if not config:
        raise HTTPException(status_code=404, detail="Alert config not found.")
    config.status = "rejected"
    config.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(config)
    write_audit_log(db, user.username, "REJECT_ALERT_CONFIG", "AlertConfig", str(config.id), {"status": "rejected"})
    return config


@router.get("/events", response_model=list[AlertEventOut])
def list_alert_events(
    status: str | None = None,
    severity: str | None = None,
    db: Session = Depends(get_db),
):
    query = select(AlertEvent).order_by(AlertEvent.created_at.desc())
    if status:
        query = query.where(AlertEvent.status == status)
    if severity:
        query = query.where(AlertEvent.severity == severity)
    return db.execute(query.limit(200)).scalars().all()


@router.put("/events/{alert_id}/acknowledge", response_model=AlertEventOut)
def acknowledge(alert_id: int, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    event = acknowledge_alert(db, alert_id, actor=user.username)
    if not event:
        raise HTTPException(status_code=404, detail="Alert event not found.")
    write_audit_log(db, user.username, "ACKNOWLEDGE_ALERT", "AlertEvent", str(event.id), {"status": event.status})
    return event


@router.put("/events/{alert_id}/close", response_model=AlertEventOut)
def close(alert_id: int, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    event = close_alert(db, alert_id, actor=user.username)
    if not event:
        raise HTTPException(status_code=404, detail="Alert event not found.")
    write_audit_log(db, user.username, "CLOSE_ALERT", "AlertEvent", str(event.id), {"status": event.status})
    return event


@router.post("/events/{alert_id}/feedback", response_model=FeedbackOut)
def submit_feedback(
    alert_id: int,
    payload: FeedbackCreate,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    event = db.get(AlertEvent, alert_id)
    if not event:
        raise HTTPException(status_code=404, detail="Alert event not found.")
    feedback = create_feedback(db, alert_id, payload, given_by=user.username)
    write_audit_log(db, user.username, "SUBMIT_ALERT_FEEDBACK", "AlertEvent", str(alert_id), payload.model_dump())
    return feedback
