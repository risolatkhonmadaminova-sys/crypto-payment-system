"""
Rules shared by payment and refund transactions.
"""

from datetime import timedelta

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.db.models import BlockchainTransaction, Refund


# A submitted transaction that is still not visible on Sepolia after
# this time is treated as dropped and rejected.
TRANSACTION_NOT_FOUND_TIMEOUT = timedelta(minutes=30)


class TransactionHashAlreadyUsedError(ValueError):
    pass


def ensure_transaction_hash_unused(
    db: Session,
    transaction_hash: str
):
    """
    A blockchain transaction can be used only once in the whole system:
    for one payment or for one refund.
    """

    normalized_hash = transaction_hash.lower()

    used_by_payment = db.scalar(
        select(BlockchainTransaction.id).where(
            func.lower(BlockchainTransaction.transaction_hash)
            == normalized_hash
        )
    )

    used_by_refund = db.scalar(
        select(Refund.id).where(
            func.lower(Refund.transaction_hash) == normalized_hash
        )
    )

    if used_by_payment is not None or used_by_refund is not None:
        raise TransactionHashAlreadyUsedError(
            "Transaction hash has already been used"
        )
