from datetime import datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import MagicMock

import pytest
from web3 import Web3
from web3.exceptions import TransactionNotFound

from app.blockchain import blockchain_service


# Test addresses
CUSTOMER_WALLET = "0x" + "1" * 40
MERCHANT_WALLET = "0x" + "2" * 40
OTHER_WALLET = "0x" + "3" * 40

TRANSACTION_HASH = "0x" + "a" * 64

AMOUNT = Decimal("0.001")
VALUE_WEI = Web3.to_wei(AMOUNT, "ether")

# Block time of the mocked transaction: 2026-12-20 12:00 UTC
BLOCK_TIME = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
BLOCK_TIMESTAMP = int(BLOCK_TIME.timestamp())


@pytest.fixture
def mock_web3(monkeypatch):
    """
    Replace the real Web3 connection with a mock.
    No real blockchain requests will be made.
    """

    fake_web3 = MagicMock()

    fake_web3.eth.chain_id = 11155111
    fake_web3.eth.gas_price = 1_000_000_000
    fake_web3.eth.get_balance.return_value = 10**18
    fake_web3.eth.estimate_gas.return_value = 21000

    # Latest block and block time for transaction checks
    fake_web3.eth.block_number = 12345
    fake_web3.eth.get_block.return_value = {"timestamp": BLOCK_TIMESTAMP}

    monkeypatch.setattr(
        blockchain_service,
        "web3",
        fake_web3
    )

    monkeypatch.setattr(
        blockchain_service,
        "MERCHANT_WALLET_ADDRESS",
        MERCHANT_WALLET
    )

    return fake_web3


# 1. Wallet balance

def test_get_wallet_balance_success(mock_web3):
    mock_web3.eth.get_balance.return_value = 10**18

    result = blockchain_service.get_wallet_balance(
        CUSTOMER_WALLET
    )

    assert result["balance_wei"] == 10**18
    assert result["balance_eth"] == Decimal("1")
    assert result["network"] == "Sepolia"

    mock_web3.eth.get_balance.assert_called_once()


# 2. Invalid wallet address

def test_get_wallet_balance_invalid_address(mock_web3):
    with pytest.raises(
        ValueError,
        match="Invalid Ethereum wallet address"
    ):
        blockchain_service.get_wallet_balance("invalid")


# 3. Prepare payment transaction

def test_prepare_payment_transaction_success(mock_web3):
    result = blockchain_service.prepare_payment_transaction(
        sender_address=CUSTOMER_WALLET,
        amount_eth=AMOUNT
    )

    assert result["from"] == Web3.to_checksum_address(
        CUSTOMER_WALLET
    )

    assert result["to"] == Web3.to_checksum_address(
        MERCHANT_WALLET
    )

    assert result["value_wei"] == VALUE_WEI
    assert result["chain_id"] == 11155111
    assert result["estimated_gas"] == 21000


# 4. Insufficient customer balance

def test_prepare_payment_insufficient_balance(mock_web3):
    mock_web3.eth.get_balance.return_value = 1

    with pytest.raises(
        ValueError,
        match="Insufficient ETH balance"
    ):
        blockchain_service.prepare_payment_transaction(
            sender_address=CUSTOMER_WALLET,
            amount_eth=AMOUNT
        )


# 5. Prepare refund transaction

def test_prepare_refund_transaction_success(mock_web3):
    result = blockchain_service.prepare_refund_transaction(
        recipient_address=CUSTOMER_WALLET,
        amount_eth=AMOUNT
    )

    assert result["from"] == Web3.to_checksum_address(
        MERCHANT_WALLET
    )

    assert result["to"] == Web3.to_checksum_address(
        CUSTOMER_WALLET
    )

    assert result["value_wei"] == VALUE_WEI
    assert result["chain_id"] == 11155111


# --------------------------------------------------
# check_transfer: one non-blocking check used for payments and refunds
# --------------------------------------------------

def mock_transaction(
    mock_web3,
    sender=CUSTOMER_WALLET,
    recipient=MERCHANT_WALLET,
    value=VALUE_WEI,
    receipt_status=1,
    mined=True
):
    mock_web3.eth.get_transaction.return_value = {
        "from": Web3.to_checksum_address(sender),
        "to": Web3.to_checksum_address(recipient) if recipient else None,
        "value": value
    }

    if mined:
        mock_web3.eth.get_transaction_receipt.return_value = {
            "status": receipt_status,
            "blockNumber": 12345
        }
    else:
        mock_web3.eth.get_transaction_receipt.side_effect = (
            TransactionNotFound("not mined")
        )


def check(
    sender=CUSTOMER_WALLET,
    recipient=MERCHANT_WALLET,
    amount=AMOUNT,
    not_before=None
):
    return blockchain_service.check_transfer(
        transaction_hash=TRANSACTION_HASH,
        expected_sender=sender,
        expected_recipient=recipient,
        expected_amount=amount,
        not_before=not_before
    )


# TC-BC-006: Successful, mined transaction
def test_tc_bc_006_check_transfer_confirmed(mock_web3):
    mock_transaction(mock_web3)

    result = check(not_before=BLOCK_TIME - timedelta(minutes=5))

    assert result["state"] == "confirmed"
    assert result["transaction_hash"] == TRANSACTION_HASH
    assert result["block_number"] == 12345
    assert result["network"] == "sepolia"


# TC-BC-007: Transaction from another wallet
def test_tc_bc_007_check_transfer_wrong_sender(mock_web3):
    mock_transaction(mock_web3, sender=OTHER_WALLET)

    result = check()

    assert result["state"] == "rejected"
    assert result["reason"] == (
        "Transaction sender does not match the expected wallet"
    )


