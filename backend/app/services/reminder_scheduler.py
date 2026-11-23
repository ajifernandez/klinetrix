"""Background reminder & billing loop (plain asyncio: no APScheduler dependency).
ponytail: runs in every backend replica; with >1 replica add a DB advisory lock or move to a worker."""
import asyncio
import logging
import os

from app.db.session import SessionLocal
from app.services import reminder

INTERVAL_SECONDS = int(os.getenv("REMINDER_INTERVAL_SECONDS", "600"))
logger = logging.getLogger(__name__)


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


async def loop() -> None:
    while True:
        try:
            await asyncio.to_thread(run_once)
        except Exception as exc:  # noqa: BLE001 - keep the loop alive
            logger.error("Reminder loop error: %s", exc)
        await asyncio.sleep(INTERVAL_SECONDS)
