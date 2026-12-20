
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from eth_account import Account
from eth_account.messages import encode_defunct
from web3 import Web3

from app.services import merchant_auth_service


MERCHANT_WALLET = Web3.to_checksum_address(
    merchant_auth_service.MERCHANT_WALLET_ADDRESS
)

OTHER_WALLET = Account.create()


@pytest.fixture
def db():
    return MagicMock()


def create_challenge(
    customer_id=None,
    used_at=None,
    expired=False,
    wallet_address=MERCHANT_WALLET
):
    expires_at = datetime.now(timezone.utc)

    if expired:
        expires_at -= timedelta(minutes=1)
    else:
        expires_at += timedelta(minutes=5)

    return SimpleNamespace(
        customer_id=customer_id,
        wallet_address=wallet_address,
        nonce="test-nonce-123",
        message="Crypto Payment System Merchant Verification",
        expires_at=expires_at,
        used_at=used_at
    )


def sign_message(message, account):
    encoded_message = encode_defunct(text=message)
    signed = Account.sign_message(
        encoded_message,
        private_key=account.key
    )
    return signed.signature.hex()


def test_create_merchant_challenge_success(db, monkeypatch):
    captured = {}

    def mock_add(challenge):
        captured["challenge"] = challenge

    monkeypatch.setattr(
        merchant_auth_service.secrets,
        "token_hex",
        lambda _: "test-nonce"
    )

    db.add.side_effect = mock_add
    db.refresh.side_effect = lambda challenge: None

    result = merchant_auth_service.create_merchant_challenge(
        db,
        MERCHANT_WALLET
    )

    challenge = captured["challenge"]

    assert result["nonce"] == "test-nonce"
    assert challenge.customer_id is None
    assert challenge.wallet_address == MERCHANT_WALLET
    assert "test-nonce" in challenge.message
    assert result["expires_at"]

    db.add.assert_called_once()
    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(challenge)


def test_create_merchant_challenge_invalid_address(db):
    with pytest.raises(
        ValueError,
        match="Invalid Ethereum wallet address"
    ):
        merchant_auth_service.create_merchant_challenge(
            db,
            "invalid-address"
        )

    db.add.assert_not_called()
    db.commit.assert_not_called()


def test_create_merchant_challenge_unauthorized_wallet(db):
    with pytest.raises(
        ValueError,
        match="configured merchant wallet"
    ):
        merchant_auth_service.create_merchant_challenge(
            db,
            OTHER_WALLET.address
        )

    db.add.assert_not_called()
    db.commit.assert_not_called()



def test_verify_merchant_signature_success(db, monkeypatch):
    account = Account.create()

    message = "Merchant verification test"
    signature = sign_message(message, account)

    test_wallet = Web3.to_checksum_address(account.address)

    monkeypatch.setattr(
        merchant_auth_service,
        "MERCHANT_WALLET_ADDRESS",
        test_wallet
    )

    challenge = create_challenge(
        wallet_address=test_wallet
    )
    challenge.message = message

    db.scalar.return_value = challenge

    monkeypatch.setattr(
        merchant_auth_service,
        "create_merchant_access_token",
        lambda wallet_address: "test-merchant-token"
    )

    result = merchant_auth_service.verify_merchant_signature(
        db,
        challenge.nonce,
        signature
    )

    assert result["verified"] is True
    assert result["wallet_address"] == test_wallet
    assert result["access_token"] == "test-merchant-token"
    assert result["token_type"] == "bearer"

    assert challenge.used_at is not None
    db.commit.assert_called_once()


def test_verify_merchant_challenge_not_found(db):
    db.scalar.return_value = None

    with pytest.raises(
        ValueError,
        match="Merchant challenge not found"
    ):
        merchant_auth_service.verify_merchant_signature(
            db,
            "unknown-nonce",
            "0x1234"
        )


def test_verify_customer_challenge_rejected(db):
    challenge = create_challenge(customer_id=1)
    db.scalar.return_value = challenge

    with pytest.raises(
        ValueError,
        match="not a merchant challenge"
    ):
        merchant_auth_service.verify_merchant_signature(
            db,
            challenge.nonce,
            "0x1234"
        )


def test_verify_used_challenge_rejected(db):
    challenge = create_challenge(
        used_at=datetime.now(timezone.utc)
    )
    db.scalar.return_value = challenge

    with pytest.raises(
        ValueError,
        match="already been used"
    ):
        merchant_auth_service.verify_merchant_signature(
            db,
            challenge.nonce,
            "0x1234"
        )


def test_verify_expired_challenge_rejected(db):
    challenge = create_challenge(expired=True)
    db.scalar.return_value = challenge

    with pytest.raises(
        ValueError,
        match="has expired"
    ):
        merchant_auth_service.verify_merchant_signature(
            db,
            challenge.nonce,
            "0x1234"
        )


def test_verify_challenge_with_wrong_wallet_rejected(db, monkeypatch):
    challenge = create_challenge(
        wallet_address=OTHER_WALLET.address
    )
    db.scalar.return_value = challenge

    with pytest.raises(
        ValueError,
        match="Invalid merchant wallet"
    ):
        merchant_auth_service.verify_merchant_signature(
            db,
            challenge.nonce,
            "0x1234"
        )


def test_verify_invalid_signature_rejected(db):
    challenge = create_challenge()
    db.scalar.return_value = challenge

    with pytest.raises(
        ValueError,
        match="Invalid merchant signature"
    ):
        merchant_auth_service.verify_merchant_signature(
            db,
            challenge.nonce,
            "invalid-signature"
        )


def test_verify_signature_from_another_wallet_rejected(db, monkeypatch):
    account = Account.create()
    message = "Merchant verification test"
    signature = sign_message(message, account)

    challenge = create_challenge()
    challenge.message = message
    db.scalar.return_value = challenge

    with pytest.raises(
        ValueError,
        match="does not belong to merchant wallet"
    ):
        merchant_auth_service.verify_merchant_signature(
            db,
            challenge.nonce,
            signature
        )

    db.commit.assert_not_called()
