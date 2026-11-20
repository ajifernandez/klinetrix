"""Audit log service for recording and querying access logs."""
from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from app.models.audit import AuditLog


def log_access(
    db: Session,
    action: str,
    resource_type: str,
    resource_id: int,
    user_id: Optional[int] = None,
    user_email: Optional[str] = None,
    patient_id: Optional[int] = None,
    clinic_id: Optional[int] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
    details: Optional[str] = None,
) -> AuditLog:
    """Record an audit log entry."""
    entry = AuditLog(
        user_id=user_id,
        user_email=user_email,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        patient_id=patient_id,
        clinic_id=clinic_id,
        ip_address=ip_address,
        user_agent=user_agent,
        details=details,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def get_patient_audit_logs(
    db: Session,
    patient_id: int,
    limit: int = 100,
    offset: int = 0,
) -> list[AuditLog]:
    """Get all audit logs for a specific patient."""
    return (
        db.query(AuditLog)
        .filter(AuditLog.patient_id == patient_id)
        .order_by(AuditLog.created_at.desc())
        .limit(limit)
        .offset(offset)
        .all()
    )


def get_clinic_audit_logs(
    db: Session,
    clinic_id: int,
    limit: int = 100,
    offset: int = 0,
) -> list[AuditLog]:
    """Get all audit logs for a specific clinic."""
    return (
        db.query(AuditLog)
        .filter(AuditLog.clinic_id == clinic_id)
        .order_by(AuditLog.created_at.desc())
        .limit(limit)
        .offset(offset)
        .all()
    )


def purge_old_logs(db: Session, retention_days: int = 365) -> int:
    """Delete audit logs older than retention period. Returns count of deleted logs."""
    cutoff = datetime.utcnow()
    from datetime import timedelta
    cutoff -= timedelta(days=retention_days)
    count = db.query(AuditLog).filter(AuditLog.created_at < cutoff).count()
    db.query(AuditLog).filter(AuditLog.created_at < cutoff).delete()
    db.commit()
    return count
