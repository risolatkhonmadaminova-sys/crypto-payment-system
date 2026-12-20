"""
Background confirmation of pending blockchain transactions.

The customer's browser polls the payment status, but it may be closed
before the transaction is mined. This task checks every pending payment
and refund at a fixed interval, so they are confirmed anyway.

Every check locks the database row, so it is safe to run next to the
status polling and on several server instances.
"""

import asyncio
import logging
import os

from app.db.database import SessionLocal
from app.services.payment_service import (
    pending_payment_ids,
    refresh_payment_status
)
from app.services.refund_service import (
    pending_refund_payment_ids,
    refresh_refund_status
)


logger = logging.getLogger("app")

# 0 disables the background task (used in automated tests).
RECONCILER_INTERVAL_SECONDS = float(
    os.getenv("RECONCILER_INTERVAL_SECONDS", "20")
)


def reconcile_once() -> int:
    """Check all pending payments and refunds once. Returns the count."""

    checked = 0
    db = SessionLocal()

    try:
        for payment_id in pending_payment_ids(db):
            try:
                refresh_payment_status(db, payment_id)
                checked += 1
            except Exception:
                logger.exception(
                    "Background payment check failed: payment_id=%s",
                    payment_id
                )

        for payment_id in pending_refund_payment_ids(db):
            try:
                refresh_refund_status(db, payment_id)
                checked += 1
            except Exception:
                logger.exception(
                    "Background refund check failed: payment_id=%s",
                    payment_id
                )
    finally:
        db.close()

    return checked


async def reconcile_forever(interval: float):
    while True:
        await asyncio.sleep(interval)

        try:
            await asyncio.to_thread(reconcile_once)
        except Exception:
            logger.exception("Background transaction check failed")
