from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.db.database import get_db
from app.services.monitoring_service import get_drift_report
from app.ml.retraining_orchestrator import collect_drift_signals
from app.schemas import DriftReport

router = APIRouter(prefix="/monitoring", tags=["Monitoring"])


@router.get("/drift", response_model=DriftReport)
def drift(report_id: int = Query(...), kpi_name: str = Query(...), db: Session = Depends(get_db)):
    return get_drift_report(db, report_id, kpi_name)


@router.get("/drift/all")
def drift_all(db: Session = Depends(get_db)):
    return collect_drift_signals(db)
