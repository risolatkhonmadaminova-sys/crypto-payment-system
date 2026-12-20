"""
Payment and refund state machines.

Every status change in the application goes through
ensure_transition(), so the allowed lifecycle is defined in one place.

Payment lifecycle
-----------------

    awaiting_customer_approval
        |  customer submits a transaction hash
        v
    pending_confirmation --(transaction rejected)--> awaiting_customer_approval
        |  transaction verified on Sepolia
        v
    confirmed
        |  refund transaction verified on Sepolia
        v
    refunded

    awaiting_customer_approval --(cancelled)--> failed

Refund lifecycle
----------------

    pending
        |  merchant submits a refund transaction hash
        v
    pending_confirmation --(transaction rejected)--> pending
        |  refund transaction verified on Sepolia
        v
    confirmed
"""

from enum import Enum


class PaymentStatus(str, Enum):
    AWAITING_CUSTOMER_APPROVAL = "awaiting_customer_approval"
    PENDING_CONFIRMATION = "pending_confirmation"
    CONFIRMED = "confirmed"
    FAILED = "failed"
    REFUNDED = "refunded"


class RefundStatus(str, Enum):
    PENDING = "pending"
    PENDING_CONFIRMATION = "pending_confirmation"
    CONFIRMED = "confirmed"


class TransactionStatus(str, Enum):
    """Status of a submitted blockchain transaction."""

    PENDING = "pending"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"


PAYMENT_TRANSITIONS = {
    PaymentStatus.AWAITING_CUSTOMER_APPROVAL: {
        PaymentStatus.PENDING_CONFIRMATION,
        PaymentStatus.FAILED,
    },
    PaymentStatus.PENDING_CONFIRMATION: {
        PaymentStatus.CONFIRMED,
        PaymentStatus.AWAITING_CUSTOMER_APPROVAL,
    },
    PaymentStatus.CONFIRMED: {
        PaymentStatus.REFUNDED,
    },
    PaymentStatus.FAILED: set(),
    PaymentStatus.REFUNDED: set(),
}

REFUND_TRANSITIONS = {
    RefundStatus.PENDING: {
        RefundStatus.PENDING_CONFIRMATION,
    },
    RefundStatus.PENDING_CONFIRMATION: {
        RefundStatus.CONFIRMED,
        RefundStatus.PENDING,
    },
    RefundStatus.CONFIRMED: set(),
}

# The only change an API client may make by hand.
# All other changes are made by the payment and refund flows
# after blockchain verification.
MANUAL_PAYMENT_TRANSITIONS = {
    PaymentStatus.AWAITING_CUSTOMER_APPROVAL: {
        PaymentStatus.FAILED,
    },
}


class InvalidStatusTransitionError(ValueError):
    pass


def can_transition(transitions, current, new) -> bool:
    try:
        current = type(new)(current)
    except ValueError:
        return False

    return new in transitions.get(current, set())


def ensure_transition(transitions, current, new):
    """Raise InvalidStatusTransitionError if current -> new is not allowed."""

    if not can_transition(transitions, current, new):
        current_value = getattr(current, "value", current)

        raise InvalidStatusTransitionError(
            f"Cannot change status from {current_value} to {new.value}"
        )
