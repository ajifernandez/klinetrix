"""Durable, tenant-isolated queue for WhatsApp reminders."""
import asyncio
import logging
import os
import secrets
from datetime import datetime, timedelta
from uuid import uuid4

from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import decrypt_data, encrypt_data
from app.features.notifications.domain.models import NotificationDelivery
from app.messaging.events import create_event
from app.messaging.heartbeat import write_process_heartbeat
from app.messaging.outbox import enqueue_event
from app.db.session import SessionLocal
from app.models.extras import WhatsappBroadcast, WhatsappClinicAccount, WhatsappMessageJob
from app.services import reminder

logger = logging.getLogger(__name__)
POLL_SECONDS = max(1, int(os.getenv("WHATSAPP_QUEUE_POLL_SECONDS", "5")))
BATCH_SIZE = max(1, int(os.getenv("WHATSAPP_QUEUE_BATCH_SIZE", "5")))
LEASE_SECONDS = max(120, int(os.getenv("WHATSAPP_QUEUE_LEASE_SECONDS", "180")))
MAX_ATTEMPTS = 5
RETRY_DELAYS_SECONDS = (60, 300, 900, 1800)
_last_worker_heartbeat: datetime | None = None


def ensure_clinic_account(db: Session, clinic_id: int) -> WhatsappClinicAccount:
    row = db.query(WhatsappClinicAccount).filter_by(clinic_id=clinic_id).first()
    if row:
        return row
    try:
        with db.begin_nested():
            row = WhatsappClinicAccount(clinic_id=clinic_id, state="not_linked")
            db.add(row)
            db.flush()
    except IntegrityError:
        row = db.query(WhatsappClinicAccount).filter_by(clinic_id=clinic_id).first()
    return row


def enqueue_message(
    db: Session,
    *,
    clinic_id: int,
    phone: str,
    message: str,
    message_type: str,
    requested_by_user_id: int | None = None,
    consultation_id: int | None = None,
    broadcast_id: int | None = None,
    dedupe_key: str | None = None,
) -> tuple[WhatsappMessageJob, bool]:
    """Store a message encrypted; callers commit their enclosing transaction."""
    ensure_clinic_account(db, clinic_id)
    if dedupe_key:
        existing = db.query(WhatsappMessageJob).filter_by(dedupe_key=dedupe_key).first()
        if existing:
            return existing, False

    row = WhatsappMessageJob(
        clinic_id=clinic_id,
        broadcast_id=broadcast_id,
        consultation_id=consultation_id,
        requested_by_user_id=requested_by_user_id,
        message_type=message_type,
        dedupe_key=dedupe_key,
        recipient_encrypted=encrypt_data(phone),
        message_encrypted=encrypt_data(message),
        status="queued",
        attempts=0,
        max_attempts=MAX_ATTEMPTS,
        available_at=datetime.utcnow(),
    )
    try:
        with db.begin_nested():
            db.add(row)
            db.flush()
    except IntegrityError:
        if not dedupe_key:
            raise
        return db.query(WhatsappMessageJob).filter_by(dedupe_key=dedupe_key).one(), False
    return row, True


def mask_phone(value: str | None) -> str | None:
    if not value:
        return None
    digits = "".join(char for char in value if char.isdigit())
    return f"•••• {digits[-4:]}" if len(digits) >= 4 else None


def sync_sender_account(
    db: Session, clinic_id: int, state: str, sender: dict | None = None, connected_at: str | None = None
) -> WhatsappClinicAccount:
    account = ensure_clinic_account(db, clinic_id)
    now = datetime.utcnow()
    sender = sender if isinstance(sender, dict) else {}
    phone = "".join(char for char in str(sender.get("phone") or "") if char.isdigit())
    name = str(sender.get("name") or "").strip()[:100]
    try:
        existing_phone = decrypt_data(account.sender_number_encrypted) if account.sender_number_encrypted else None
    except Exception:  # noqa: BLE001 - a rotated key means this is a new sender value
        existing_phone = None
    try:
        existing_name = decrypt_data(account.sender_name_encrypted) if account.sender_name_encrypted else None
    except Exception:  # noqa: BLE001 - a rotated key means this is a new sender value
        existing_name = None
    if phone and existing_phone != phone:
        account.sender_number_encrypted = encrypt_data(phone)
    if name and existing_name != name:
        account.sender_name_encrypted = encrypt_data(name)
    if state:
        account.state = state[:20]
    if connected_at:
        try:
            parsed = datetime.fromisoformat(connected_at.replace("Z", "+00:00"))
            account.connected_at = parsed.replace(tzinfo=None)
        except ValueError:
            account.connected_at = account.connected_at or now
    elif state == "connected" and not account.connected_at:
        account.connected_at = now
    if not account.last_seen_at or now - account.last_seen_at >= timedelta(minutes=1):
        account.last_seen_at = now
    return account


