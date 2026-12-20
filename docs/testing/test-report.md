# Test Report — Crypto Payment System

**Version:** 2.0\
**Date:** December 20, 2026\
**Related documents:** `test-strategy.md`, `test-cases.md`, `defect-log.md`

## 1. Summary

Testing covered the two workflows from the sequence diagrams, **Customer Payment** and **Merchant Refund**, on five levels: unit, API, database (including concurrency and migrations), blockchain integration (mocked Web3) and end-to-end UI (Selenium).

| Metric | Result |
|---|---:|
| Test cases | 109 |
| Test cases covered by automated tests | 109 (100%) |
| Automated tests | 179 |
| Backend tests (Pytest) | 164 |
| UI / E2E tests (Selenium) | 15 |
| Defects found | 14 (2 critical, 2 high, 6 medium, 4 low) |
| Defects fixed | 14 |
| Defects open | 0 |

## 2. Test Execution Results

### 2.1 Final regression runs

| Run | Environment | Database for DB tests | Result |
|---|---|---|---|
| 1 | macOS, Python 3.11, Google Chrome (headless) | SQLite in memory | **176 passed**, 0 failed, 3 skipped (PostgreSQL-only tests), 1 warning (library deprecation notice), 20.56 s |
| 2 | Linux, Python 3.13 | PostgreSQL 16 | 164 backend tests passed, 0 failed, 0 skipped |

Run 1 is the full suite including Selenium. Three backend tests need PostgreSQL (two concurrency tests and the migration test) and are skipped on SQLite; they pass in run 2.

Command: `python -m pytest tests/ -v` (run 2: with `TEST_DATABASE_URL` set).

### 2.2 Results per test suite

| Test suite | Level | Tests | Main test cases |
|---|---|---:|---|
| `tests/test_wallet_api.py` | API | 13 | TC-CW-001 … TC-CW-010 |
| `tests/test_wallet_flow.py` | Database, real signatures | 2 | TC-CW-004, TC-CW-011, TC-CW-012 |
| `tests/test_payment_api.py` | API | 24 | TC-CP-001 … 005, 010, 011, 017, 018, 020, 021, 034; TC-MA-005; TC-MD-001, 003, 004, 007 |
| `tests/test_payment_service.py` | Unit | 10 | TC-CP-001, 006 … 009; TC-MD-002, 005, 006 |
| `tests/test_payment_flow.py` | Database | 23 | TC-CP-017 … 019, 022 … 030, 032, 033 |
| `tests/test_blockchain_api.py` | API | 16 | TC-CP-012 … 016, 026, 031; TC-BC-011 |
| `tests/test_blockchain_service.py` | Unit, blockchain (mocked) | 25 | TC-BC-001 … TC-BC-016; TC-MR-010 … 012 |
| `tests/test_merchant_auth_service.py` | Unit, security | 11 | TC-MA-001 … 004, 007 |
| `tests/test_merchant_token.py` | Security | 8 | TC-MA-006 |
| `tests/test_rate_limits.py` | Security | 1 | TC-MA-008 |
| `tests/test_refund_api.py` | API | 10 | TC-MR-001, 002, 005 … 009, 016, 021 |
| `tests/test_refund_service.py` | Unit | 7 | TC-MR-001 … 006, 014 |
| `tests/test_refund_flow.py` | Database, concurrency | 13 | TC-MR-001, 003, 004, 013 … 015, 017 … 020; TC-CP-027 |
| `tests/test_migrations.py` | Database | 1 | TC-DB-001 |
| `tests/ui/test_frontend.py` | UI (Selenium) | 5 | TC-E2E-001, 002, 008 |
| `tests/ui/test_customer_payment_e2e.py` | E2E (Selenium) | 1 | TC-E2E-002, 003 |
| `tests/ui/test_merchant_dashboard.py` | E2E (Selenium) | 4 | TC-E2E-004, 005; TC-MD-001, 003 … 006 |
| `tests/ui/test_merchant_refund_e2e.py` | E2E (Selenium) | 1 | TC-E2E-006, 007 |
| `tests/ui/test_merchant_access_denied.py` | E2E (Selenium) | 2 | TC-E2E-008 |
| `tests/ui/test_confirmation_e2e.py` | E2E (Selenium) | 2 | TC-E2E-009, 010 |
| **Total** | | **179** | |

The full mapping of every test case to its automated tests is in `test-cases.md`, section 13. The mapping of every sequence diagram step to its test cases is in section 14.

### 2.3 Additional checks

| Check | Result |
|---|---|
| Migrations on an empty database, on a copy of the old schema with data (data preserved), downgrade and upgrade | Pass |
| Server started like in production (`create_tables.py` + `uvicorn --proxy-headers`), live HTTP scenario with a real wallet signature: customer creation, unverified payment rejected (409), wallet verification, payment, hash submission while the RPC is down, status check, reused hash (400), manual confirmation (422), cancel after submission (400), rate limit (429) | Pass |
| Concurrency tests fail when the row lock is removed (5 of 5 parallel submissions accepted), and pass with it (1 of 5) | Pass: the tests detect the race condition |
| Frontend scenarios in a simulated browser (jsdom) with mocked MetaMask and API: confirmation polling, rejected transaction, timeout, retry without a second transaction, "Check Refund Status" | 25 of 25 checks passed |

