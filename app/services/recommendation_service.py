from sqlalchemy.orm import Session
from sqlalchemy import select
from app.db.models import AlertConfig, ReportMetricHistory
from app.schemas import AlertRecommendationRequest
from app.services.alert_engine import calculate_mean_std_threshold, calculate_rolling_percentile_threshold


def get_historical_values(db: Session, request: AlertRecommendationRequest) -> list[float]:
    query = select(ReportMetricHistory).where(
        ReportMetricHistory.report_id == request.report_id,
        ReportMetricHistory.kpi_name == request.kpi_name,
    )

    if request.branch_id:
        query = query.where(ReportMetricHistory.branch_id == request.branch_id)
    if request.region_id:
        query = query.where(ReportMetricHistory.region_id == request.region_id)
    if request.channel:
        query = query.where(ReportMetricHistory.channel == request.channel)

    rows = db.execute(query.order_by(ReportMetricHistory.report_date.desc()).limit(180)).scalars().all()
    return [r.kpi_value for r in rows]


def recommend_alert_config(db: Session, request: AlertRecommendationRequest, created_by: str | None = None) -> AlertConfig:
    values = get_historical_values(db, request)

    if request.method == "mean_std":
        threshold = calculate_mean_std_threshold(values, request.sensitivity)
    else:
        threshold = calculate_rolling_percentile_threshold(values, request.sensitivity)

    severity = "medium" if request.sensitivity == "medium" else ("high" if request.sensitivity == "high" else "low")
    reason = (
        f"AI recommendation generated from {len(values)} historical records. "
        f"Normal range for {request.kpi_name} is estimated as "
        f"{threshold.lower:.2f} to {threshold.upper:.2f} using {threshold.method}."
    )

    config = AlertConfig(
        report_id=request.report_id,
        kpi_name=request.kpi_name,
        dimension_level=request.dimension_level,
        branch_id=request.branch_id,
        region_id=request.region_id,
        channel=request.channel,
        method=threshold.method,
        lower_threshold=threshold.lower,
        upper_threshold=threshold.upper,
        sensitivity=request.sensitivity,
        severity=severity,
        confidence_score=threshold.confidence_score,
        reason=reason,
        is_ai_recommended=True,
        status="pending",
        created_by=created_by,
    )
    db.add(config)
    db.commit()
    db.refresh(config)
    return config