def sender_account_payload(account: WhatsappClinicAccount | None) -> dict:
    if not account:
        return {"sender_name": None, "sender_phone_masked": None, "state": "not_linked", "connected_at": None}
    try:
        name = decrypt_data(account.sender_name_encrypted) if account.sender_name_encrypted else None
        phone = decrypt_data(account.sender_number_encrypted) if account.sender_number_encrypted else None
    except Exception:  # noqa: BLE001 - malformed/rotated key must not break status reporting
        name, phone = None, None
    return {
        "sender_name": name,
        "sender_phone_masked": mask_phone(phone),
        "state": account.state,
        "connected_at": account.connected_at.isoformat() if account.connected_at else None,
    }


def sender_snapshot(db: Session, clinic_id: int) -> str | None:
    account = db.query(WhatsappClinicAccount).filter_by(clinic_id=clinic_id).first()
    payload = sender_account_payload(account)
    parts = [payload["sender_name"], payload["sender_phone_masked"]]
    value = " · ".join(part for part in parts if part)
    return value[:80] or None


def _claim_next(db: Session) -> tuple[int, int, str] | None:
    now = datetime.utcnow()
    stale_before = now - timedelta(seconds=LEASE_SECONDS)
    candidates = (
        db.query(WhatsappMessageJob.clinic_id)
        .filter(
            or_(
                (WhatsappMessageJob.status == "queued") & (WhatsappMessageJob.available_at <= now),
                (WhatsappMessageJob.status == "processing") & (WhatsappMessageJob.locked_at <= stale_before),
            )
        )
        .group_by(WhatsappMessageJob.clinic_id)
        .order_by(func.min(WhatsappMessageJob.available_at))
        .limit(50)
        .all()
    )
    for (clinic_id,) in candidates:
        account = (
            db.query(WhatsappClinicAccount)
            .filter_by(clinic_id=clinic_id)
            .with_for_update(skip_locked=True)
            .first()
        )
        if not account or (account.worker_lease_until and account.worker_lease_until > now):
            continue
        db.query(WhatsappMessageJob).filter(
            WhatsappMessageJob.clinic_id == clinic_id,
            WhatsappMessageJob.status == "processing",
            WhatsappMessageJob.locked_at <= stale_before,
        ).update(
            {"status": "queued", "locked_at": None, "available_at": now,
             "last_error": "Se recuperó un trabajo interrumpido."},
            synchronize_session=False,
        )
        job = (
            db.query(WhatsappMessageJob)
            .filter(
                WhatsappMessageJob.clinic_id == clinic_id,
                WhatsappMessageJob.status == "queued",
                WhatsappMessageJob.available_at <= now,
            )
            .order_by(WhatsappMessageJob.available_at, WhatsappMessageJob.id)
            .with_for_update(skip_locked=True)
            .first()
        )
        if not job:
            db.commit()
            continue
        token = secrets.token_urlsafe(24)
        account.worker_lease_until = now + timedelta(seconds=LEASE_SECONDS)
        account.worker_lease_token = token
        job.status = "processing"
        job.locked_at = now
        job.attempts = (job.attempts or 0) + 1
        db.commit()
        return job.id, clinic_id, token
    db.rollback()
    return None


