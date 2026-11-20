"""Background reminder loop (plain asyncio: no APScheduler dependency for two periodic jobs).
ponytail: runs in every backend replica; with >1 replica add a DB advisory lock or move to a worker."""
import asyncio
import os

from app.db.session import SessionLocal
from app.services import reminder

INTERVAL_SECONDS = 600


def run_once() -> dict:
    db = SessionLocal()
    try:
        out = {"24h": reminder.send_reminder_24h(db), "1h": reminder.send_reminder_1h(db)}
        if os.getenv("SAAS_BILLING_AUTO", "0") == "1":  # off by default: superadmin runs it from the UI
            from datetime import datetime, timedelta

            from app.services.saas_billing import run_billing

            prev = (datetime.utcnow().replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
            out["billing"] = run_billing(db, prev)
        return out
    finally:
        db.close()


async def loop() -> None:
    while True:
        try:
            await asyncio.to_thread(run_once)
        except Exception as exc:  # noqa: BLE001 - keep the loop alive
            print(f"Reminder loop error: {exc}")
        await asyncio.sleep(INTERVAL_SECONDS)
