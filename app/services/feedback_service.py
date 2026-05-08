from sqlalchemy.orm import Session
from app.db.models import AlertFeedback
from app.schemas import FeedbackCreate


def create_feedback(db: Session, alert_event_id: int, payload: FeedbackCreate, given_by: str | None = None) -> AlertFeedback:
    feedback = AlertFeedback(
        alert_event_id=alert_event_id,
        feedback=payload.feedback,
        comment=payload.comment,
        given_by=given_by,
    )
    db.add(feedback)
    db.commit()
    db.refresh(feedback)
    return feedback
