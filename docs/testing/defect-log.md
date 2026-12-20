# Defect Log — Crypto Payment System

**Version:** 1.1\
**Date:** December 20, 2026\
**Related documents:** `test-strategy.md`, `test-cases.md`, `test-report.md`

## 1. Purpose

This log records the defects found during testing and code review of the Crypto Payment System, their severity, current status and the test cases that cover them.

## 2. Severity Levels

| Severity | Meaning |
|---|---|
| Critical | Can cause loss of funds or full bypass of a security control. |
| High | Breaks a security rule or data consistency under realistic conditions. |
| Medium | Wrong error handling, availability risk or abuse of resources. |
| Low | Code quality, maintainability or minor validation issue. |

## 3. Summary

| Severity | Total | Fixed | Open |
|---|---:|---:|---:|
| Critical | 2 | 2 | 0 |
| High | 2 | 2 | 0 |
| Medium | 6 | 6 | 0 |
| Low | 4 | 4 | 0 |
| **Total** | **14** | **14** | **0** |

Testing cycle 1 (code review and test design) found DEF-001 … DEF-011. Testing cycle 2 (fixing and retesting) found DEF-012 … DEF-014. Every fixed defect has at least one automated regression test.

## 4. Defects

### DEF-001 — Payment can be confirmed without a blockchain transaction

| Field | Value |
|---|---|
| Severity | Critical |
| Component | `PATCH /api/payments/{payment_id}/status`, `payment_service.update_payment_status` |
| Description | An API client could move a payment from `awaiting_customer_approval` to `pending_confirmation` and then to `confirmed` without any transaction on Sepolia. A refund could then be issued for a payment that was never paid, so the merchant would send real ETH. |
| Steps to reproduce | 1. Create a payment. 2. `PATCH .../status` with `pending_confirmation`. 3. `PATCH .../status` with `confirmed`. 4. Create a refund for the payment. |
| Expected result | A payment becomes `confirmed` only after its transaction is verified on-chain. |
| Actual result (before fix) | Payment became `confirmed`; refund creation was allowed. |
| Fix | Manual status change is limited to cancelling a payment that is awaiting approval (`failed`). `confirmed` is set only by `save_transaction_hash` after blockchain verification. |
| Status | **Fixed** (December 20, 2026) |
| Regression tests | TC-CP-017, TC-CP-018 |

### DEF-002 — Status change of a refunded payment causes HTTP 500

| Field | Value |
|---|---|
| Severity | Medium |
| Component | `payment_service.update_payment_status`, `PaymentStatus` enum |
| Description | The refund flow sets the payment status to `refunded`, but this status was missing from `PaymentStatus` and from the transition table. Changing the status of such a payment raised `KeyError`. |
| Expected result | HTTP 400 "Cannot change status ...". |
| Actual result (before fix) | HTTP 500 "Internal server error". |
| Fix | `refunded` added to `PaymentStatus`; statuses not listed in the transition table cannot be changed. |
| Status | **Fixed** (December 20, 2026) |
| Regression tests | TC-CP-019 |

### DEF-003 — Customer wallet can be linked without a signature

| Field | Value |
|---|---|
| Severity | High |
| Component | `POST /api/customers`, `CustomerCreate` schema |
| Description | Customer creation requires a `wallet_address` and stores it directly. The wallet ownership check (`/api/wallet/challenge` + `/api/wallet/verify`) can therefore be skipped, and a customer can be created with a wallet that belongs to someone else. |
| Expected result | A wallet is linked to a customer only after a valid signature. |
| Actual result | Wallet is linked at customer creation without proof of ownership. |
| Proposed fix (cycle 1) | Remove `wallet_address` from customer creation; link the wallet only in `verify_wallet_signature`. |
| Fix | Added `customers.wallet_verified_at`. The wallet given at customer creation is only declared; it is marked as verified when the customer signs a challenge. Payments are created only for verified wallets. |
| Status | **Fixed** (December 20, 2026) |
| Regression tests | TC-CP-022, TC-CW-011, TC-CW-012 |

