from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class CustomerCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    email: EmailStr

    # The wallet the customer will use. It is only declared here:
    # payments are allowed after the customer proves ownership by
    # signing a challenge (POST /api/wallet/challenge + /api/wallet/verify).
    wallet_address: str = Field(
        pattern=r"^0x[a-fA-F0-9]{40}$"
    )


class CustomerResponse(BaseModel):
    id: int
    full_name: str
    email: EmailStr
    wallet_address: str | None
    wallet_verified: bool = False
    wallet_verified_at: datetime | None = None

    model_config = {"from_attributes": True}
