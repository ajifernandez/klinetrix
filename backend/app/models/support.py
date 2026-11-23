"""Support ticket system — clinics can create tickets, superadmin manages them."""
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.db.session import Base


class SupportTicket(Base):
    __tablename__ = "support_tickets"

    id = Column(Integer, primary_key=True, index=True)
    # Clinic that created the ticket
    clinic_id = Column(Integer, ForeignKey("clinics.id"), nullable=False, index=True)
    # User within the clinic that created it
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    subject = Column(String(500), nullable=False)
    body = Column(Text, nullable=False)
    category = Column(
        Enum("general", "billing", "technical", "feature_request", "bug", name="ticket_categories"),
        default="general",
        nullable=False,
    )
    status = Column(
        Enum("open", "in_progress", "waiting_customer", "resolved", "closed", name="ticket_statuses"),
        default="open",
        nullable=False,
        index=True,
    )
    priority = Column(
        Enum("low", "medium", "high", "critical", name="ticket_priorities"),
        default="medium",
        nullable=False,
    )
    # Assigned to (superadmin user)
    assigned_to = Column(Integer, ForeignKey("users.id"), nullable=True)
    resolved_at = Column(DateTime, nullable=True)
    closed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    messages = relationship("SupportMessage", back_populates="ticket", cascade="all, delete-orphan")
    clinic = relationship("Clinic", backref="support_tickets")


class SupportMessage(Base):
    __tablename__ = "support_messages"

    id = Column(Integer, primary_key=True, index=True)
    ticket_id = Column(Integer, ForeignKey("support_tickets.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    body = Column(Text, nullable=False)
    # True if sent by superadmin (internal note if is_internal=True)
    is_internal = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    ticket = relationship("SupportTicket", back_populates="messages")