### DEF-004 — Concurrent requests can create duplicate refunds

| Field | Value |
|---|---|
| Severity | High |
| Component | `refund_service.create_refund`, `refunds` table, `payment_service.save_transaction_hash` |
| Description | The check "refund already exists" and the insert are not atomic, and `refunds.payment_id` has no unique constraint. Two simultaneous requests can both create a refund for the same payment. Payment rows are not locked during transaction verification either. |
| Expected result | At most one refund per payment; concurrent requests are serialized. |
| Proposed fix (cycle 1) | Unique constraint on `refunds.payment_id`, `SELECT ... FOR UPDATE` on the payment row. |
| Fix | Unique constraint `refunds_payment_id_key` (one refund per payment); `SELECT ... FOR UPDATE` on payment and refund rows in every state change, always in the order payment → refund to avoid deadlocks. |
| Status | **Fixed** (December 20, 2026) |
| Regression tests | TC-MR-020, TC-CP-027 (PostgreSQL concurrency tests) |

### DEF-005 — Reused transaction hash returns HTTP 500

| Field | Value |
|---|---|
| Severity | Medium |
| Component | `save_transaction_hash`, `save_refund_transaction` |
| Description | Submitting a transaction hash that is already stored for another payment fails on the database unique constraint (`IntegrityError`), which is returned as HTTP 500. The duplicate is blocked, but the client gets no clear reason. |
| Expected result | HTTP 400 "Transaction hash has already been used". |
| Fix | Before saving, the hash is checked against all payment and refund transactions (case-insensitive) and rejected with HTTP 400; a database `IntegrityError` is also translated to HTTP 400. |
| Status | **Fixed** (December 20, 2026) |
| Regression tests | TC-CP-028, TC-MR-019 |

### DEF-006 — Transaction verification blocks the request for up to 180 seconds

| Field | Value |
|---|---|
| Severity | Medium |
| Component | `verify_blockchain_transaction`, `verify_refund_transaction` |
| Description | The server waits for the transaction receipt (up to 180 s) inside the HTTP request while holding a database session. Several slow transactions can exhaust the worker threads. |
| Proposed fix (cycle 1) | Return `pending_confirmation` immediately and confirm the transaction in a background check or on a repeated status request. |
| Fix | The hash is saved immediately and the payment or refund becomes `pending_confirmation`. One non-blocking check (`check_transfer`) is run on status requests and by a background task every 20 seconds. |
| Status | **Fixed** (December 20, 2026) |
| Regression tests | TC-CP-023, TC-CP-024, TC-CP-032, TC-BC-013, TC-E2E-009 |

### DEF-007 — Missing rate limits on public endpoints

| Field | Value |
|---|---|
| Severity | Medium |
| Component | `POST /api/merchant/auth/challenge`, `GET /api/blockchain/balance/{wallet_address}` |
| Description | The merchant challenge endpoint writes a database row on every call without a rate limit. The balance endpoint needs no authentication and calls the RPC provider on every request, which can exhaust the provider quota. |
| Fix | Rate limits: merchant challenge and verify 5/minute, wallet balance 30/minute per client IP; the server reads the real client IP behind the hosting proxy. |
| Status | **Fixed** (December 20, 2026) |
| Regression tests | TC-MA-008 |

### DEF-008 — Old transactions are accepted for new payments

| Field | Value |
|---|---|
| Severity | Medium |
| Component | `verify_blockchain_transaction` |
| Description | The verification does not check that the transaction was sent after the payment was created. A previous transfer with the same sender, recipient and amount that was not recorded in the system could be used to confirm a new payment. |
| Fix | `check_transfer` compares the block time with the payment (or refund) creation time and rejects older transactions. |
| Status | **Fixed** (December 20, 2026) |
| Regression tests | TC-BC-015 |

### DEF-009 — Amounts with more than 8 decimal places are silently rounded