# TC-BC-010: Transaction to another wallet
def test_tc_bc_010_check_transfer_wrong_recipient(mock_web3):
    mock_transaction(mock_web3, recipient=OTHER_WALLET)

    result = check()

    assert result["state"] == "rejected"
    assert result["reason"] == (
        "Transaction recipient does not match the expected wallet"
    )


# TC-BC-010: Wrong amount (one wei less, one wei more, zero)
@pytest.mark.parametrize(
    "sent_value",
    [VALUE_WEI - 1, VALUE_WEI + 1, 0]
)
def test_tc_bc_010_check_transfer_wrong_amount(mock_web3, sent_value):
    mock_transaction(mock_web3, value=sent_value)

    result = check()

    assert result["state"] == "rejected"
    assert result["reason"] == (
        "Transaction amount does not match the expected amount"
    )


# TC-BC-009: Transaction failed (reverted) on the blockchain
def test_tc_bc_009_check_transfer_failed_receipt(mock_web3):
    mock_transaction(mock_web3, receipt_status=0)

    result = check()

    assert result["state"] == "rejected"
    assert result["reason"] == "Transaction failed on the blockchain"


# TC-BC-012: Transaction not visible on the node yet
def test_tc_bc_012_check_transfer_not_visible_is_pending(mock_web3):
    mock_web3.eth.get_transaction.side_effect = TransactionNotFound("unknown")

    result = check()

    assert result["state"] == "pending"
    assert result["reason"] == "Transaction is not visible on Sepolia yet"


# TC-BC-013: Transaction visible but not mined: no waiting
def test_tc_bc_013_check_transfer_not_mined_is_pending(mock_web3):
    mock_transaction(mock_web3, mined=False)

    result = check()

    assert result["state"] == "pending"
    assert result["reason"] == "Transaction is waiting to be mined"

    # The check must not block until the transaction is mined.
    mock_web3.eth.wait_for_transaction_receipt.assert_not_called()


# TC-BC-014: Not enough block confirmations yet
def test_tc_bc_014_check_transfer_waits_for_confirmations(
    mock_web3,
    monkeypatch
):
    monkeypatch.setattr(blockchain_service, "MIN_CONFIRMATIONS", 3)
    mock_transaction(mock_web3)
    mock_web3.eth.block_number = 12346  # 2 confirmations

    result = check()
    assert result["state"] == "pending"
    assert result["reason"] == "Waiting for block confirmations"

    mock_web3.eth.block_number = 12347  # 3 confirmations
    assert check()["state"] == "confirmed"


# TC-BC-015: Transaction sent before the payment was created
def test_tc_bc_015_check_transfer_older_than_payment(mock_web3):
    mock_transaction(mock_web3)

    result = check(not_before=BLOCK_TIME + timedelta(hours=1))

    assert result["state"] == "rejected"
    assert result["reason"] == (
        "Transaction was sent before the payment was created"
    )


# TC-BC-011: RPC provider unavailable
def test_tc_bc_011_check_transfer_provider_unavailable(mock_web3):
    mock_web3.eth.get_transaction.side_effect = ConnectionError("down")

    with pytest.raises(blockchain_service.BlockchainUnavailableError):
        check()


# TC-BC-008 / TC-MR-010 … TC-MR-013: the same check is used for refunds
# (merchant -> customer)
def test_tc_bc_008_check_refund_confirmed(mock_web3):
    mock_transaction(
        mock_web3,
        sender=MERCHANT_WALLET,
        recipient=CUSTOMER_WALLET
    )

    result = check(sender=MERCHANT_WALLET, recipient=CUSTOMER_WALLET)

    assert result["state"] == "confirmed"


# TC-MR-010: Refund from an incorrect sender
def test_tc_mr_010_refund_wrong_sender(mock_web3):
    mock_transaction(
        mock_web3,
        sender=OTHER_WALLET,
        recipient=CUSTOMER_WALLET
    )

    result = check(sender=MERCHANT_WALLET, recipient=CUSTOMER_WALLET)

    assert result["state"] == "rejected"
    assert "sender does not match" in result["reason"]


# TC-MR-011: Refund to an incorrect recipient
def test_tc_mr_011_refund_wrong_recipient(mock_web3):
    mock_transaction(
        mock_web3,
        sender=MERCHANT_WALLET,
        recipient=OTHER_WALLET
    )

    result = check(sender=MERCHANT_WALLET, recipient=CUSTOMER_WALLET)

    assert result["state"] == "rejected"
    assert "recipient does not match" in result["reason"]


# TC-MR-012: Refund with an incorrect amount
@pytest.mark.parametrize(
    "sent_value",
    [VALUE_WEI - 1, VALUE_WEI * 2]
)
def test_tc_mr_012_refund_wrong_amount(mock_web3, sent_value):
    mock_transaction(
        mock_web3,
        sender=MERCHANT_WALLET,
        recipient=CUSTOMER_WALLET,
        value=sent_value
    )

    result = check(sender=MERCHANT_WALLET, recipient=CUSTOMER_WALLET)

    assert result["state"] == "rejected"
    assert "amount does not match" in result["reason"]


# Input validation
@pytest.mark.parametrize(
    "transaction_hash",
    ["0x123", "a" * 66, "0x" + "z" * 64]
)
def test_check_transfer_invalid_hash(mock_web3, transaction_hash):
    with pytest.raises(ValueError, match="Invalid transaction hash"):
        blockchain_service.check_transfer(
            transaction_hash=transaction_hash,
            expected_sender=CUSTOMER_WALLET,
            expected_recipient=MERCHANT_WALLET,
            expected_amount=AMOUNT
        )
