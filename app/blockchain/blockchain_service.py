
import os
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from web3 import Web3
from web3.exceptions import TransactionNotFound

from app.config import MERCHANT_WALLET_ADDRESS
from app.blockchain.web3_client import web3


SEPOLIA_CHAIN_ID = 11155111

# Number of blocks that must include the transaction (1 = mined).
MIN_CONFIRMATIONS = max(1, int(os.getenv("MIN_CONFIRMATIONS", "1")))

# Allowed clock difference between the server and the blockchain
# when checking that a transaction is not older than its payment.
CLOCK_SKEW = timedelta(minutes=2)


class BlockchainUnavailableError(RuntimeError):
    """The RPC provider could not be reached or returned an error."""


# Transfer check results
PENDING = "pending"
CONFIRMED = "confirmed"
REJECTED = "rejected"


def ensure_sepolia():
    if web3.eth.chain_id != SEPOLIA_CHAIN_ID:
        raise RuntimeError("Wrong blockchain network")


def is_valid_transaction_hash(transaction_hash) -> bool:
    return (
        isinstance(transaction_hash, str)
        and transaction_hash.startswith("0x")
        and len(transaction_hash) == 66
        and all(
            c in "0123456789abcdefABCDEF"
            for c in transaction_hash[2:]
        )
    )


def get_wallet_balance(wallet_address: str):

    # 1. Validate Ethereum wallet address
    if not Web3.is_address(wallet_address):
        raise ValueError("Invalid Ethereum wallet address")

    # 2. Convert address to checksum format
    checksum_address = Web3.to_checksum_address(wallet_address)

    # 3. Get balance in Wei
    balance_wei = web3.eth.get_balance(checksum_address)

    # 4. Convert Wei to ETH
    balance_eth = Web3.from_wei(balance_wei, "ether")

    return {
        "wallet_address": checksum_address,
        "balance_wei": balance_wei,
        "balance_eth": Decimal(str(balance_eth)),
        "network": "Sepolia"
    }


def _prepare_transfer(
    sender_address: str,
    recipient_address: str,
    amount_eth: Decimal,
    insufficient_balance_message: str
):
    """Build an unsigned ETH transfer and check the sender's balance."""

    amount_eth = Decimal(str(amount_eth))

    if amount_eth <= 0:
        raise ValueError("Amount must be positive")

    sender = Web3.to_checksum_address(sender_address)
    recipient = Web3.to_checksum_address(recipient_address)

    ensure_sepolia()

    value_wei = Web3.to_wei(amount_eth, "ether")

    sender_balance = web3.eth.get_balance(sender)

    transaction = {
        "from": sender,
        "to": recipient,
        "value": value_wei
    }

    estimated_gas = web3.eth.estimate_gas(transaction)
    gas_price = web3.eth.gas_price
    estimated_gas_fee = estimated_gas * gas_price

    if sender_balance < value_wei + estimated_gas_fee:
        raise ValueError(insufficient_balance_message)

    return {
        "from": sender,
        "to": recipient,
        "value_wei": value_wei,
        "chain_id": SEPOLIA_CHAIN_ID,
        "estimated_gas": estimated_gas,
        "estimated_gas_fee_wei": estimated_gas_fee
    }


def prepare_payment_transaction(
    sender_address: str,
    amount_eth: Decimal
):
    """Unsigned customer -> merchant transfer."""

    if not Web3.is_address(sender_address):
        raise ValueError("Invalid sender wallet address")

    if Decimal(str(amount_eth)) <= 0:
        raise ValueError("Payment amount must be positive")

    return _prepare_transfer(
        sender_address=sender_address,
        recipient_address=MERCHANT_WALLET_ADDRESS,
        amount_eth=amount_eth,
        insufficient_balance_message=(
            "Insufficient ETH balance including estimated gas fee"
        )
    )


def prepare_refund_transaction(
    recipient_address: str,
    amount_eth: Decimal
):
    """Unsigned merchant -> customer transfer."""

    if not Web3.is_address(recipient_address):
        raise ValueError("Invalid recipient wallet address")

    if Decimal(str(amount_eth)) <= 0:
        raise ValueError("Refund amount must be positive")

    return _prepare_transfer(
        sender_address=MERCHANT_WALLET_ADDRESS,
        recipient_address=recipient_address,
        amount_eth=amount_eth,
        insufficient_balance_message=(
            "Merchant wallet has insufficient ETH "
            "including estimated gas fee"
        )
    )


