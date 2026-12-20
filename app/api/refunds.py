
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.schemas.refund import (
    RefundCreate,
    RefundResponse,
    RefundTransactionHashCreate,
    RefundStatusResponse
)
from app.services.refund_service import (
    create_refund,
    prepare_refund,
    submit_refund_transaction,
    refresh_refund_status
)
from app.blockchain.blockchain_service import BlockchainUnavailableError
from app.security.jwt import verify_merchant_access_token


router = APIRouter(
    prefix="/api/refunds",
    tags=["Refunds"]
)


@router.post("/", response_model=RefundResponse)
def create_refund_endpoint(
    refund_data: RefundCreate,
    db: Session = Depends(get_db),
    merchant: dict = Depends(verify_merchant_access_token)
):
    try:
        refund = create_refund(
            db=db,
            payment_id=refund_data.payment_id
        )

        return {
            "payment_id": refund.payment_id,
            "amount": refund.amount,
            "from_address": refund.from_address,
            "to_address": refund.to_address,
            "transaction_hash": refund.transaction_hash,
            "status": refund.status,
            "network": "sepolia"
        }

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error)
        )


@router.post("/{payment_id}/prepare")
def prepare_refund_endpoint(
    payment_id: str,
    db: Session = Depends(get_db),
    merchant: dict = Depends(verify_merchant_access_token)
):
    try:
        return prepare_refund(
            db=db,
            payment_id=payment_id
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error)
        )

    except Exception:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not prepare refund transaction"
        )


@router.post(
    "/save-transaction",
    response_model=RefundStatusResponse
)
def save_refund_transaction_endpoint(
    data: RefundTransactionHashCreate,
    db: Session = Depends(get_db),
    merchant: dict = Depends(verify_merchant_access_token)
):
    """
    Save the refund transaction hash. Responds immediately; when the
    status is "pending_confirmation", poll GET /api/refunds/{payment_id}/status.
    """

    try:
        return submit_refund_transaction(
            db=db,
            payment_id=data.payment_id,
            transaction_hash=data.transaction_hash
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error)
        )


@router.get(
    "/{payment_id}/status",
    response_model=RefundStatusResponse
)
def refund_status_endpoint(
    payment_id: str,
    db: Session = Depends(get_db),
    merchant: dict = Depends(verify_merchant_access_token)
):
    """Check the refund transaction once and return the current status."""

    try:
        return refresh_refund_status(db=db, payment_id=payment_id)

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(error)
        )

    except BlockchainUnavailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Blockchain service is temporarily unavailable"
        )