### 2.4 Manual testing on Sepolia

Automated tests mock MetaMask and the blockchain, so they are repeatable and send no real ETH. The real workflows were checked manually on the Sepolia test network:

| Workflow | Result |
|---|---|
| Customer payment with MetaMask (connect, verify, pay, blockchain verification) | Pass |
| Merchant refund with MetaMask (login, refund, blockchain verification) | Pass |

### 2.5 Deployed test environment (Render)

The application was deployed on Render (web service from the `Dockerfile` + PostgreSQL, `render.yaml`) on December 20, 2026, and checked manually with MetaMask on Sepolia:

| Check | Result |
|---|---|
| `GET /health` | Pass: `{"status": "healthy", "database": "ok"}` |
| Web app opens at the Render address | Pass |
| Customer payment: connect, verify wallet, pay, blockchain confirmation | Pass |
| Merchant refund: login, refund, blockchain confirmation | Pass |
| MetaMask security alert | MetaMask marks the Render address as "Malicious" on every connection, signature and transaction request |

The MetaMask alert is a false positive of MetaMask's automatic domain reputation check, not a defect of the application: new sites on the shared `onrender.com` domain that ask for a wallet connection match the pattern of phishing sites. The same code on `localhost` shows no alert. Only test wallets with Sepolia test ETH were used, and every request was checked before confirming (network, amount, recipient). A custom domain, or a false-positive report to MetaMask (`github.com/metamask/eth-phishing-detect`), removes the alert.

## 3. Test Cycles

| Cycle | Date | Focus | Tests | Defects found |
|---|---|---|---:|---:|
| 0 | December 1, 2026 | First automated suite | 89 | — |
| 1 | December 20, 2026 | Test design from sequence diagrams, code review, missing test cases | 130 | 11 (DEF-001 … DEF-011) |
| 2 | December 20, 2026 | Fixes, retesting, concurrency and database tests | 179 | 3 (DEF-012 … DEF-014) |

Main changes in cycle 2:

1. **Asynchronous confirmation.** The hash submission answers immediately; the transaction is confirmed by status polling and a background check (TC-CP-023 … TC-CP-032, TC-E2E-009).
2. **One state machine** for payments and refunds (`app/core/statuses.py`); every status change goes through it.
3. **Concurrency tests on PostgreSQL** with parallel threads (TC-MR-020, TC-CP-027).
4. **Database tests** on a real database instead of mocks, after a test defect was found (DEF-014).
5. **28 new test cases**: TC-CW-011, 012; TC-CP-022 … 034; TC-MA-008; TC-MR-017 … 021; TC-BC-012 … 016; TC-DB-001; TC-E2E-009, 010.

## 4. Defects

14 defects were found and all are fixed. Details are in `defect-log.md`.

| ID | Title | Severity | Status | Regression tests |
|---|---|---|---|---|
| DEF-001 | Payment can be confirmed without a blockchain transaction | Critical | Fixed | TC-CP-017, TC-CP-018 |
| DEF-002 | Status change of a refunded payment causes HTTP 500 | Medium | Fixed | TC-CP-019 |
| DEF-003 | Customer wallet can be linked without a signature | High | Fixed | TC-CP-022, TC-CW-011, TC-CW-012 |
| DEF-004 | Concurrent requests can create duplicate refunds | High | Fixed | TC-MR-020, TC-CP-027 |
| DEF-005 | Reused transaction hash returns HTTP 500 | Medium | Fixed | TC-CP-028, TC-MR-019 |
| DEF-006 | Transaction verification blocks the request for up to 180 seconds | Medium | Fixed | TC-CP-023, TC-BC-013, TC-E2E-009 |
| DEF-007 | Missing rate limits on public endpoints | Medium | Fixed | TC-MA-008 |
| DEF-008 | Old transactions are accepted for new payments | Medium | Fixed | TC-BC-015 |
| DEF-009 | Amounts with more than 8 decimal places are silently rounded | Low | Fixed | TC-CP-034 |
| DEF-010 | All SQL statements are written to the log | Low | Fixed | Configuration review |
| DEF-011 | No database migrations | Low | Fixed | TC-DB-001 |
| DEF-012 | "Continue Refund" could send a second refund transaction | Critical | Fixed | TC-MR-017, TC-E2E-010 |
| DEF-013 | Long order ID causes HTTP 500 | Low | Fixed | TC-CP-034 |
| DEF-014 | Status transition tests passed for the wrong reason (test defect) | Medium | Fixed | TC-CP-017 … 019, TC-CP-033 |

## 5. Limitations

- Selenium tests use mocked MetaMask and API responses. They verify the browser workflow and the order of API requests, not real blockchain transactions.
- Load and performance were not tested.
- Real Sepolia transactions were verified manually only.
- On the Render address MetaMask shows a phishing warning (false positive of its domain reputation check).

## 6. Conclusion

All 109 test cases are covered by automated tests and all 14 defects found during testing are fixed, each with a regression test. The customer payment and merchant refund workflows work as described in the sequence diagrams, with blockchain confirmation that does not block the server. The system meets the exit criteria of the test strategy and works in a deployed test environment on Render (Sepolia); MetaMask shows a false-positive domain warning there (section 2.5).
