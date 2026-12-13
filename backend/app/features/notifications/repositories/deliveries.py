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
        notification_group_id=notification_group_id,
        idempotency_key=idempotency_key,
        channel=channel,
        template_key=template_key,
        recipient_encrypted=encrypt_data(json.dumps(recipient, ensure_ascii=False)),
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