def _refresh_broadcast(db: Session, broadcast_id: int | None) -> None:
    if not broadcast_id:
        return
    db.flush()
    broadcast = db.query(WhatsappBroadcast).filter_by(id=broadcast_id).first()
    if not broadcast:
        return
    counts = dict(
        db.query(WhatsappMessageJob.status, func.count(WhatsappMessageJob.id))
        .filter(WhatsappMessageJob.broadcast_id == broadcast_id)
        .group_by(WhatsappMessageJob.status)
        .all()
    )
    broadcast.sent = counts.get("sent", 0)
    broadcast.failed = counts.get("failed", 0)
    broadcast.queued = counts.get("queued", 0) + counts.get("processing", 0)
    if broadcast.queued:
        broadcast.status = "processing" if counts.get("processing", 0) else "queued"
    else:
        broadcast.status = "completed"


def _process_claimed(db: Session, claim: tuple[int, int, str], send_fn=None) -> None:
    job_id, clinic_id, token = claim
    job = db.query(WhatsappMessageJob).filter_by(id=job_id, clinic_id=clinic_id).first()
    if not job:
        db.rollback()
        return
    try:
        phone = decrypt_data(job.recipient_encrypted)
        message = decrypt_data(job.message_encrypted)
        broadcast_id = job.broadcast_id
        notification_id = job.notification_delivery_id or str(uuid4())
        source_event_id = job.source_event_id or str(uuid4())
        attempts = job.attempts
        max_attempts = job.max_attempts
        db.rollback()
        result = (send_fn or reminder.send_whatsapp_result)(clinic_id, phone, message)
    except Exception as exc:  # noqa: BLE001 - persist worker failures and keep the queue alive
        logger.exception("Error preparando trabajo WhatsApp %s", job_id)
        result = {"ok": False, "error": "No se pudo preparar el envío.", "status_code": 500}
        broadcast_id = None
        attempts, max_attempts = 1, MAX_ATTEMPTS

    job = db.query(WhatsappMessageJob).filter_by(id=job_id, clinic_id=clinic_id).first()
    account = db.query(WhatsappClinicAccount).filter_by(clinic_id=clinic_id).first()
    if not job:
        db.rollback()
        return

    now = datetime.utcnow()
    if result.get("ok") is True:
        job.status = "sent"
        job.sent_at = now
        job.last_error = None
        job.notification_delivery_id = notification_id
        job.source_event_id = source_event_id
        job.recipient_encrypted = None
        job.message_encrypted = None
        if result.get("sender"):
            account = sync_sender_account(db, clinic_id, "connected", result["sender"])
        else:
            account.state = "connected"
            account.last_seen_at = now
        result_payload = {
            "notification_id": notification_id,
            "source_event_id": source_event_id,
            "source_event_type": "AppointmentReminderDue",
            "channel": "whatsapp",
            "provider": "whatsapp_legacy",
            "metered": job.message_type != "test",
        }
        reminder_kind = {
            "auto_24h": "24h",
            "auto_1h": "1h",
        }.get(job.message_type, "manual")
        result_payload["reminder_kind"] = reminder_kind
        if job.consultation_id:
            result_payload["appointment_id"] = str(job.consultation_id)
        if broadcast_id:
            broadcast = db.query(WhatsappBroadcast).filter_by(id=broadcast_id).first()
            if broadcast and broadcast.notification_group_id:
                result_payload["notification_group_id"] = broadcast.notification_group_id
        enqueue_event(
            db,
            create_event(
                event_type="NotificationDeliverySucceeded",
                tenant_id=str(clinic_id),
                request_id=f"legacy-whatsapp-{job_id}",
                producer="notifications",
                payload=result_payload,
            ),
        )
    else:
        error = str(result.get("error") or "No se pudo enviar el mensaje.")[:240]
        status_code = int(result.get("status_code") or 502)
        retryable = status_code in (408, 409, 425, 429) or status_code >= 500
        job.last_error = error
        if retryable and attempts < max_attempts:
            delay = RETRY_DELAYS_SECONDS[min(attempts - 1, len(RETRY_DELAYS_SECONDS) - 1)]
            job.status = "queued"
            job.available_at = now + timedelta(seconds=delay)
            job.locked_at = None
        else:
            job.status = "failed"
            job.locked_at = None
            job.recipient_encrypted = None
            job.message_encrypted = None

    if broadcast_id:
        broadcast = db.query(WhatsappBroadcast).filter_by(id=broadcast_id).first()
        if broadcast and account and not broadcast.sender_account:
            broadcast.sender_account = sender_snapshot(db, clinic_id)

    if account and account.worker_lease_token == token:
        account.worker_lease_until = None
        account.worker_lease_token = None
    _refresh_broadcast(db, broadcast_id)
    db.commit()


