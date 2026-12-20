"""
Merchant JWT validation tests.

Covers test case TC-MA-006:
access merchant endpoints using an invalid or expired token.

These tests use the real token verification, not a mock.
"""

from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.db.database import get_db
from app.security.jwt import (
    JWT_SECRET_KEY,
    JWT_ALGORITHM,
    MERCHANT_WALLET_ADDRESS,
    create_access_token,
    create_merchant_access_token,
)
from app.api import payments as payments_api


MERCHANT_ENDPOINT = "/api/payments/merchant"


def make_token(secret=JWT_SECRET_KEY, **changes):
    now = datetime.now(timezone.utc)

    payload = {
        "sub": "merchant",
        "role": "merchant",
        "wallet_address": MERCHANT_WALLET_ADDRESS,
        "iat": now,
        "exp": now + timedelta(minutes=15),
    }
    payload.update(changes)

    return jwt.encode(payload, secret, algorithm=JWT_ALGORITHM)


@pytest.fixture
def client(monkeypatch):

    def override_get_db():
        yield object()

    app.dependency_overrides[get_db] = override_get_db

    # The service is replaced so that only authentication is tested.
    monkeypatch.setattr(
        payments_api,
        "get_merchant_payments",
        lambda db, skip, limit, search: {
            "items": [],
            "total": 0,
            "skip": skip,
            "limit": limit,
        },
    )

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


def get_with_token(client, token):
    return client.get(
        MERCHANT_ENDPOINT,
        headers={"Authorization": f"Bearer {token}"},
    )


# Positive control: a valid merchant token is accepted
def test_tc_ma_006_valid_merchant_token_accepted(client):
    token = create_merchant_access_token(MERCHANT_WALLET_ADDRESS)

    response = get_with_token(client, token)

    assert response.status_code == 200


# TC-MA-006: Expired merchant token
def test_tc_ma_006_expired_merchant_token_rejected(client):
    past = datetime.now(timezone.utc) - timedelta(hours=1)

    token = make_token(iat=past, exp=past + timedelta(minutes=15))

    response = get_with_token(client, token)

    assert response.status_code == 401
    assert response.json()["detail"] == (
        "Authentication token has expired"
    )


# TC-MA-006: Token signed with a different secret
def test_tc_ma_006_token_with_wrong_secret_rejected(client):
    token = make_token(secret="attacker-secret-" + "x" * 32)

    response = get_with_token(client, token)

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid merchant token"


# TC-MA-006: Customer token used on a merchant endpoint
def test_tc_ma_006_customer_token_rejected(client):
    token = create_access_token(
        customer_id=1,
        wallet_address="0x" + "1" * 40,
    )

    response = get_with_token(client, token)

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid merchant token"


# TC-MA-006: Merchant role with a different wallet
def test_tc_ma_006_token_for_other_wallet_rejected(client):
    token = make_token(wallet_address="0x" + "9" * 40)

    response = get_with_token(client, token)

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid merchant token"


# TC-MA-006: Malformed token
@pytest.mark.parametrize(
    "token",
    ["not-a-jwt", "a.b.c", ""],
)
def test_tc_ma_006_malformed_token_rejected(client, token):
    response = get_with_token(client, token)

    assert response.status_code in (401, 403)
