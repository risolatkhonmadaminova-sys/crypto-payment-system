
from decimal import Decimal
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.db.database import get_db
from app.security.api_key import verify_api_key
from app.api import payments as payments_api
from app.security.jwt import (
    verify_access_token,
    verify_merchant_access_token
)
from datetime import datetime, timezone

# --------------------------------------------------
# Test data
# --------------------------------------------------

API_KEY = "test-api-key"

PAYMENT_ID = "test-payment-123"

PAYMENT_DATA = {
    "customer_id": 1,
    "order_id": "ORDER-TEST-001",
    "amount": "0.001",
    "currency": "ETH"
}


def create_mock_payment():
    return SimpleNamespace(
        payment_id=PAYMENT_ID,
        customer_id=1,
        order_id="ORDER-TEST-001",
        amount=Decimal("0.001"),
        currency="ETH",
        wallet_address="0x1234567890123456789012345678901234567890",
        status="awaiting_customer_approval"
    )


# --------------------------------------------------
# Fixtures
# --------------------------------------------------

@pytest.fixture
def client():

    def override_get_db():
        yield object()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[verify_api_key] = lambda: API_KEY

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


# --------------------------------------------------
# Test 1: Create payment
# --------------------------------------------------

def test_create_payment_success(client, monkeypatch):

    def mock_create_payment(db, payment, idempotency_key):
        return create_mock_payment()

    monkeypatch.setattr(
        payments_api,
        "create_payment",
        mock_create_payment
    )

    response = client.post(
        "/api/payments",
        json=PAYMENT_DATA,
        headers={
            "Idempotency-Key": "test-key-001"
        }
    )

    assert response.status_code == 201

    data = response.json()

    assert data["payment_id"] == PAYMENT_ID
    assert data["customer_id"] == 1
    assert data["order_id"] == "ORDER-TEST-001"
    assert data["currency"] == "ETH"
    assert data["status"] == "awaiting_customer_approval"
    assert data["message"] == "Payment request created successfully"


# --------------------------------------------------
# Test 2: Get all payments
# --------------------------------------------------

def test_get_all_payments(client, monkeypatch):

    mock_payment = create_mock_payment()

    def mock_get_payments(db, skip, limit):
        return [mock_payment]

    monkeypatch.setattr(
        payments_api,
        "get_payments",
        mock_get_payments
    )

    response = client.get("/api/payments")

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 1
    assert data[0]["payment_id"] == PAYMENT_ID
    assert data[0]["customer_id"] == 1
    assert data[0]["currency"] == "ETH"


# --------------------------------------------------
# Test 3: Get one payment
# --------------------------------------------------

