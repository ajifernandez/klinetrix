from datetime import datetime

from sqlalchemy import (
    Column,
    DateTime,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)

from app.db.session import Base


class NotificationDelivery(Base):
    """Encrypted delivery state identified only by opaque contract IDs."""

    __tablename__ = "notification_deliveries"
    __table_args__ = (
        UniqueConstraint(
            "source_event_id", "channel", name="uq_notification_source_channel"
        ),
        UniqueConstraint("idempotency_key", name="uq_notification_idempotency_key"),
        Index("ix_notification_deliveries_due", "status", "available_at"),
        Index("ix_notification_deliveries_tenant_created", "tenant_id", "created_at"),
        Index("ix_notification_deliveries_group_id", "notification_group_id"),
        Index("ix_notification_deliveries_appointment_id", "appointment_id"),
    )

    id = Column(String(36), primary_key=True)
    tenant_id = Column(String(128), nullable=False)
    request_id = Column(String(128), nullable=False)
    source_event_id = Column(String(36), nullable=False)
    source_event_type = Column(String(100), nullable=False)
    appointment_id = Column(String(36), nullable=True)
    reminder_kind = Column(String(20), nullable=True)
    notification_group_id = Column(String(36), nullable=True)
    idempotency_key = Column(String(180), nullable=False)
    channel = Column(String(20), nullable=False)
    template_key = Column(String(64), nullable=False)
    recipient_encrypted = Column(Text, nullable=True)
    recipient_label_encrypted = Column(Text, nullable=True)
    payload_encrypted = Column(Text, nullable=True)
    status = Column(String(20), nullable=False, default="queued", index=True)
    attempts = Column(Integer, nullable=False, default=0)
    max_attempts = Column(Integer, nullable=False, default=5)
    available_at = Column(DateTime, nullable=False, default=datetime.utcnow, index=True)
    locked_at = Column(DateTime, nullable=True)
    sent_at = Column(DateTime, nullable=True)
    provider = Column(String(80), nullable=True)
    provider_message_id = Column(String(160), nullable=True)
    last_error = Column(String(64), nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow, index=True)
    updated_at = Column(
        DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )