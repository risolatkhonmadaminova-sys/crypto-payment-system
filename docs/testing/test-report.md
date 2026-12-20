# Test Report — Crypto Payment System

**Version:** 1.0  
**Date:** December 20, 2026  
**Related documents:** `test-strategy.md`, `test-cases.md`, `defect-log.md`

## 1. Summary

Testing covered the two main workflows from the sequence diagrams, **Customer Payment** and **Merchant Refund**, on four levels: unit, API, blockchain integration (mocked Web3) and end-to-end UI (Selenium).

| Metric | Result |
|---|---:|
| Test cases | 80 |
| Test cases covered by automated tests | 80 (100%) |
| Automated tests | 130 |
| Backend tests (Pytest) | 117 |
| UI / E2E tests (Selenium) | 13 |
| Defects found | 11 |
| Defects fixed | 2 (including 1 critical) |
| Defects open | 9 (0 critical) |

## 2. Test Execution Results

### 2.1 Final regression run

| Field | Value |
|---|---|
| Date | December 20, 2026 |
| Environment | macOS, Python 3.11, Google Chrome (headless) |
| Command | `python -m pytest tests/ -v` |
| Result | **130 passed**, 0 failed, 0 skipped, 1 warning (StarletteDeprecationWarning from a library, not a test failure), 9.19 s |

### 2.2 Results per test suite

| Test suite | Level | Tests | Test cases |
|---|---|---:|---|
| `tests/test_wallet_api.py` | API | 13 | TC-CW-001 … TC-CW-010 |
| `tests/test_payment_api.py` | API | 20 | TC-CP-001 … 005, 010, 011, 017, 018, 020, 021; TC-MA-005; TC-MD-001, 003, 004, 007 |
| `tests/test_payment_service.py` | Unit | 16 | TC-CP-001, 006 … 009, 017 … 019; TC-MD-002, 005, 006 |
| `tests/test_blockchain_api.py` | API | 12 | TC-CP-012 … TC-CP-016; TC-BC-011 |
| `tests/test_blockchain_service.py` | Unit / blockchain (mocked) | 17 | TC-BC-001 … TC-BC-010; TC-MR-010 … 013 |
| `tests/test_merchant_auth_service.py` | Unit / security | 11 | TC-MA-001 … 004, 007 |
| `tests/test_merchant_token.py` | Security | 8 | TC-MA-006 |
| `tests/test_refund_api.py` | API | 8 | TC-MR-001, 002, 005 … 009, 016 |
| `tests/test_refund_service.py` | Unit | 12 | TC-MR-001 … 006, 009, 013 … 015 |
| `tests/ui/test_frontend.py` | UI (Selenium) | 5 | TC-E2E-001, 002, 008 |
| `tests/ui/test_customer_payment_e2e.py` | E2E (Selenium) | 1 | TC-E2E-002, 003 |
| `tests/ui/test_merchant_dashboard.py` | E2E (Selenium) | 4 | TC-E2E-004, 005; TC-MD-001, 003 … 006 |
| `tests/ui/test_merchant_refund_e2e.py` | E2E (Selenium) | 1 | TC-E2E-006, 007 |
| `tests/ui/test_merchant_access_denied.py` | E2E (Selenium) | 2 | TC-E2E-008 |
| **Total** | | **130** | |

The full mapping of every test case to its automated test is in `test-cases.md`, section 13.

### 2.3 Manual testing on Sepolia

Automated tests mock MetaMask and the blockchain, so they are repeatable and send no real ETH. The real workflows were checked manually on the Sepolia test network:

| Workflow | Result |
|---|---|
| Customer payment with MetaMask (connect, verify, pay, blockchain verification) | Pass |
| Merchant refund with MetaMask (login, refund, blockchain verification) | Pass |

## 3. Changes in this test cycle

Compared with the previous execution on December 1, 2026 (89 tests):

1. **17 test cases moved from Planned / Partial to Covered**: TC-CW-003, TC-CP-004, 005, 012 … 016, TC-MA-006, TC-MR-007, 010 … 013, TC-BC-010, 011, TC-E2E-008.
2. **5 new test cases** for status handling and API access: TC-CP-017 … TC-CP-021.
3. **New test files**: `test_blockchain_api.py`, `test_merchant_token.py`, `ui/test_merchant_access_denied.py`.
4. **Traceability**: test case IDs added to all Selenium tests and to the names of new tests; traceability matrix added to `test-cases.md`.
5. **Detailed specifications** (preconditions, steps, test data, expected and actual result) added for all E2E test cases.

## 4. Defects

11 defects were found during testing and code review. Details are in `defect-log.md`.

| ID | Title | Severity | Status |
|---|---|---|---|
| DEF-001 | Payment can be confirmed without a blockchain transaction | Critical | Fixed |
| DEF-002 | Status change of a refunded payment causes HTTP 500 | Medium | Fixed |
| DEF-003 | Customer wallet can be linked without a signature | High | Open |
| DEF-004 | Concurrent requests can create duplicate refunds | High | Open |
| DEF-005 | Reused transaction hash returns HTTP 500 | Medium | Open |
| DEF-006 | Transaction verification blocks the request for up to 180 seconds | Medium | Open |
| DEF-007 | Missing rate limits on public endpoints | Medium | Open |
| DEF-008 | Old transactions are accepted for new payments | Medium | Open |
| DEF-009 | Amounts with more than 8 decimal places are silently rounded | Low | Open |
| DEF-010 | All SQL statements are written to the log | Low | Open |
| DEF-011 | No database migrations | Low | Open |

The critical defect DEF-001 was fixed and is covered by regression tests (TC-CP-017, TC-CP-018).

## 5. Limitations

- Selenium tests use mocked MetaMask and API responses. They verify the browser workflow and the order of API requests, not real blockchain transactions.
- Concurrency (DEF-004) and load were not tested automatically.
- Real Sepolia transactions were verified manually only.

## 6. Conclusion

All 80 test cases are covered by automated tests, and the critical defect found during testing is fixed. The customer payment and merchant refund workflows work as described in the sequence diagrams. The open High and Medium defects (DEF-003 … DEF-008) do not affect the test network demonstration, but must be fixed before deployment to production.
