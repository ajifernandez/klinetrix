"""Idempotency receipts for Postmark webhook deliveries."""

from datetime import datetime

from sqlalchemy import Column, DateTime, Integer, String, UniqueConstraint

from app.db.session import Base


class PostmarkWebhookReceipt(Base):
    __tablename__ = "postmark_webhook_receipts"
    __table_args__ = (UniqueConstraint("event_key", name="uq_postmark_webhook_event_key"),)

    id = Column(Integer, primary_key=True)
    event_key = Column(String(64), nullable=False)
    message_id = Column(String(128), nullable=False, index=True)
    record_type = Column(String(32), nullable=False)
    trace_id = Column(String(128), nullable=True)
    received_at = Column(DateTime, nullable=False, default=datetime.utcnow)