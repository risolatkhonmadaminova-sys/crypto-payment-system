# Defect Log — Crypto Payment System

**Version:** 1.0  
**Date:** December 20, 2026  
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
| Critical | 1 | 1 | 0 |
| High | 2 | 0 | 2 |
| Medium | 5 | 1 | 4 |
| Low | 3 | 0 | 3 |
| **Total** | **11** | **2** | **9** |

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
| Proposed fix | Remove `wallet_address` from customer creation; link the wallet only in `verify_wallet_signature`. |
| Status | Open |

### DEF-004 — Concurrent requests can create duplicate refunds

| Field | Value |
|---|---|
| Severity | High |
| Component | `refund_service.create_refund`, `refunds` table, `payment_service.save_transaction_hash` |
| Description | The check "refund already exists" and the insert are not atomic, and `refunds.payment_id` has no unique constraint. Two simultaneous requests can both create a refund for the same payment. Payment rows are not locked during transaction verification either. |
| Expected result | At most one refund per payment; concurrent requests are serialized. |
| Proposed fix | Unique constraint on `refunds.payment_id`, `SELECT ... FOR UPDATE` on the payment row. |
| Status | Open |

### DEF-005 — Reused transaction hash returns HTTP 500

| Field | Value |
|---|---|
| Severity | Medium |
| Component | `save_transaction_hash`, `save_refund_transaction` |
| Description | Submitting a transaction hash that is already stored for another payment fails on the database unique constraint (`IntegrityError`), which is returned as HTTP 500. The duplicate is blocked, but the client gets no clear reason. |
| Expected result | HTTP 400 "Transaction hash has already been used". |
| Status | Open |

### DEF-006 — Transaction verification blocks the request for up to 180 seconds

| Field | Value |
|---|---|
| Severity | Medium |
| Component | `verify_blockchain_transaction`, `verify_refund_transaction` |
| Description | The server waits for the transaction receipt (up to 180 s) inside the HTTP request while holding a database session. Several slow transactions can exhaust the worker threads. |
| Proposed fix | Return `pending_confirmation` immediately and confirm the transaction in a background check or on a repeated status request. |
| Status | Open |

### DEF-007 — Missing rate limits on public endpoints

| Field | Value |
|---|---|
| Severity | Medium |
| Component | `POST /api/merchant/auth/challenge`, `GET /api/blockchain/balance/{wallet_address}` |
| Description | The merchant challenge endpoint writes a database row on every call without a rate limit. The balance endpoint needs no authentication and calls the RPC provider on every request, which can exhaust the provider quota. |
| Status | Open |

### DEF-008 — Old transactions are accepted for new payments

| Field | Value |
|---|---|
| Severity | Medium |
| Component | `verify_blockchain_transaction` |
| Description | The verification does not check that the transaction was sent after the payment was created. A previous transfer with the same sender, recipient and amount that was not recorded in the system could be used to confirm a new payment. |
| Status | Open |

### DEF-009 — Amounts with more than 8 decimal places are silently rounded

| Field | Value |
|---|---|
| Severity | Low |
| Component | `PaymentCreate` schema, `payments.amount` column (`Numeric(18, 8)`) |
| Description | The API accepts any number of decimal places, but the database stores only 8. The stored amount can differ from the requested amount without an error. |
| Status | Open |

### DEF-010 — All SQL statements are written to the log

| Field | Value |
|---|---|
| Severity | Low |
| Component | `app/db/database.py` (`echo=True`) |
| Description | SQL logging is always enabled, which is unsuitable for production. |
| Status | Open |

### DEF-011 — No database migrations

| Field | Value |
|---|---|
| Severity | Low |
| Component | `create_tables.py` |
| Description | Tables are created with `create_all`, which does not change existing tables. Schema changes (for example the unique constraint for DEF-004) will not reach an existing database. |
| Proposed fix | Introduce Alembic migrations. |
| Status | Open |

## 5. Notes

- Open defects are planned for fixing before the deployment stage. The project currently runs only on the Sepolia test network with test ETH, so no real funds are at risk.
- Every fixed defect has an automated regression test.
