import json
from datetime import datetime, timedelta
from typing import Any
from uuid import uuid4

from sqlalchemy import and_, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import decrypt_data, encrypt_data
from app.features.notifications.domain.delivery import DeliveryCommand
from app.features.notifications.domain.models import NotificationDelivery


def create_delivery(
    session: Session,
    *,
    tenant_id: str,
    request_id: str,
    source_event_id: str,
    source_event_type: str,
    appointment_id: str | None,
    reminder_kind: str | None,
    notification_group_id: str | None,
    channel: str,
    template_key: str,
    recipient: dict[str, str],
    payload: dict[str, Any],
) -> tuple[NotificationDelivery, bool]:
    idempotency_key = f"{source_event_id}:{channel}"
    existing = (
        session.query(NotificationDelivery)
        .filter_by(idempotency_key=idempotency_key)
        .first()
    )
    if existing:
        return existing, False

    row = NotificationDelivery(
        id=str(uuid4()),
        tenant_id=tenant_id,
        request_id=request_id,
        source_event_id=source_event_id,
        source_event_type=source_event_type,
        appointment_id=appointment_id,
        reminder_kind=reminder_kind,
        notification_group_id=notification_group_id,
        idempotency_key=idempotency_key,
        channel=channel,
        template_key=template_key,
        recipient_encrypted=encrypt_data(json.dumps(recipient, ensure_ascii=False)),
        recipient_label_encrypted=(
            encrypt_data(recipient["display_name"])
            if recipient.get("display_name")
            else None
        ),
        payload_encrypted=encrypt_data(json.dumps(payload, ensure_ascii=False)),
    )
    try:
        with session.begin_nested():
            session.add(row)
            session.flush()
    except IntegrityError:
        existing = (
            session.query(NotificationDelivery)
            .filter_by(idempotency_key=idempotency_key)
            .one()
        )
        return existing, False
    return row, True


def decrypt_delivery(row: NotificationDelivery) -> DeliveryCommand:
    return DeliveryCommand(
        channel=row.channel,
        recipient=json.loads(decrypt_data(row.recipient_encrypted)),
        template_key=row.template_key,
        payload=json.loads(decrypt_data(row.payload_encrypted)),
    )


def cancel_pending_appointment_deliveries(
    session: Session,
    *,
    tenant_id: str,
    appointment_id: str,
    source_event_type: str,
) -> int:
    rows = (
        session.query(NotificationDelivery)
        .filter(
            NotificationDelivery.tenant_id == tenant_id,
            NotificationDelivery.appointment_id == appointment_id,
            NotificationDelivery.source_event_type == source_event_type,
            NotificationDelivery.status.in_(("queued", "processing")),
        )
        .with_for_update(skip_locked=True)
        .all()
    )
    for row in rows:
        row.status = "cancelled"
        row.locked_at = None
        row.recipient_encrypted = None
        row.recipient_label_encrypted = None
        row.payload_encrypted = None
        update_broadcast_delivery(
            session,
            tenant_id=row.tenant_id,
            group_id=row.notification_group_id,
            outcome="cancelled",
        )
    return len(rows)


def update_broadcast_delivery(
    session: Session,
    *,
    tenant_id: str,
    group_id: str | None,
    outcome: str,
) -> None:
    if not group_id or outcome not in {"sent", "failed", "cancelled"}:
        return
    try:
        clinic_id = int(tenant_id)
    except (TypeError, ValueError):
        return

    from app.models.extras import WhatsappBroadcast

    broadcast = (
        session.query(WhatsappBroadcast)
        .filter(
            WhatsappBroadcast.clinic_id == clinic_id,
            WhatsappBroadcast.notification_group_id == group_id,
        )
        .with_for_update()
        .first()
    )
    if broadcast is None:
        return
    broadcast.queued = max(0, (broadcast.queued or 0) - 1)
    if outcome == "sent":
        broadcast.sent = (broadcast.sent or 0) + 1
    elif outcome == "failed":
        broadcast.failed = (broadcast.failed or 0) + 1
    else:
        broadcast.skipped = (broadcast.skipped or 0) + 1
    if broadcast.queued:
        broadcast.status = "processing"
    else:
        broadcast.status = "completed"


def claim_next_delivery(
    session: Session,
    *,
    now: datetime,
    lease_seconds: int,
) -> NotificationDelivery | None:
    stale_before = now - timedelta(seconds=lease_seconds)
    row = (
        session.query(NotificationDelivery)
        .filter(
            or_(
                and_(
                    NotificationDelivery.status == "queued",
                    NotificationDelivery.available_at <= now,
                ),
                and_(
                    NotificationDelivery.status == "processing",
                    NotificationDelivery.locked_at <= stale_before,
                ),
            )
        )
        .order_by(NotificationDelivery.available_at, NotificationDelivery.created_at)
        .with_for_update(skip_locked=True)
        .first()
    )
    if row is None:
        return None
    row.status = "processing"
    row.locked_at = now
    row.attempts += 1
    return row


def list_tenant_deliveries(
    session: Session, tenant_id: str, *, limit: int = 50
) -> list[NotificationDelivery]:
    return (
        session.query(NotificationDelivery)
        .filter(NotificationDelivery.tenant_id == tenant_id)
        .order_by(NotificationDelivery.created_at.desc())
        .limit(max(1, min(limit, 100)))
        .all()
    )