"""
Shared test fixtures.

Database tests run on an in-memory SQLite database by default, so they
work without any setup. Set TEST_DATABASE_URL to run them on PostgreSQL
(required for the concurrency tests), for example:

    TEST_DATABASE_URL=postgresql+psycopg://crypto_user:crypto_password@localhost:5434/crypto_test
"""

import os

# Automated tests must not start the background blockchain check.
os.environ.setdefault("RECONCILER_INTERVAL_SECONDS", "0")

import warnings  # noqa: E402
from datetime import datetime, timedelta, timezone  # noqa: E402
from decimal import Decimal  # noqa: E402
from uuid import uuid4  # noqa: E402

import pytest  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.db.database import Base, normalize_database_url  # noqa: E402
from app.db.models import (  # noqa: E402
    Customer,
    Payment,
    Refund,
    BlockchainTransaction
)
from app.blockchain import blockchain_service  # noqa: E402
from app.config import MERCHANT_WALLET_ADDRESS  # noqa: E402


TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")

CUSTOMER_WALLET = "0x2222222222222222222222222222222222222222"
OTHER_WALLET = "0x3333333333333333333333333333333333333333"


def make_test_engine():
    if TEST_DATABASE_URL:
        return create_engine(normalize_database_url(TEST_DATABASE_URL))

    # SQLite stores Decimal values as floats and warns about it.
    warnings.filterwarnings(
        "ignore",
        message=".*Dialect sqlite\\+pysqlite does \\*not\\* support Decimal.*"
    )

    return create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )


@pytest.fixture
def db_engine():
    engine = make_test_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)

    yield engine

    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def session_factory(db_engine):
    return sessionmaker(
        bind=db_engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False
    )


@pytest.fixture
def db_session(session_factory):
    session = session_factory()

    yield session

    session.close()


# --------------------------------------------------
# Test data factories
# --------------------------------------------------

@pytest.fixture
def make_customer(db_session):

    def factory(
        wallet_address=CUSTOMER_WALLET,
        verified=True,
        email=None
    ):
        customer = Customer(
            full_name="Test Customer",
            email=email or f"{uuid4().hex[:8]}@example.com",
            wallet_address=wallet_address,
            wallet_verified_at=(
                datetime.now(timezone.utc) if verified else None
            )
        )
        db_session.add(customer)
        db_session.commit()
        return customer

    return factory


@pytest.fixture
def make_payment(db_session, make_customer):
    default_customer = {}

    def factory(
        status="awaiting_customer_approval",
        amount=Decimal("0.01"),
        customer=None
    ):
        if customer is None:
            if "customer" not in default_customer:
                default_customer["customer"] = make_customer()
            customer = default_customer["customer"]

        payment = Payment(
            payment_id=str(uuid4()),
            idempotency_key=str(uuid4()),
            customer_id=customer.id,
            order_id="ORDER-" + uuid4().hex[:8],
            amount=amount,
            currency="ETH",
            wallet_address=customer.wallet_address,
            status=status,
            created_at=datetime.now(timezone.utc) - timedelta(minutes=1)
        )
        db_session.add(payment)
        db_session.commit()
        return payment

    return factory


@pytest.fixture
def make_refund(db_session):

    def factory(payment, status="pending", transaction_hash=None):
        refund = Refund(
            payment_id=payment.payment_id,
            amount=payment.amount,
            from_address=MERCHANT_WALLET_ADDRESS,
            to_address=payment.wallet_address,
            status=status,
            transaction_hash=transaction_hash,
            transaction_submitted_at=(
                datetime.now(timezone.utc) if transaction_hash else None
            ),
            created_at=datetime.now(timezone.utc) - timedelta(minutes=1)
        )
        db_session.add(refund)
        db_session.commit()
        return refund

    return factory


def tx_hash(character="a"):
    return "0x" + character * 64


# --------------------------------------------------
# Fake blockchain
# --------------------------------------------------

class FakeChain:
    """
    Replaces blockchain_service.check_transfer.

    By default every transaction is "pending". Use set() to give a
    transaction hash a result, or fail() to simulate an RPC outage.
    """

    def __init__(self):
        self.results = {}
        self.calls = []
        self.unavailable = False

    def set(self, transaction_hash, state, reason=None):
        self.results[transaction_hash.lower()] = (state, reason)

    def fail(self):
        self.unavailable = True

    def check_transfer(
        self,
        transaction_hash,
        expected_sender,
        expected_recipient,
        expected_amount,
        not_before=None
    ):
        self.calls.append(transaction_hash)

        if self.unavailable:
            raise blockchain_service.BlockchainUnavailableError(
                "RPC provider is not reachable"
            )

        state, reason = self.results.get(
            transaction_hash.lower(),
            (blockchain_service.PENDING, "Transaction is waiting to be mined")
        )

        return {
            "state": state,
            "transaction_hash": transaction_hash,
            "reason": reason,
            "network": "sepolia",
            "from_address": expected_sender,
            "to_address": expected_recipient,
            "amount_wei": 0
        }


@pytest.fixture
def fake_chain(monkeypatch):
    chain = FakeChain()

    monkeypatch.setattr(
        blockchain_service,
        "check_transfer",
        chain.check_transfer
    )

    return chain


__all__ = [
    "BlockchainTransaction",
    "CUSTOMER_WALLET",
    "OTHER_WALLET",
    "tx_hash",
]
