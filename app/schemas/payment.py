from decimal import Decimal
from pydantic import BaseModel, Field
from typing import Literal
from enum import Enum
from datetime import datetime

# Re-exported for backwards compatibility.
from app.core.statuses import PaymentStatus  # noqa: F401


# Amounts are stored as NUMERIC(18, 8): at most 8 decimal places.
# Larger precision is rejected instead of being rounded silently.
AmountField = Field(gt=0, max_digits=18, decimal_places=8)


class PaymentCreate(BaseModel):
    customer_id: int = Field(gt=0)
    order_id: str = Field(min_length=1, max_length=100)
    amount: Decimal = AmountField
    currency: Literal["ETH"]


class CustomerPaymentCreate(BaseModel):
    order_id: str = Field(min_length=1, max_length=100)
    amount: Decimal = AmountField
    currency: Literal["ETH"]


class PaymentResponse(BaseModel):
    payment_id: str
    customer_id: int
    order_id: str
    amount: Decimal
    currency: str
    status: str
    message: str


class PaymentDetails(BaseModel):
    payment_id: str
    customer_id: int
    order_id: str
    amount: Decimal
    currency: str
    wallet_address: str
    status: str

    model_config = {"from_attributes": True}


class ManualPaymentStatus(str, Enum):
    # The only status an API client may set by hand.
    # "confirmed" is set only after blockchain verification.
    FAILED = "failed"


class PaymentStatusUpdate(BaseModel):
    status: ManualPaymentStatus

class MerchantPaymentDetails(BaseModel):
    payment_id: str
    customer_id: int
    order_id: str
    amount: Decimal
    currency: str
    wallet_address: str
    status: str
    created_at: datetime

    transaction_hash: str | None = None
    network: str | None = None

    refund_status: str | None = None
    refund_transaction_hash: str | None = None
    refund_created_at: datetime | None = None

    can_refund: bool
    can_continue_refund: bool
    can_check_refund: bool = False

    model_config = {"from_attributes": True}


class MerchantPaymentListResponse(BaseModel):
    items: list[MerchantPaymentDetails]
    total: int
    skip: int
    limit: int