def process_queue_once(db: Session | None = None, send_fn=None) -> int:
    """Process a bounded batch. `send_fn` is injectable for isolated tests."""
    owns_session = db is None
    db = db or SessionLocal()
    processed = 0
    try:
        while processed < BATCH_SIZE:
            claim = _claim_next(db)
            if not claim:
                break
            _process_claimed(db, claim, send_fn=send_fn)
            processed += 1
        return processed
    finally:
        if owns_session:
            db.close()


def broadcast_status(db: Session, clinic_id: int, broadcast_id: int) -> dict | None:
    broadcast = db.query(WhatsappBroadcast).filter_by(id=broadcast_id, clinic_id=clinic_id).first()
    if not broadcast:
        return None
    failed = []
    if broadcast.notification_group_id:
        deliveries = (
            db.query(NotificationDelivery)
            .filter(
                NotificationDelivery.tenant_id == str(clinic_id),
                NotificationDelivery.notification_group_id
                == broadcast.notification_group_id,
            )
            .order_by(NotificationDelivery.created_at, NotificationDelivery.id)
            .all()
        )
        for delivery in deliveries:
            if delivery.status == "failed":
                try:
                    patient_name = (
                        decrypt_data(delivery.recipient_label_encrypted)
                        if delivery.recipient_label_encrypted
                        else "Paciente"
                    )
                except Exception:  # noqa: BLE001 - malformed/rotated key must not hide state
                    patient_name = "Paciente"
                failed.append(
                    {
                        "id": delivery.appointment_id or delivery.id,
                        "patient": patient_name,
                        "reason": delivery.last_error or "No se pudo enviar",
                    }
                )
    else:
        jobs = (
            db.query(WhatsappMessageJob)
            .filter(
                WhatsappMessageJob.broadcast_id == broadcast_id,
                WhatsappMessageJob.clinic_id == clinic_id,
            )
            .order_by(WhatsappMessageJob.id)
            .all()
        )
        failed = [
            {
                "id": job.consultation_id or job.id,
                "patient": "Paciente",
                "reason": job.last_error or "No se pudo enviar",
            }
            for job in jobs
            if job.status == "failed"
        ]
    account = db.query(WhatsappClinicAccount).filter_by(clinic_id=clinic_id).first()
    return {
        "id": broadcast.id,
        "status": broadcast.status,
        "total": broadcast.total,
        "queued": broadcast.queued,
        "sent": broadcast.sent,
        "failed_count": broadcast.failed,
        "failed": failed,
        "skipped_count": broadcast.skipped,
        "sender_account": broadcast.sender_account or sender_snapshot(db, clinic_id),
        "requested_by": broadcast.user_name,
        "created_at": broadcast.created_at.isoformat() if broadcast.created_at else None,
        "account_state": account.state if account else "not_linked",
    }


async def loop() -> None:
    global _last_worker_heartbeat
    while True:
        _last_worker_heartbeat = datetime.utcnow()
        write_process_heartbeat(
            "whatsapp-legacy-drainer", redis_url=os.getenv("REDIS_URL") or None
        )
        try:
            await asyncio.to_thread(process_queue_once)
        except Exception as exc:  # noqa: BLE001 - keep the background worker alive
            logger.error("WhatsApp queue worker error: %s", exc, exc_info=True)
        await asyncio.sleep(POLL_SECONDS)


def worker_health_status() -> dict:
    enabled = os.getenv("WHATSAPP_QUEUE_ENABLED", "1") == "1"
    heartbeat = _last_worker_heartbeat
    stale_after = max(30, POLL_SECONDS * 3)
    active = bool(
        enabled
        and heartbeat
        and (datetime.utcnow() - heartbeat).total_seconds() <= stale_after
    )
    if not enabled:
        state = "disabled"
    elif active:
        state = "active"
    else:
        state = "stale"
    return {
        "enabled": enabled,
        "active": active,
        "state": state,
        "last_heartbeat_at": heartbeat.isoformat() if heartbeat else None,
    }