"""
API tests for the customer blockchain endpoints.

Covers test cases:
TC-CP-012 … TC-CP-016, TC-CP-026, TC-CP-031, TC-BC-011

The database and the blockchain are mocked.
No real transactions are sent.
"""

from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.db.database import get_db
from app.security.jwt import verify_access_token
from app.api import blockchain as blockchain_api


PAYMENT_ID = "63213223-8109-4ee4-8567-fcc14c13bb27"
CUSTOMER_WALLET = "0x" + "1" * 40
OTHER_WALLET = "0x" + "3" * 40
TRANSACTION_HASH = "0x" + "a" * 64


def create_payment(**changes):
    data = {
        "payment_id": PAYMENT_ID,
        "customer_id": 1,
        "order_id": "ORDER-TEST-001",
        "amount": Decimal("0.001"),
        "currency": "ETH",
        "wallet_address": CUSTOMER_WALLET,
        "status": "awaiting_customer_approval",
    }
    data.update(changes)
    return SimpleNamespace(**data)


@pytest.fixture
def db():
    return MagicMock()


@pytest.fixture
def client(db):

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db

    # Authenticated customer with ID 1 and a verified wallet
    app.dependency_overrides[verify_access_token] = lambda: {
        "sub": "1",
        "role": "customer",
        "wallet_address": CUSTOMER_WALLET,
    }

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


@pytest.fixture
def blockchain_must_not_be_called(monkeypatch):
    """Fail the test if the blockchain is contacted."""

    def fail(*args, **kwargs):
        raise AssertionError("Blockchain must not be called")

    monkeypatch.setattr(
        blockchain_api,
        "prepare_payment_transaction",
        fail,
    )


# TC-CP-012: Prepare a payment belonging to another customer
def test_tc_cp_012_prepare_payment_of_another_customer(
    client,
    db,
    blockchain_must_not_be_called,
):
    db.scalar.return_value = create_payment(customer_id=2)

    response = client.post(
        f"/api/blockchain/prepare-payment/{PAYMENT_ID}"
    )

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "You do not have permission to access this payment"
    )


# TC-CP-013: Wallet does not match the verified wallet
def test_tc_cp_013_prepare_payment_wallet_mismatch(
    client,
    db,
    blockchain_must_not_be_called,
):
    db.scalar.return_value = create_payment(
        wallet_address=OTHER_WALLET
    )

    response = client.post(
        f"/api/blockchain/prepare-payment/{PAYMENT_ID}"
    )

    assert response.status_code == 403
    assert response.json()["detail"] == (
        "Verified wallet does not match payment wallet"
    )


# TC-CP-014: Payment is not awaiting customer approval
@pytest.mark.parametrize(
    "payment_status",
    ["confirmed", "failed", "refunded"],
)
def test_tc_cp_014_prepare_payment_wrong_status(
    client,
    db,
    blockchain_must_not_be_called,
    payment_status,
):
    db.scalar.return_value = create_payment(status=payment_status)

    response = client.post(
        f"/api/blockchain/prepare-payment/{PAYMENT_ID}"
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Payment is not awaiting customer approval"
    )


# TC-CP-015: Submit an invalid transaction hash
@pytest.mark.parametrize(
    "transaction_hash",
    [
        "0x123",
        "a" * 66,
        "0x" + "z" * 64,
        "0x" + "a" * 65,
    ],
)
def test_tc_cp_015_save_invalid_transaction_hash(
    client,
    transaction_hash,
):
    response = client.post(
        "/api/blockchain/save-transaction",
        json={
            "payment_id": PAYMENT_ID,
            "transaction_hash": transaction_hash,
        },
    )

    assert response.status_code == 422


