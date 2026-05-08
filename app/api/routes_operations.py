from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.security import CurrentUser, get_current_user, require_roles
from app.db.database import get_db
from app.db.models import NotificationLog
from app.schemas import BackfillRequest, NotificationTestRequest
from app.services.audit_service import write_audit_log
from app.services.backfill_service import backfill_csv
from app.services.notification_service import send_notification

router = APIRouter(prefix="/ops", tags=["Operations"])


@router.post("/backfill/historical")
def run_backfill(payload: BackfillRequest, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    require_roles(user, {"Admin", "ML Engineer"})
    run = backfill_csv(db, payload.csv_path, payload.batch_id, payload.partition_output_dir)
    write_audit_log(db, user.username, "RUN_HISTORICAL_BACKFILL", "BackfillRun", str(run.id), payload.model_dump())
    return {
        "id": run.id,
        "status": run.status,
        "rows_loaded": run.rows_loaded,
        "batch_id": run.batch_id,
        "error_message": run.error_message,
    }


@router.post("/notifications/test")
def test_notification(payload: NotificationTestRequest, db: Session = Depends(get_db), user: CurrentUser = Depends(get_current_user)):
    require_roles(user, {"Admin", "Risk Officer"})
    # Create a log-only notification test; no alert event required.
    log = NotificationLog(
        channel=payload.channel,
        target=payload.target,
        status="dry_run",
        payload_json=payload.model_dump_json(),
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    write_audit_log(db, user.username, "TEST_NOTIFICATION", "NotificationLog", str(log.id), payload.model_dump())
    return {"id": log.id, "channel": log.channel, "status": log.status, "target": log.target}
