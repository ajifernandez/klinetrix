"""Dedicated clinical reminder event producer; no provider delivery occurs here."""
import asyncio
import logging
import os

from app.db.session import SessionLocal
from app.services import reminder


INTERVAL_SECONDS = int(os.getenv("REMINDER_INTERVAL_SECONDS", "600"))
logger = logging.getLogger(__name__)


def run_once() -> dict[str, int]:
    session = SessionLocal()
    try:
        return {
            "24h": reminder.send_reminder_24h(session),
            "1h": reminder.send_reminder_1h(session),
        }
    finally:
        session.close()


async def loop() -> None:
    while True:
        try:
            await asyncio.to_thread(run_once)
        except Exception as error:  # noqa: BLE001 - keep the scheduler alive
            logger.error("Clinical reminder scheduler error: %s", type(error).__name__)
        await asyncio.sleep(INTERVAL_SECONDS)


def main() -> None:
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
    asyncio.run(loop())


if __name__ == "__main__":
    main()