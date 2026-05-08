import numpy as np
from sqlalchemy.orm import Session
from sqlalchemy import select
from app.db.models import ReportMetricHistory
from app.core.config import get_settings


def population_stability_index(reference: list[float], current: list[float], buckets: int = 10) -> float:
    ref = np.array(reference, dtype=float)
    cur = np.array(current, dtype=float)
    ref = ref[~np.isnan(ref)]
    cur = cur[~np.isnan(cur)]
    if len(ref) < buckets or len(cur) < buckets:
        return 0.0

    breakpoints = np.percentile(ref, np.linspace(0, 100, buckets + 1))
    breakpoints = np.unique(breakpoints)
    if len(breakpoints) < 3:
        return 0.0

    ref_counts, _ = np.histogram(ref, bins=breakpoints)
    cur_counts, _ = np.histogram(cur, bins=breakpoints)

    ref_perc = ref_counts / max(ref_counts.sum(), 1)
    cur_perc = cur_counts / max(cur_counts.sum(), 1)
    ref_perc = np.where(ref_perc == 0, 0.0001, ref_perc)
    cur_perc = np.where(cur_perc == 0, 0.0001, cur_perc)
    psi = np.sum((cur_perc - ref_perc) * np.log(cur_perc / ref_perc))
    return float(psi)


def get_drift_report(db: Session, report_id: int, kpi_name: str) -> dict:
    rows = db.execute(
        select(ReportMetricHistory)
        .where(ReportMetricHistory.report_id == report_id, ReportMetricHistory.kpi_name == kpi_name)
        .order_by(ReportMetricHistory.report_date.desc())
        .limit(150)
    ).scalars().all()

    values = [r.kpi_value for r in rows]
    current = values[:30]
    reference = values[30:150]
    psi = population_stability_index(reference, current)
    drift = psi >= get_settings().drift_psi_threshold
    message = "Data drift detected; retraining is recommended." if drift else "No significant drift detected."
    return {
        "report_id": report_id,
        "kpi_name": kpi_name,
        "psi_score": round(psi, 4),
        "drift_detected": drift,
        "message": message,
    }
