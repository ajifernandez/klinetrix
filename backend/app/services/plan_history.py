"""Audit trail for commercial changes (inspired by Plytix plan/module history)."""
from sqlalchemy.orm import Session

from app.models.addon import PlanChangeLog


def log_change(db: Session, clinic_id: int, user, action: str, detail: str = "") -> None:
    db.add(PlanChangeLog(clinic_id=clinic_id, user_id=getattr(user, "id", None), user_email=getattr(user, "email", None),
                         action=action, detail=detail))
    db.commit()
