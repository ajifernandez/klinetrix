"""Support ticket API — clinics create tickets, superadmin manages them."""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.features.identity.dependencies import get_current_user
from app.core.permissions import require_role
from app.db.session import get_db
from app.models.support import SupportMessage, SupportTicket
from app.schemas.support import (
    MessageCreate,
    MessageOut,
    TicketCreate,
    TicketListOut,
    TicketOut,
    TicketUpdate,
)

router = APIRouter(tags=["support"])

CLINIC_TICKET_STATUSES = {
    "open": "open",
    "waiting_customer": "open",
    "in_progress": "in_progress",
    "resolved": "closed",
    "closed": "closed",
}


def _clinic_ticket_status(status_value: str) -> str:
    return CLINIC_TICKET_STATUSES.get(status_value, "open")


@router.post("/support/tickets", response_model=TicketOut)
def create_ticket(
    ticket: TicketCreate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Create a new support ticket. Any authenticated clinic user can create tickets."""
    if not user.clinic_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="User has no clinic")

    t = SupportTicket(
        clinic_id=user.clinic_id,
        user_id=user.id,
        subject=ticket.subject,
        body=ticket.body,
        category=ticket.category,
        priority=ticket.priority,
    )
    db.add(t)
    db.commit()
    db.refresh(t)
    return t


@router.get("/support/tickets", response_model=list[TicketListOut])
def list_my_tickets(
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """List tickets for the current user's clinic."""
    if not user.clinic_id:
        return []
    tickets = (
        db.query(SupportTicket)
        .filter(SupportTicket.clinic_id == user.clinic_id)
        .order_by(SupportTicket.updated_at.desc())
        .all()
    )
    if user.is_superuser:
        return tickets
    return [
        TicketListOut.model_validate(ticket).model_copy(
            update={"status": _clinic_ticket_status(ticket.status)}
        )
        for ticket in tickets
    ]


@router.get("/support/tickets/{ticket_id}", response_model=TicketOut)
def get_ticket(
    ticket_id: int,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Get ticket details with messages. Clinic users see their clinic's tickets; superadmin sees all."""
    t = db.query(SupportTicket).filter(SupportTicket.id == ticket_id).first()
    if not t:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Ticket not found")

    # Authorization: superadmin sees all; clinic users see only their clinic's tickets
    if not user.is_superuser and t.clinic_id != user.clinic_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Access denied")

    if not user.is_superuser:
        ticket_out = TicketOut.model_validate(t)
        return ticket_out.model_copy(
            update={
                "status": _clinic_ticket_status(ticket_out.status),
                "messages": [message for message in ticket_out.messages if not message.is_internal],
            }
        )

    return t


@router.post("/support/tickets/{ticket_id}/messages", response_model=MessageOut)
def add_message(
    ticket_id: int,
    msg: MessageCreate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Add a message to a ticket. Internal notes only for superadmin."""
    t = db.query(SupportTicket).filter(SupportTicket.id == ticket_id).first()
    if not t:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Ticket not found")

    # Authorization
    if not user.is_superuser and t.clinic_id != user.clinic_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Access denied")

    # Only superadmin can write internal notes
    is_internal = msg.is_internal and user.is_superuser

    m = SupportMessage(
        ticket_id=ticket_id,
        user_id=user.id,
        body=msg.body,
        is_internal=is_internal,
    )
    db.add(m)

    # If superadmin replies, move to in_progress
    if user.is_superuser and t.status in ("open", "waiting_customer"):
        t.status = "in_progress"

    db.commit()
    db.refresh(m)
    return m


@router.patch("/support/tickets/{ticket_id}", response_model=TicketOut)
def update_ticket(
    ticket_id: int,
    update: TicketUpdate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Update ticket status, priority, or assignment. Superadmin only."""
    require_role(["it_admin", "superuser"])(user=user)

    t = db.query(SupportTicket).filter(SupportTicket.id == ticket_id).first()
    if not t:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Ticket not found")

    if update.status is not None:
        t.status = update.status
        if update.status == "resolved" and not t.resolved_at:
            t.resolved_at = datetime.utcnow()
        if update.status == "closed" and not t.closed_at:
            t.closed_at = datetime.utcnow()

    if update.priority is not None:
        t.priority = update.priority

    if update.assigned_to is not None:
        t.assigned_to = update.assigned_to

    db.commit()
    db.refresh(t)
    return t


# --- Superadmin endpoints ---

@router.get("/support/admin/tickets", response_model=list[TicketListOut])
def admin_list_tickets(
    status_filter: str | None = None,
    priority_filter: str | None = None,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """List all tickets across all clinics. Superadmin only."""
    require_role(["it_admin", "superuser"])(user=user)

    q = db.query(SupportTicket)
    if status_filter:
        q = q.filter(SupportTicket.status == status_filter)
    if priority_filter:
        q = q.filter(SupportTicket.priority == priority_filter)
    return q.order_by(SupportTicket.updated_at.desc()).all()


@router.get("/support/admin/stats")
def admin_stats(
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Get ticket statistics. Superadmin only."""
    require_role(["it_admin", "superuser"])(user=user)

    total = db.query(SupportTicket).count()
    by_status = {
        row[0]: row[1]
        for row in db.query(SupportTicket.status, func.count(SupportTicket.id))
        .group_by(SupportTicket.status)
        .all()
    }
    by_category = {
        row[0]: row[1]
        for row in db.query(SupportTicket.category, func.count(SupportTicket.id))
        .group_by(SupportTicket.category)
        .all()
    }
    by_priority = {
        row[0]: row[1]
        for row in db.query(SupportTicket.priority, func.count(SupportTicket.id))
        .group_by(SupportTicket.priority)
        .all()
    }
    return {
        "total": total,
        "by_status": by_status,
        "by_category": by_category,
        "by_priority": by_priority,
    }
