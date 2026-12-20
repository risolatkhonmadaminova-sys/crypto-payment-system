from decimal import Decimal
from pydantic import BaseModel, Field
from typing import Literal
from enum import Enum
from datetime import datetime

class PaymentCreate(BaseModel):
    customer_id: int
    order_id: str
    amount: Decimal = Field(gt=0)
    currency: Literal["ETH"]


class CustomerPaymentCreate(BaseModel):
    order_id: str = Field(min_length=1, max_length=255)
    amount: Decimal = Field(gt=0)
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


class PaymentStatus(str, Enum):
    AWAITING_CUSTOMER_APPROVAL = "awaiting_customer_approval"
    PENDING_CONFIRMATION = "pending_confirmation"
    CONFIRMED = "confirmed"
    FAILED = "failed"
    REFUNDED = "refunded"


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

    model_config = {"from_attributes": True}


class MerchantPaymentListResponse(BaseModel):
    items: list[MerchantPaymentDetails]
    total: int
    skip: int
    limit: int