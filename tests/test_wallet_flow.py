"""
Wallet verification with a real Ethereum signature on a real database.

Covers test cases: TC-CW-004, TC-CW-011, TC-CW-012
"""

import pytest
from eth_account import Account
from eth_account.messages import encode_defunct

from app.services.wallet_service import (
    create_wallet_challenge,
    verify_wallet_signature,
    WalletSignatureInvalidError
)
from app.services.payment_service import create_payment
from app.schemas.payment import PaymentCreate


def sign(message, account):
    signed = Account.sign_message(encode_defunct(text=message), account.key)
    return "0x" + signed.signature.hex().removeprefix("0x")


# TC-CW-011: Signature marks the declared wallet as verified,
# after which the customer can create a payment
def test_tc_cw_011_signature_verifies_wallet_and_allows_payment(
    db_session,
    make_customer
):
    account = Account.create()
    customer = make_customer(wallet_address=account.address, verified=False)

    challenge = create_wallet_challenge(
        db_session,
        customer.id,
        account.address
    )

    result = verify_wallet_signature(
        db_session,
        customer.id,
        challenge["nonce"],
        sign(challenge["message"], account)
    )

    assert result["verified"] is True
    assert result["access_token"]

    db_session.refresh(customer)
    assert customer.wallet_verified_at is not None
    assert customer.wallet_verified is True

    payment = create_payment(
        db_session,
        PaymentCreate(
            customer_id=customer.id,
            order_id="ORDER-AFTER-VERIFY",
            amount="0.01",
            currency="ETH"
        ),
        "key-after-verify"
    )
    assert payment.status == "awaiting_customer_approval"


# TC-CW-012: A signature from another wallet does not verify the customer
def test_tc_cw_012_signature_from_other_wallet_rejected(
    db_session,
    make_customer
):
    owner = Account.create()
    attacker = Account.create()
    customer = make_customer(wallet_address=owner.address, verified=False)

    challenge = create_wallet_challenge(
        db_session,
        customer.id,
        owner.address
    )

    with pytest.raises(WalletSignatureInvalidError):
        verify_wallet_signature(
            db_session,
            customer.id,
            challenge["nonce"],
            sign(challenge["message"], attacker)
        )

    db_session.refresh(customer)
    assert customer.wallet_verified_at is None