| Field | Value |
|---|---|
| Severity | Low |
| Component | `PaymentCreate` schema, `payments.amount` column (`Numeric(18, 8)`) |
| Description | The API accepts any number of decimal places, but the database stores only 8. The stored amount can differ from the requested amount without an error. |
| Fix | Amounts are validated with at most 18 digits and 8 decimal places (HTTP 422 otherwise). |
| Status | **Fixed** (December 20, 2026) |
| Regression tests | TC-CP-034 |

### DEF-010 — All SQL statements are written to the log

| Field | Value |
|---|---|
| Severity | Low |
| Component | `app/db/database.py` (`echo=True`) |
| Description | SQL logging is always enabled, which is unsuitable for production. |
| Fix | SQL logging is off by default and can be enabled with `SQL_ECHO=true`. |
| Status | **Fixed** (December 20, 2026) |
| Regression tests | Configuration review (no automated test: logging setting) |

### DEF-011 — No database migrations

| Field | Value |
|---|---|
| Severity | Low |
| Component | `create_tables.py` |
| Description | Tables are created with `create_all`, which does not change existing tables. Schema changes (for example the unique constraint for DEF-004) will not reach an existing database. |
| Proposed fix (cycle 1) | Introduce Alembic migrations. |
| Fix | Alembic migrations (`migrations/`). `python create_tables.py` creates a new database or upgrades an existing one; a database created by the old script is recognised and upgraded without data loss. |
| Status | **Fixed** (December 20, 2026) |
| Regression tests | TC-DB-001; manual test on a copy of the old schema with data |

### DEF-012 — "Continue Refund" could send a second refund transaction

| Field | Value |
|---|---|
| Severity | Critical |
| Found in | Testing cycle 2 (frontend review against the refund state machine) |
| Component | Merchant dashboard (`refundWithMetaMask`), refund service |
| Description | If the refund transaction was sent but its verification did not finish (timeout, network error, closed page), the refund stayed `pending` without a hash. "Continue Refund" then prepared and sent a new transaction, so the customer could be refunded twice. |
| Expected result | After a refund transaction is sent, only its confirmation can be checked. |
| Fix | The refund hash is saved immediately and the refund becomes `pending_confirmation`. In this status the backend refuses to prepare or accept another transaction, and the dashboard shows **Check Refund Status**, which only polls the status. |
| Status | **Fixed** (December 20, 2026) |
| Regression tests | TC-MR-017, TC-E2E-010 |

### DEF-013 — Long order ID causes HTTP 500

| Field | Value |
|---|---|
| Severity | Low |
| Found in | Testing cycle 2 (boundary value analysis) |
| Component | `PaymentCreate`, `CustomerPaymentCreate`, `payments.order_id` |
| Description | The API accepted order IDs up to 255 characters, but the database column holds 100. An order ID of 101–255 characters caused a database error (HTTP 500). |
| Fix | Order ID is validated with 1–100 characters (HTTP 422 otherwise). |
| Status | **Fixed** (December 20, 2026) |
| Regression tests | TC-CP-034 |

### DEF-014 — Status transition tests passed for the wrong reason (test defect)

| Field | Value |
|---|---|
| Severity | Medium |
| Found in | Testing cycle 2 (review of the test suite) |
| Component | `tests/test_payment_service.py` |
| Description | The tests for forbidden status changes used a mocked database. After the service started locking the row, the mock returned a placeholder object instead of the payment, the service rejected it as an unknown status, and the tests still passed. They no longer tested the real rule. |
| Fix | Status transition tests were moved to a real database (`tests/test_payment_flow.py`, SQLite by default, PostgreSQL with `TEST_DATABASE_URL`). |
| Status | **Fixed** (December 20, 2026) |
| Regression tests | TC-CP-017, TC-CP-018, TC-CP-019, TC-CP-033 |

## 5. Notes

- All defects found in testing cycles 1 and 2 are fixed. The project runs on the Sepolia test network with test ETH, so no real funds were at risk.
- Every fixed defect has a regression test; all of them are automated except DEF-010 (a logging setting).
- DEF-011 (migrations) is tested automatically on PostgreSQL (TC-DB-001) and was also tested manually on a copy of the old schema with data.
