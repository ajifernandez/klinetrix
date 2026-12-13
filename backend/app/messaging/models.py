from sqlalchemy import Column, DateTime, Index, Integer, JSON, String, func

from app.db.session import Base


class OutboxEvent(Base):
    __tablename__ = "outbox_events"
    __table_args__ = (
        Index(
            "ix_outbox_events_pending",
            "published_at",
            "next_attempt_at",
            "created_at",
        ),
        Index("ix_outbox_events_published_at", "published_at"),
    )

    event_id = Column(String(36), primary_key=True)
    event_type = Column(String(100), nullable=False)
    schema_version = Column(Integer, nullable=False)
    tenant_id = Column(String(128), nullable=False)
    request_id = Column(String(128), nullable=False)
    envelope = Column(JSON, nullable=False)
    attempts = Column(Integer, nullable=False, default=0, server_default="0")
    next_attempt_at = Column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    published_at = Column(DateTime(timezone=True), nullable=True)
    last_error = Column(String(128), nullable=True)
    created_at = Column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ProcessedDomainEvent(Base):
    __tablename__ = "processed_domain_events"

    consumer_name = Column(String(80), primary_key=True)
    event_id = Column(String(36), primary_key=True)
    processed_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())