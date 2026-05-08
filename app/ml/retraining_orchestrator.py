from __future__ import annotations

import json
from datetime import datetime
from sqlalchemy import distinct, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core import metrics as prom_metrics
from app.db.models import ModelRegistry, ReportMetricHistory, RetrainingRun
from app.ml.model_evaluation import feedback_metrics, latest_champion, parse_metrics, should_promote_new_model
from app.ml.model_rollback import rollback_to_previous_champion
from app.ml.train import train_isolation_forest
from app.services.monitoring_service import get_drift_report


def collect_drift_signals(db: Session) -> dict:
    rows = db.execute(
        select(distinct(ReportMetricHistory.report_id), ReportMetricHistory.kpi_name)
    ).all()
    reports = []
    max_psi = 0.0
    drift_detected = False
    for report_id, kpi_name in rows:
        report = get_drift_report(db, int(report_id), str(kpi_name))
        max_psi = max(max_psi, float(report["psi_score"]))
        drift_detected = drift_detected or bool(report["drift_detected"])
        reports.append(report)
    return {"drift_detected": drift_detected, "max_psi_score": max_psi, "reports": reports}


def should_retrain(db: Session, force: bool = False) -> tuple[bool, str, dict]:
    settings = get_settings()
    drift = collect_drift_signals(db)
    feedback = feedback_metrics(db)
    if force:
        return True, "force=True", {"drift": drift, "feedback": feedback}
    if drift["drift_detected"]:
        return True, "data drift detected", {"drift": drift, "feedback": feedback}
    if feedback["feedback_total"] >= 10 and feedback["false_positive_rate"] >= settings.retrain_false_positive_threshold:
        return True, "false positive rate threshold breached", {"drift": drift, "feedback": feedback}
    return False, "no drift and feedback gate not breached", {"drift": drift, "feedback": feedback}


def run_retraining_pipeline(db: Session, force: bool = False, trigger_type: str = "scheduled") -> dict:
    champion = latest_champion(db)
    old_version = champion.model_version if champion else None
    do_retrain, reason, signals = should_retrain(db, force=force)

    run = RetrainingRun(
        trigger_type=trigger_type,
        trigger_reason=reason,
        drift_detected=signals["drift"]["drift_detected"],
        max_psi_score=signals["drift"]["max_psi_score"],
        old_model_version=old_version,
        status="started",
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    if not do_retrain:
        run.action_taken = "skipped"
        run.status = "completed"
        run.metrics_json = json.dumps(signals)
        run.finished_at = datetime.utcnow()
        db.commit()
        prom_metrics.model_retraining_total.labels(status="skipped").inc()
        return _response(run, "Retraining skipped because no actionable drift or feedback signal was found.", signals)

    try:
        result = train_isolation_forest(model_dir=get_settings().model_dir)
        version = f"v{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
        old_metrics = parse_metrics(champion)
        new_feedback = feedback_metrics(db)
        new_metrics = {**result["metrics"], **new_feedback}
        promote, promotion_reason = should_promote_new_model(old_metrics, new_metrics)

        registry = ModelRegistry(
            model_name="isolation_forest",
            model_version=version,
            model_path=result["model_path"],
            metrics_json=json.dumps(new_metrics),
            status="challenger",
            traffic_percent=10,
            is_active=False,
        )
        db.add(registry)
        db.commit()
        db.refresh(registry)

        run.new_model_version = version
        signals["promotion_reason"] = promotion_reason
        signals["new_model_metrics"] = new_metrics
        signals["old_model_metrics"] = old_metrics

        if promote:
            if champion:
                champion.status = "archived"
                champion.is_active = False
                champion.traffic_percent = 0
            registry.status = "champion"
            registry.is_active = True
            registry.traffic_percent = 100
            registry.promoted_at = datetime.utcnow()
            run.action_taken = "promoted"
            message = "New model trained and promoted to champion."
        else:
            rollback_result = rollback_to_previous_champion(db, reason=promotion_reason)
            registry.status = "rolled_back"
            registry.is_active = False
            registry.traffic_percent = 0
            run.action_taken = "rolled_back"
            signals["rollback"] = rollback_result
            message = "New model was rejected and rollback was executed."

        run.status = "completed"
        run.metrics_json = json.dumps(signals, default=str)
        run.finished_at = datetime.utcnow()
        db.commit()
        prom_metrics.model_retraining_total.labels(status=run.action_taken).inc()
        db.refresh(run)
        return _response(run, message, signals)
    except Exception as exc:  # noqa: BLE001
        run.status = "failed"
        run.action_taken = "failed"
        signals["error"] = str(exc)
        run.metrics_json = json.dumps(signals, default=str)
        run.finished_at = datetime.utcnow()
        db.commit()
        prom_metrics.model_retraining_total.labels(status="failed").inc()
        return _response(run, f"Retraining failed: {exc}", signals)


def _response(run: RetrainingRun, message: str, metrics: dict) -> dict:
    return {
        "run_id": run.id,
        "status": run.status,
        "action_taken": run.action_taken,
        "drift_detected": run.drift_detected,
        "max_psi_score": round(run.max_psi_score or 0.0, 4),
        "old_model_version": run.old_model_version,
        "new_model_version": run.new_model_version,
        "message": message,
        "metrics": metrics,
    }
