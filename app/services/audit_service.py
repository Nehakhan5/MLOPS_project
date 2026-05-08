import json
from sqlalchemy.orm import Session
from app.db.models import AuditLog


def write_audit_log(db: Session, actor: str | None, action: str, entity_type: str, entity_id: str | None = None, details: dict | None = None) -> AuditLog:
    log = AuditLog(
        actor=actor,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=json.dumps(details or {}, default=str),
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return log