def test_get_payment_success(client, monkeypatch):

    mock_payment = create_mock_payment()

    def mock_get_payment(db, payment_id):
        return mock_payment

    monkeypatch.setattr(
        payments_api,
        "get_payment",
        mock_get_payment
    )

    response = client.get(
        f"/api/payments/{PAYMENT_ID}"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["payment_id"] == PAYMENT_ID
    assert data["order_id"] == "ORDER-TEST-001"
    assert data["wallet_address"] == mock_payment.wallet_address


# --------------------------------------------------
# Test 4: Update payment status
# --------------------------------------------------

def test_update_payment_status_success(client, monkeypatch):

    mock_payment = create_mock_payment()
    mock_payment.status = "failed"

    def mock_update_payment_status(db, payment_id, new_status):
        return mock_payment

    monkeypatch.setattr(
        payments_api,
        "update_payment_status",
        mock_update_payment_status
    )

    response = client.patch(
        f"/api/payments/{PAYMENT_ID}/status",
        json={
            "status": "failed"
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["payment_id"] == PAYMENT_ID
    assert data["status"] == "failed"


# --------------------------------------------------
# Test 4b: Payment cannot be confirmed through the API
# --------------------------------------------------

@pytest.mark.parametrize(
    "requested_status",
    ["confirmed", "pending_confirmation", "refunded"]
)
def test_update_payment_status_rejects_manual_confirmation(
    client,
    monkeypatch,
    requested_status
):

    def mock_update_payment_status(db, payment_id, new_status):
        raise AssertionError("Service must not be called")

    monkeypatch.setattr(
        payments_api,
        "update_payment_status",
        mock_update_payment_status
    )

    response = client.patch(
        f"/api/payments/{PAYMENT_ID}/status",
        json={
            "status": requested_status
        }
    )

    assert response.status_code == 422


# --------------------------------------------------
# Test 5: Missing API Key
# --------------------------------------------------

def test_missing_api_key(client):

    app.dependency_overrides.pop(verify_api_key)

    response = client.get("/api/payments")

    assert response.status_code == 401

    assert response.json()["detail"] == (
        "Invalid or missing API Key"
    )

    app.dependency_overrides[verify_api_key] = lambda: API_KEY


# --------------------------------------------------
# Test 6: Missing Idempotency-Key
# --------------------------------------------------

def test_missing_idempotency_key(client):

    response = client.post(
        "/api/payments",
        json=PAYMENT_DATA
    )

    assert response.status_code == 422


# --------------------------------------------------
# Test 7: Invalid payment amount
# --------------------------------------------------

def test_invalid_payment_amount(client):

    invalid_data = {
        "customer_id": 1,
        "order_id": "ORDER-TEST-002",
        "amount": "-0.001",
        "currency": "ETH"
    }

    response = client.post(
        "/api/payments",
        json=invalid_data,
        headers={
            "Idempotency-Key": "test-key-002"
        }
    )

    assert response.status_code == 422


# --------------------------------------------------
# Customer payment endpoint tests
# --------------------------------------------------

def test_create_customer_payment_success(client, monkeypatch):

    captured = {}

    def mock_create_payment(db, payment, idempotency_key):
        captured["payment"] = payment
        captured["idempotency_key"] = idempotency_key
        return create_mock_payment()

    monkeypatch.setattr(
        payments_api,
        "create_payment",
        mock_create_payment
    )

    app.dependency_overrides[verify_access_token] = lambda: {
        "sub": "1",
        "role": "customer",
        "wallet_address": "0x1234567890123456789012345678901234567890"
    }

    response = client.post(
        "/api/payments/customer",
        json={
            "order_id": "ORDER-CUSTOMER-001",
            "amount": "0.001",
            "currency": "ETH"
        },
        headers={
            "Idempotency-Key": "customer-test-key-001"
        }
    )

    assert response.status_code == 201

    data = response.json()

    assert data["payment_id"] == PAYMENT_ID
    assert data["customer_id"] == 1
    assert data["status"] == "awaiting_customer_approval"

    # Customer ID must come from JWT.
    assert captured["payment"].customer_id == 1
    assert captured["payment"].order_id == "ORDER-CUSTOMER-001"
    assert captured["idempotency_key"] == "customer-test-key-001"


def test_create_customer_payment_requires_authentication(client):

    response = client.post(
        "/api/payments/customer",
        json={
            "order_id": "ORDER-CUSTOMER-002",
            "amount": "0.001",
            "currency": "ETH"
        },
        headers={
            "Idempotency-Key": "customer-test-key-002"
        }
    )

    assert response.status_code == 401

# --------------------------------------------------
# Merchant Dashboard API tests
# --------------------------------------------------

def create_mock_merchant_payment():
    return SimpleNamespace(
        payment_id=PAYMENT_ID,
        customer_id=1,
        order_id="ORDER-TEST-001",
        amount=Decimal("0.001"),
        currency="ETH",
        wallet_address="0x1234567890123456789012345678901234567890",
        status="confirmed",
        created_at=datetime(2026, 11, 30, tzinfo=timezone.utc),
        transaction_hash="0x" + "a" * 64,
        network="sepolia",
        refund_status=None,
        refund_transaction_hash=None,
        refund_created_at=None,
        can_refund=True,
        can_continue_refund=False
    )


def test_merchant_get_payments_success(client, monkeypatch):

    mock_payment = create_mock_merchant_payment()

    app.dependency_overrides[verify_merchant_access_token] = lambda: {
        "sub": "merchant",
        "role": "merchant",
        "wallet_address": "0x1234567890123456789012345678901234567890"
    }

    monkeypatch.setattr(
        payments_api,
        "get_merchant_payments",
        lambda db, skip, limit, search: {
            "items": [mock_payment],
            "total": 1,
            "skip": skip,
            "limit": limit
        }
    )

    response = client.get("/api/payments/merchant")

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert len(data["items"]) == 1
    assert data["items"][0]["payment_id"] == PAYMENT_ID
    assert data["items"][0]["status"] == "confirmed"
    assert data["items"][0]["can_refund"] is True


def test_merchant_payments_search_and_pagination(client, monkeypatch):

    captured = {}

    app.dependency_overrides[verify_merchant_access_token] = lambda: {
        "sub": "merchant",
        "role": "merchant",
        "wallet_address": "0x1234567890123456789012345678901234567890"
    }

    def mock_get_merchant_payments(db, skip, limit, search):
        captured["skip"] = skip
        captured["limit"] = limit
        captured["search"] = search

        return {
            "items": [],
            "total": 0,
            "skip": skip,
            "limit": limit
        }

    monkeypatch.setattr(
        payments_api,
        "get_merchant_payments",
        mock_get_merchant_payments
    )

    response = client.get(
        "/api/payments/merchant",
        params={
            "skip": 5,
            "limit": 10,
            "search": "ORDER-TEST"
        }
    )

    assert response.status_code == 200
    assert captured["skip"] == 5
    assert captured["limit"] == 10
    assert captured["search"] == "ORDER-TEST"


def test_merchant_payments_requires_merchant_auth(client):

    app.dependency_overrides.pop(
        verify_merchant_access_token,
        None
    )

    response = client.get("/api/payments/merchant")

    assert response.status_code == 401

# --------------------------------------------------
# TC-CP-004: Create payment with zero amount
# --------------------------------------------------

def test_tc_cp_004_zero_payment_amount(client, monkeypatch):

    def mock_create_payment(db, payment, idempotency_key):
        raise AssertionError("Service must not be called")

    monkeypatch.setattr(
        payments_api,
        "create_payment",
        mock_create_payment
    )

    response = client.post(
        "/api/payments",
        json={
            "customer_id": 1,
            "order_id": "ORDER-TEST-ZERO",
            "amount": "0",
            "currency": "ETH"
        },
        headers={
            "Idempotency-Key": "test-key-zero"
        }
    )

    assert response.status_code == 422


# --------------------------------------------------
# TC-CP-005: Create payment with unsupported currency
# --------------------------------------------------

@pytest.mark.parametrize("currency", ["BTC", "USDT", "eth", ""])
def test_tc_cp_005_unsupported_currency(client, monkeypatch, currency):

    def mock_create_payment(db, payment, idempotency_key):
        raise AssertionError("Service must not be called")

    monkeypatch.setattr(
        payments_api,
        "create_payment",
        mock_create_payment
    )

    response = client.post(
        "/api/payments",
        json={
            "customer_id": 1,
            "order_id": "ORDER-TEST-CURRENCY",
            "amount": "0.001",
            "currency": currency
        },
        headers={
            "Idempotency-Key": f"test-key-currency-{currency}"
        }
    )

    assert response.status_code == 422


# --------------------------------------------------
# TC-CP-034: Amount precision and order ID length (DEF-009, DEF-013)
# --------------------------------------------------

@pytest.mark.parametrize(
    "field, value",
    [
        ("amount", "0.000000001"),     # 9 decimal places
        ("amount", "12345678901.12345678"),  # 19 digits: more than NUMERIC(18, 8)
        ("order_id", "O" * 101),       # longer than the database column
        ("order_id", ""),
    ],
)
def test_tc_cp_034_amount_precision_and_order_id_length(
    client,
    monkeypatch,
    field,
    value
):

    def mock_create_payment(db, payment, idempotency_key):
        raise AssertionError("Service must not be called")

    monkeypatch.setattr(
        payments_api,
        "create_payment",
        mock_create_payment
    )

    data = {
        "customer_id": 1,
        "order_id": "ORDER-TEST-LIMITS",
        "amount": "0.01",
        "currency": "ETH"
    }
    data[field] = value

    response = client.post(
        "/api/payments",
        json=data,
        headers={"Idempotency-Key": f"test-key-limits-{field}-{len(value)}"}
    )

    assert response.status_code == 422
