"""Background reminder & billing loop (plain asyncio: no APScheduler dependency).
ponytail: runs in every backend replica; with >1 replica add a DB advisory lock or move to a worker."""
import asyncio
import logging
import os

from app.db.session import SessionLocal
from app.services import reminder

INTERVAL_SECONDS = int(os.getenv("REMINDER_INTERVAL_SECONDS", "600"))
logger = logging.getLogger(__name__)

# Trial reminder days remaining: 4 (day 10), 2 (day 12), 0 (day 14 — last day)
TRIAL_REMINDER_DAYS = [4, 2, 0]


def _run_billing_auto(db) -> dict:
    """Run SaaS billing for the current month and the previous month (idempotent).

    Returns a dict with results per month.
    """
    from datetime import datetime, timedelta

    from app.services.saas_billing import run_billing

    now = datetime.utcnow()
    current_month = now.strftime("%Y-%m")
    prev_month = (now.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")

    results = {}
    for month in [current_month, prev_month]:
        try:
            results[month] = run_billing(db, month)
        except Exception as exc:  # noqa: BLE001
            logger.error("Billing error for %s: %s", month, exc, exc_info=True)
            results[month] = {"error": str(exc)}
    return results


def run_once() -> dict:
    db = SessionLocal()
    try:
        out = {"24h": reminder.send_reminder_24h(db), "1h": reminder.send_reminder_1h(db)}
        out["trial_reminders"] = send_trial_reminders(db)
        if os.getenv("SAAS_BILLING_AUTO", "1") == "1":  # enabled by default
            out["billing"] = _run_billing_auto(db)
        return out
    finally:
        db.close()


def run_billing_manual(month: str | None = None) -> dict:
    """Run billing on-demand (for manual trigger via API or CLI).

    If month is None, runs for the current month.
    Returns the run_billing() output dict.
    """
    from datetime import datetime

    from app.services.saas_billing import run_billing

    if month is None:
        month = datetime.utcnow().strftime("%Y-%m")

    db = SessionLocal()
    try:
        result = run_billing(db, month)
        logger.info("Manual billing for %s: %s", month, result)
        return {"month": month, **result}
    except Exception as exc:  # noqa: BLE001
        logger.error("Manual billing error for %s: %s", month, exc, exc_info=True)
        return {"month": month, "error": str(exc)}
    finally:
        db.close()


def send_trial_reminders(db) -> int:
    """Send trial reminder emails to clinics approaching trial expiry.

    Checks clinics in 'trial' status and sends emails when days remaining
    matches TRIAL_REMINDER_DAYS (4, 2, 0). Uses RedisStore to track
    which reminders have been sent to avoid duplicates.

    Returns the number of emails sent.
    """
    from datetime import datetime, timedelta

    from app.models.clinic import Clinic
    from app.services.email import get_email_service
    from app.services.redis_store import store

    now = datetime.utcnow()
    sent = 0
    email_svc = get_email_service()

    trial_clinics = db.query(Clinic).filter(
        Clinic.status == "trial",
        Clinic.trial_ends_at.isnot(None)
    ).all()

    for clinic in trial_clinics:
        days_left = (clinic.trial_ends_at.date() - now.date()).days
        
        # Check if we should send a reminder for this days_left value
        if days_left not in TRIAL_REMINDER_DAYS:
            # Also send if days_left is negative but close to 0 (last day edge case)
            if days_left == -1 and 0 in TRIAL_REMINDER_DAYS:
                days_left = 0
            else:
                continue
        
        # Idempotency key: one reminder per clinic per days_left value
        reminder_key = f"trial_reminder:{clinic.id}:{days_left}"
        if store.is_in_set(reminder_key):
            continue
        
        # Get clinic owner's email — try clinic.email first, then first user
        to_email = clinic.email
        full_name = clinic.name or ""
        if not to_email:
            from app.models.membership import ClinicMembership
            from app.models.user import User

            owner_membership = (
                db.query(ClinicMembership)
                .join(User, User.id == ClinicMembership.user_id)
                .filter(
                    ClinicMembership.clinic_id == clinic.id,
                    ClinicMembership.status == "active",
                    ClinicMembership.role == "owner",
                    User.is_active.is_(True),
                )
                .first()
            )
            owner = owner_membership.user if owner_membership else None
            if owner:
                to_email = owner.email
                full_name = owner.full_name or ""
        
        if not to_email:
            continue
        
        try:
            email_svc.send_trial_reminder_email(to_email, full_name, days_left)
            # Mark as sent with 24h expiry to allow re-sending next cycle
            store.add_to_set(reminder_key, "sent", ttl=86400)
            sent += 1
            logger.info(
                "Trial reminder sent to %s (clinic %s, %d days left)",
                to_email, clinic.id, days_left
            )
        except Exception as exc:  # noqa: BLE001
            logger.error("Trial reminder failed for clinic %s: %s", clinic.id, exc)

    return sent


async def loop() -> None:
    while True:
        try:
            await asyncio.to_thread(run_once)
        except Exception as exc:  # noqa: BLE001 - keep the loop alive
            logger.error("Reminder loop error: %s", exc)
        await asyncio.sleep(INTERVAL_SECONDS)