# TC-CP-016: Submit a valid payment transaction hash
def test_tc_cp_016_save_valid_transaction_hash(
    client,
    db,
    monkeypatch,
):
    db.scalar.return_value = create_payment()

    captured = {}

    def mock_submit(db, payment_id, transaction_hash):
        captured["payment_id"] = payment_id
        captured["transaction_hash"] = transaction_hash

        # Not mined yet: the API answers at once
        return {
            "payment_id": payment_id,
            "status": "pending_confirmation",
            "transaction_hash": transaction_hash,
            "transaction_status": "pending",
            "failure_reason": None,
            "network": "sepolia",
            "message": "Transaction is waiting to be mined",
        }

    monkeypatch.setattr(
        blockchain_api,
        "submit_payment_transaction",
        mock_submit,
    )

    response = client.post(
        "/api/blockchain/save-transaction",
        json={
            "payment_id": PAYMENT_ID,
            "transaction_hash": TRANSACTION_HASH,
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "pending_confirmation"
    assert data["transaction_status"] == "pending"
    assert data["transaction_hash"] == TRANSACTION_HASH

    # The hash is passed on for blockchain verification.
    assert captured == {
        "payment_id": PAYMENT_ID,
        "transaction_hash": TRANSACTION_HASH,
    }


# TC-CP-026 (API): a wrong transaction is answered with HTTP 400
def test_tc_cp_026_save_rejected_transaction_returns_400(
    client,
    db,
    monkeypatch,
):
    db.scalar.return_value = create_payment()

    def mock_submit(db, payment_id, transaction_hash):
        raise ValueError(
            "Transaction amount does not match the expected amount"
        )

    monkeypatch.setattr(
        blockchain_api,
        "submit_payment_transaction",
        mock_submit,
    )

    response = client.post(
        "/api/blockchain/save-transaction",
        json={
            "payment_id": PAYMENT_ID,
            "transaction_hash": TRANSACTION_HASH,
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Transaction amount does not match the expected amount"
    )


# TC-CP-031: Payment status check by the payment owner
def test_tc_cp_031_payment_status_check(client, db, monkeypatch):
    db.scalar.return_value = create_payment(status="pending_confirmation")

    monkeypatch.setattr(
        blockchain_api,
        "refresh_payment_status",
        lambda db, payment_id: {
            "payment_id": payment_id,
            "status": "confirmed",
            "transaction_hash": TRANSACTION_HASH,
            "transaction_status": "confirmed",
            "failure_reason": None,
            "network": "sepolia",
            "message": "Payment confirmed",
        },
    )

    response = client.get(f"/api/blockchain/payment-status/{PAYMENT_ID}")

    assert response.status_code == 200
    assert response.json()["status"] == "confirmed"


# TC-CP-031: Status of another customer's payment is not visible
def test_tc_cp_031_payment_status_of_another_customer(
    client,
    db,
    monkeypatch,
):
    db.scalar.return_value = create_payment(customer_id=2)

    def must_not_run(db, payment_id):
        raise AssertionError("Status must not be checked")

    monkeypatch.setattr(
        blockchain_api,
        "refresh_payment_status",
        must_not_run,
    )

    response = client.get(f"/api/blockchain/payment-status/{PAYMENT_ID}")

    assert response.status_code == 403


# TC-CP-031: Status check requires a customer JWT
def test_tc_cp_031_payment_status_requires_authentication(db):

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as test_client:
            response = test_client.get(
                f"/api/blockchain/payment-status/{PAYMENT_ID}"
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 401


# TC-BC-011: Blockchain provider is unavailable
def test_tc_bc_011_blockchain_provider_unavailable(
    client,
    monkeypatch,
):

    def provider_down(wallet_address):
        raise ConnectionError("RPC provider is not reachable")

    monkeypatch.setattr(
        blockchain_api,
        "get_wallet_balance",
        provider_down,
    )

    response = client.get(
        f"/api/blockchain/balance/{CUSTOMER_WALLET}"
    )

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "Blockchain service is temporarily unavailable"
    )


# TC-BC-011: Provider failure while preparing a payment
def test_tc_bc_011_prepare_payment_provider_unavailable(
    client,
    db,
    monkeypatch,
):
    db.scalar.return_value = create_payment()

    def provider_down(sender_address, amount_eth):
        raise ConnectionError("RPC provider is not reachable")

    monkeypatch.setattr(
        blockchain_api,
        "prepare_payment_transaction",
        provider_down,
    )

    response = client.post(
        f"/api/blockchain/prepare-payment/{PAYMENT_ID}"
    )

    assert response.status_code == 503
    assert response.json()["detail"] == (
        "Could not prepare blockchain transaction"
    )