def _result(state, transaction_hash, reason=None, **extra):
    return {
        "state": state,
        "transaction_hash": transaction_hash,
        "reason": reason,
        "network": "sepolia",
        **extra
    }


def check_transfer(
    transaction_hash: str,
    expected_sender: str,
    expected_recipient: str,
    expected_amount: Decimal,
    not_before: datetime | None = None
):
    """
    Check an ETH transfer on Sepolia without waiting.

    Returns a dict whose "state" is:
    - "pending":   the transaction is not mined yet (or not visible yet)
    - "confirmed": the transaction is mined, successful and matches
                   the expected sender, recipient and amount
    - "rejected":  the transaction can never be valid for this payment;
                   "reason" explains why

    Raises ValueError for invalid input and BlockchainUnavailableError
    when the RPC provider cannot be reached.
    """

    # 1. Validate input
    if not is_valid_transaction_hash(transaction_hash):
        raise ValueError("Invalid transaction hash")

    if not Web3.is_address(expected_sender):
        raise ValueError("Invalid expected sender address")

    if not Web3.is_address(expected_recipient):
        raise ValueError("Invalid expected recipient address")

    expected_sender = Web3.to_checksum_address(expected_sender)
    expected_recipient = Web3.to_checksum_address(expected_recipient)
    expected_value = Web3.to_wei(Decimal(str(expected_amount)), "ether")

    try:
        # 2. Check Sepolia network
        ensure_sepolia()

        # 3. Get the transaction
        try:
            transaction = web3.eth.get_transaction(transaction_hash)
        except TransactionNotFound:
            return _result(
                PENDING,
                transaction_hash,
                "Transaction is not visible on Sepolia yet"
            )

        # 4. Compare sender, recipient and amount.
        #    These checks work before the transaction is mined.
        actual_sender = Web3.to_checksum_address(transaction["from"])

        if transaction["to"] is None:
            return _result(
                REJECTED,
                transaction_hash,
                "Transaction has no recipient"
            )

        actual_recipient = Web3.to_checksum_address(transaction["to"])

        if actual_sender != expected_sender:
            return _result(
                REJECTED,
                transaction_hash,
                "Transaction sender does not match the expected wallet"
            )

        if actual_recipient != expected_recipient:
            return _result(
                REJECTED,
                transaction_hash,
                "Transaction recipient does not match the expected wallet"
            )

        if transaction["value"] != expected_value:
            return _result(
                REJECTED,
                transaction_hash,
                "Transaction amount does not match the expected amount"
            )

        details = {
            "from_address": actual_sender,
            "to_address": actual_recipient,
            "amount_wei": transaction["value"]
        }

        # 5. Get the receipt (exists only after the transaction is mined)
        try:
            receipt = web3.eth.get_transaction_receipt(transaction_hash)
        except TransactionNotFound:
            receipt = None

        if receipt is None:
            return _result(
                PENDING,
                transaction_hash,
                "Transaction is waiting to be mined",
                **details
            )

        # 6. The transaction must be successful
        if receipt["status"] != 1:
            return _result(
                REJECTED,
                transaction_hash,
                "Transaction failed on the blockchain",
                **details
            )

        block_number = receipt["blockNumber"]

        # 7. Wait for the required number of confirmations
        confirmations = web3.eth.block_number - block_number + 1

        if confirmations < MIN_CONFIRMATIONS:
            return _result(
                PENDING,
                transaction_hash,
                "Waiting for block confirmations",
                block_number=block_number,
                **details
            )

        # 8. An older transfer cannot pay for a newer payment
        if not_before is not None:
            if not_before.tzinfo is None:
                not_before = not_before.replace(tzinfo=timezone.utc)

            block = web3.eth.get_block(block_number)
            block_time = datetime.fromtimestamp(
                block["timestamp"],
                tz=timezone.utc
            )

            if block_time < not_before - CLOCK_SKEW:
                return _result(
                    REJECTED,
                    transaction_hash,
                    "Transaction was sent before the payment was created",
                    block_number=block_number,
                    **details
                )

        return _result(
            CONFIRMED,
            transaction_hash,
            block_number=block_number,
            **details
        )

    except (ValueError, RuntimeError):
        raise

    except Exception as error:
        raise BlockchainUnavailableError(
            "Could not reach the Sepolia RPC provider"
        ) from error
