from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import Payment
from app.core.statuses import PaymentStatus
from app.blockchain.blockchain_service import (
    get_wallet_balance,
    prepare_payment_transaction,
    BlockchainUnavailableError
)
from app.schemas.blockchain import (
    PreparedTransactionResponse,
    WalletBalanceResponse,
    TransactionHashCreate,
    TransactionHashResponse
)
from app.services.payment_service import (
    submit_payment_transaction,
    refresh_payment_status,
    PaymentNotFoundError
)
from app.security.jwt import verify_access_token
from app.security.rate_limiter import limiter


router = APIRouter(
    prefix="/api/blockchain",
    tags=["Blockchain"]
)


def get_customer_payment(
    db: Session,
    payment_id: str,
    token_data: dict
) -> Payment:
    """
    Load a payment that belongs to the authenticated customer
    and to the customer's verified wallet.
    """

    try:
        customer_id = int(token_data["sub"])
    except (KeyError, ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token"
        )

    payment = db.scalar(
        select(Payment).where(Payment.payment_id == payment_id)
    )

    if payment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payment not found"
        )

    if payment.customer_id != customer_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this payment"
        )

    token_wallet = token_data.get("wallet_address") or ""

    if (
        not payment.wallet_address
        or payment.wallet_address.lower() != token_wallet.lower()
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Verified wallet does not match payment wallet"
        )

    return payment


@router.get(
    "/balance/{wallet_address}",
    response_model=WalletBalanceResponse
)
@limiter.limit("30/minute")
def get_wallet_balance_endpoint(
    request: Request,
    wallet_address: str
):
    try:
        return get_wallet_balance(wallet_address)

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error)
        )

    except Exception:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Blockchain service is temporarily unavailable"
        )


@router.post(
    "/prepare-payment/{payment_id}",
    response_model=PreparedTransactionResponse
)
def prepare_payment_endpoint(
    payment_id: str,
    db: Session = Depends(get_db),
    token_data: dict = Depends(verify_access_token)
):
    payment = get_customer_payment(db, payment_id, token_data)

    if payment.status != PaymentStatus.AWAITING_CUSTOMER_APPROVAL.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Payment is not awaiting customer approval"
        )

    try:
        transaction = prepare_payment_transaction(
            sender_address=payment.wallet_address,
            amount_eth=payment.amount
        )

        return {
            "from_address": transaction["from"],
            "to_address": transaction["to"],
            "value_wei": transaction["value_wei"],
            "chain_id": transaction["chain_id"],
            "estimated_gas": transaction["estimated_gas"],
            "estimated_gas_fee_wei": transaction["estimated_gas_fee_wei"]
        }

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error)
        )

    except Exception:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not prepare blockchain transaction"
        )


@router.post(
    "/save-transaction",
    response_model=TransactionHashResponse
)
def save_transaction_endpoint(
    data: TransactionHashCreate,
    db: Session = Depends(get_db),
    token_data: dict = Depends(verify_access_token)
):
    """
    Save the customer's transaction hash.

    Responds immediately. The payment status is "confirmed" when the
    transaction is already mined, otherwise "pending_confirmation":
    then poll GET /api/blockchain/payment-status/{payment_id}.
    """

    get_customer_payment(db, data.payment_id, token_data)

    try:
        return submit_payment_transaction(
            db=db,
            payment_id=data.payment_id,
            transaction_hash=data.transaction_hash
        )

    except PaymentNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payment not found"
        )

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error)
        )


@router.get(
    "/payment-status/{payment_id}",
    response_model=TransactionHashResponse
)
def payment_status_endpoint(
    payment_id: str,
    db: Session = Depends(get_db),
    token_data: dict = Depends(verify_access_token)
):
    """Check the payment transaction once and return the current status."""

    get_customer_payment(db, payment_id, token_data)

    try:
        return refresh_payment_status(db, payment_id)

    except PaymentNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payment not found"
        )

    except BlockchainUnavailableError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Blockchain service is temporarily unavailable"
        )
