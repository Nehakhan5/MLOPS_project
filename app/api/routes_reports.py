from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select
from app.db.database import get_db
from app.db.models import Report, ReportKPI
from app.schemas import ReportOut, KPIOut, MetricIn
from app.services.alert_service import ingest_metric_and_generate_alerts
from app.services.audit_service import write_audit_log
from app.core.security import CurrentUser, get_current_user

router = APIRouter(tags=["Reports and ingestion"])


@router.get("/reports", response_model=list[ReportOut])
def list_reports(db: Session = Depends(get_db)):
    return db.execute(select(Report).order_by(Report.id)).scalars().all()


@router.get("/reports/{report_id}/kpis", response_model=list[KPIOut])
def list_report_kpis(report_id: int, db: Session = Depends(get_db)):
    rows = db.execute(select(ReportKPI).where(ReportKPI.report_id == report_id)).scalars().all()
    if not rows:
        raise HTTPException(status_code=404, detail="No KPIs found for report.")
    return rows


@router.post("/ingest/report-data")
def ingest_report_data(
    payload: MetricIn,
    db: Session = Depends(get_db),
    user: CurrentUser = Depends(get_current_user),
):
    history, events, suppressed = ingest_metric_and_generate_alerts(db, payload)
    write_audit_log(
        db,
        actor=user.username,
        action="INGEST_REPORT_METRIC",
        entity_type="ReportMetricHistory",
        entity_id=str(history.id),
        details={"alerts_generated": len(events), "kpi_name": payload.kpi_name},
    )
    return {
        "metric_id": history.id,
        "alerts_generated": len(events),
        "alerts_suppressed": len(suppressed),
        "alert_ids": [event.id for event in events],
        "suppressed_alert_ids": [event.id for event in suppressed],
    }
