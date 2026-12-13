"""Drain historical PostgreSQL WhatsApp jobs during the compatibility period."""
import asyncio
import logging
import os

from app.services.whatsapp_queue import loop


def main() -> None:
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
    asyncio.run(loop())


if __name__ == "__main__":
    main()