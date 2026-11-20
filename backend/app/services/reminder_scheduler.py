"""Background reminder loop (plain asyncio: no APScheduler dependency for two periodic jobs).
ponytail: runs in every backend replica; with >1 replica add a DB advisory lock or move to a worker."""
import asyncio

from app.db.session import SessionLocal
from app.services import reminder

INTERVAL_SECONDS = 600


def run_once() -> dict:
    db = SessionLocal()
    try:
        return {"24h": reminder.send_reminder_24h(db), "1h": reminder.send_reminder_1h(db)}
    finally:
        db.close()


async def loop() -> None:
    while True:
        try:
            await asyncio.to_thread(run_once)
        except Exception as exc:  # noqa: BLE001 - keep the loop alive
            print(f"Reminder loop error: {exc}")
        await asyncio.sleep(INTERVAL_SECONDS)
