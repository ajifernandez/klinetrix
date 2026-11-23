"""Pydantic schemas for support ticket system."""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class TicketCreate(BaseModel):
    subject: str
    body: str
    category: str = "general"
    priority: str = "medium"


class MessageCreate(BaseModel):
    body: str
    is_internal: bool = False


class TicketUpdate(BaseModel):
    status: Optional[str] = None
    priority: Optional[str] = None
    assigned_to: Optional[int] = None


class MessageOut(BaseModel):
    id: int
    ticket_id: int
    user_id: int
    body: str
    is_internal: bool
    created_at: datetime

    class Config:
        from_attributes = True


class TicketOut(BaseModel):
    id: int
    clinic_id: int
    user_id: int
    subject: str
    body: str
    category: str
    status: str
    priority: str
    assigned_to: Optional[int]
    resolved_at: Optional[datetime]
    closed_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime
    messages: list[MessageOut] = []

    class Config:
        from_attributes = True


class TicketListOut(BaseModel):
    id: int
    subject: str
    category: str
    status: str
    priority: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
