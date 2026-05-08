from datetime import datetime, timedelta

from app.core.security import create_access_token, decode_access_token, authenticate_demo_user, require_roles, CurrentUser
from app.services.sla_service import sla_due_at, update_sla_status, SLA_MINUTES
from app.db.models import AlertEvent


def test_jwt_token_roundtrip():
    token = create_access_token("admin", "Admin")
    user = decode_access_token(token)
    assert user.username == "admin"
    assert user.role == "Admin"


def test_demo_user_authentication():
    user = authenticate_demo_user("viewer", "viewer123")
    assert user is not None
    assert user.role == "Viewer"


def test_sla_due_time_and_breach_detection():
    created = datetime.utcnow() - timedelta(minutes=20)
    due = sla_due_at(created, "critical")
    assert due == created + timedelta(minutes=SLA_MINUTES["critical"])
    event = AlertEvent(
        report_id=1,
        kpi_name="failed_transaction_count",
        actual_value=900,
        expected_lower=50,
        expected_upper=300,
        anomaly_score=1.0,
        severity="critical",
        alert_message="test",
        created_at=created,
        sla_due_at=due,
    )
    update_sla_status(event, now=datetime.utcnow())
    assert event.sla_breached is True
