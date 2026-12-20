"""
Rate limits on public endpoints (DEF-007).

Covers test case TC-MA-008.
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.db.database import get_db
from app.api import merchant_auth as merchant_auth_api
from app.security.rate_limiter import limiter


@pytest.fixture
def client(monkeypatch):

    def override_get_db():
        yield object()

    app.dependency_overrides[get_db] = override_get_db

    monkeypatch.setattr(
        merchant_auth_api,
        "create_merchant_challenge",
        lambda db, wallet_address: {
            "nonce": "nonce",
            "message": "message",
            "expires_at": "2026-12-20T12:00:00+00:00"
        }
    )

    limiter.reset()

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        limiter.reset()
        app.dependency_overrides.clear()


# TC-MA-008: The 6th merchant challenge within a minute is rejected
def test_tc_ma_008_merchant_challenge_rate_limit(client):
    codes = [
        client.post(
            "/api/merchant/auth/challenge",
            json={"wallet_address": "0x" + "1" * 40}
        ).status_code
        for _ in range(6)
    ]

    assert codes == [200, 200, 200, 200, 200, 429]
