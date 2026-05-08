from __future__ import annotations

import hashlib
import json
from datetime import datetime
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AlertConfig, AlertRuleExperiment, AlertEvent, AlertFeedback
from app.schemas import ABTestCreate, MetricIn


def deterministic_bucket(metric: MetricIn) -> int:
    raw = f"{metric.report_id}|{metric.kpi_name}|{metric.branch_id}|{metric.region_id}|{metric.channel}|{metric.report_date}"
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    return int(digest[:8], 16) % 100


def select_variant_configs(configs: list[AlertConfig], metric: MetricIn) -> list[AlertConfig]:
    champions = [cfg for cfg in configs if cfg.variant_name == "champion"]
    challengers = [cfg for cfg in configs if cfg.variant_name == "challenger"]
    if not champions or not challengers:
        return configs

    challenger_percent = max([cfg.traffic_percent for cfg in challengers] or [10])
    if deterministic_bucket(metric) < challenger_percent:
        return challengers
    return champions


def create_ab_test(db: Session, payload: ABTestCreate) -> AlertRuleExperiment:
    champion = db.get(AlertConfig, payload.champion_config_id)
    challenger = db.get(AlertConfig, payload.challenger_config_id)
    if champion:
        champion.variant_name = "champion"
        champion.traffic_percent = payload.champion_traffic_percent
        champion.experiment_name = payload.name
        champion.status = "active"
    if challenger:
        challenger.variant_name = "challenger"
        challenger.traffic_percent = payload.challenger_traffic_percent
        challenger.experiment_name = payload.name
        challenger.status = "active"

    experiment = AlertRuleExperiment(**payload.model_dump(), status="running")
    db.add(experiment)
    db.commit()
    db.refresh(experiment)
    return experiment


def experiment_metrics(db: Session, experiment_name: str | None = None) -> dict:
    query = select(AlertEvent.experiment_group, AlertFeedback.feedback).join(
        AlertFeedback, AlertFeedback.alert_event_id == AlertEvent.id, isouter=True
    )
    if experiment_name:
        query = query.join(AlertConfig, AlertConfig.id == AlertEvent.alert_config_id).where(AlertConfig.experiment_name == experiment_name)
    rows = db.execute(query).all()
    result: dict[str, dict] = {}
    for group, feedback in rows:
        group = group or "none"
        bucket = result.setdefault(group, {"alerts": 0, "feedback": {}, "precision": 0.0})
        bucket["alerts"] += 1
        if feedback:
            bucket["feedback"][feedback] = bucket["feedback"].get(feedback, 0) + 1
    for bucket in result.values():
        total_feedback = sum(bucket["feedback"].values())
        if total_feedback:
            bucket["precision"] = round(bucket["feedback"].get("true_alert", 0) / total_feedback, 4)
    return result


def close_experiment_and_choose_winner(db: Session, experiment_id: int) -> dict:
    experiment = db.get(AlertRuleExperiment, experiment_id)
    if not experiment:
        return {"error": "Experiment not found"}
    metrics = experiment_metrics(db, experiment.name)
    champion_precision = metrics.get("champion", {}).get("precision", 0.0)
    challenger_precision = metrics.get("challenger", {}).get("precision", 0.0)
    winner = "challenger" if challenger_precision > champion_precision else "champion"
    experiment.status = "completed"
    experiment.ended_at = datetime.utcnow()
    experiment.metrics_json = json.dumps({"winner": winner, "metrics": metrics})
    db.commit()
    return {"experiment_id": experiment_id, "winner": winner, "metrics": metrics}
