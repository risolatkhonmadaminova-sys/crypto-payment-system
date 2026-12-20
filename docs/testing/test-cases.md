# Test Cases — Crypto Payment System

## 1. Document Information

**Project:** Crypto Payment System  
**Document:** Test Cases  
**Version:** 1.0  
**Date:** December 1, 2026

## 2. Test Case Format

Each test case includes:
- Test Case ID
- Test Scenario
- Preconditions
- Test Steps
- Expected Result
- Current Status

Statuses:
- **Covered** — an automated test for this scenario exists in the inspected test files.
- **Partial** — only part of the scenario is covered.
- **Planned** — additional automated testing is required.

---

## 3. Customer Wallet Authentication

| ID | Test Scenario | Expected Result | Status |
|---|---|---|---|
| TC-CW-001 | Request wallet challenge with valid customer ID and wallet address | Challenge nonce and expiration are returned | Covered |
| TC-CW-002 | Submit an invalid wallet address | HTTP 422 validation error | Covered |
| TC-CW-003 | Customer does not exist when requesting a challenge | HTTP 404 response | Partial |
| TC-CW-004 | Verify wallet using a valid signature | Wallet is verified and Customer JWT is returned | Covered |
| TC-CW-005 | Verify wallet with an unknown nonce | HTTP 404 response | Covered |
| TC-CW-006 | Reuse an already consumed nonce | HTTP 409 response | Covered |
| TC-CW-007 | Verify using an expired nonce | HTTP 410 response | Covered |
| TC-CW-008 | Submit an invalid wallet signature | HTTP 400 response | Covered |
| TC-CW-009 | Verify a wallet already linked to another customer | HTTP 409 response | Covered |
| TC-CW-010 | Submit an invalid customer ID or signature format | HTTP 422 response | Covered |

## 4. Customer Payment

| ID | Test Scenario | Expected Result | Status |
|---|---|---|---|
| TC-CP-001 | Create payment with valid customer data and API key | Payment is created with HTTP 201 | Covered |
| TC-CP-002 | Create payment without Idempotency-Key | HTTP 422 response | Covered |
| TC-CP-003 | Create payment with a negative amount | HTTP 422 response | Covered |
| TC-CP-004 | Create payment with zero amount | HTTP 422 response | Planned |
| TC-CP-005 | Create payment with unsupported currency | HTTP 422 response | Planned |
| TC-CP-006 | Create payment with an existing idempotency key and identical data | Existing payment is returned without duplication | Covered |
| TC-CP-007 | Reuse an idempotency key with different payment data | HTTP 409 conflict | Covered |
| TC-CP-008 | Create payment for a nonexistent customer | HTTP 404 response | Covered |
| TC-CP-009 | Create payment for a customer without a linked wallet | HTTP 409 response | Covered |
| TC-CP-010 | Create customer payment without authentication | HTTP 401 response | Covered |
| TC-CP-011 | Create customer payment with a valid Customer JWT | Payment is created using the customer ID from the JWT | Covered |
| TC-CP-012 | Prepare a payment belonging to another customer | HTTP 403 response | Planned |
| TC-CP-013 | Prepare a payment with a wallet that does not match the verified wallet | HTTP 403 response | Planned |
| TC-CP-014 | Prepare a payment that is not awaiting customer approval | HTTP 400 response | Planned |
| TC-CP-015 | Submit an invalid transaction hash | HTTP 422 response | Planned |
| TC-CP-016 | Submit a valid payment transaction hash | Blockchain transaction is independently verified and payment status is updated | Partial |

## 5. Merchant Authentication

| ID | Test Scenario | Expected Result | Status |
|---|---|---|---|
| TC-MA-001 | Request merchant wallet challenge using a valid address | Challenge is generated | Covered |
| TC-MA-002 | Request challenge using an invalid wallet address | HTTP 422 response | Covered |
| TC-MA-003 | Verify merchant wallet using a valid signature | Merchant JWT is returned | Covered |
| TC-MA-004 | Verify using an invalid signature or nonce | HTTP 400 response | Covered |
| TC-MA-005 | Access merchant dashboard without a Merchant JWT | HTTP 401 response | Covered |
| TC-MA-006 | Access merchant endpoints using an invalid or expired token | Access is rejected | Planned |
| TC-MA-007 | Attempt merchant authentication with an unauthorized wallet | Authentication is rejected | Covered |

## 6. Merchant Dashboard

| ID | Test Scenario | Expected Result | Status |
|---|---|---|---|
| TC-MD-001 | Retrieve merchant payments using a valid Merchant JWT | Payment list and summary data are returned | Covered |
| TC-MD-002 | Retrieve payments when no records exist | Empty list and total of zero are returned | Covered |
| TC-MD-003 | Search payments using an order ID or search term | Matching results are returned | Covered |
| TC-MD-004 | Retrieve payments using pagination parameters | Correct pagination values and results are returned | Covered |
| TC-MD-005 | Display a confirmed payment eligible for refund | `can_refund` is true | Covered |
| TC-MD-006 | Display a payment with a pending refund | `can_continue_refund` is true | Covered |
| TC-MD-007 | Access dashboard without merchant authentication | HTTP 401 response | Covered |

## 7. Merchant Refund

| ID | Test Scenario | Expected Result | Status |
|---|---|---|---|
| TC-MR-001 | Create refund for a confirmed payment | Refund record is created with pending status | Covered |
| TC-MR-002 | Create refund for a nonexistent payment | HTTP 400 response | Covered |
| TC-MR-003 | Attempt to refund a payment that is not confirmed | Refund creation is rejected | Covered |
| TC-MR-004 | Attempt to create a second refund for the same payment | Duplicate refund is rejected | Covered |
| TC-MR-005 | Prepare a transaction for an existing pending refund | Unsigned refund transaction data is returned | Covered |
| TC-MR-006 | Prepare a refund that does not exist | HTTP 400 response | Covered |
| TC-MR-007 | Submit a valid refund transaction hash | Transaction is verified and refund becomes confirmed | Partial |
| TC-MR-008 | Submit an invalid transaction hash format | HTTP 422 response | Covered |
| TC-MR-009 | Submit a transaction hash for a nonexistent refund | HTTP 400 response | Covered |
| TC-MR-010 | Submit a refund transaction with an incorrect sender | Transaction verification fails | Planned |
| TC-MR-011 | Submit a refund transaction with an incorrect recipient | Transaction verification fails | Planned |
| TC-MR-012 | Submit a refund transaction with an incorrect amount | Transaction verification fails | Planned |
| TC-MR-013 | Submit a transaction with a failed blockchain receipt | Refund is not confirmed | Partial |
| TC-MR-014 | Attempt to process a refund that is no longer pending | Processing is rejected | Covered |
| TC-MR-015 | Complete a valid refund | Original payment status becomes `refunded` | Covered |
| TC-MR-016 | Access refund endpoints without Merchant JWT | HTTP 401 response | Covered |

## 8. Blockchain Service

| ID | Test Scenario | Expected Result | Status |
|---|---|---|---|
| TC-BC-001 | Retrieve balance for a valid wallet | ETH and Wei balances are returned | Covered |
| TC-BC-002 | Retrieve balance for an invalid wallet address | Validation error is raised | Covered |
| TC-BC-003 | Prepare a valid customer payment transaction | Correct sender, recipient, amount and Sepolia chain ID are returned | Covered |
| TC-BC-004 | Prepare payment with insufficient ETH balance | Transaction preparation is rejected | Covered |
| TC-BC-005 | Prepare a valid merchant refund transaction | Correct merchant sender and customer recipient are returned | Covered |
| TC-BC-006 | Verify a successful payment transaction | Transaction is confirmed | Covered |
| TC-BC-007 | Verify payment from an incorrect sender | Transaction verification fails | Covered |
| TC-BC-008 | Verify a successful refund transaction | Refund transaction is confirmed | Covered |
| TC-BC-009 | Verify a refund with a failed receipt | Verification fails | Covered |
| TC-BC-010 | Verify a transaction with incorrect recipient or amount | Verification fails | Planned |
| TC-BC-011 | Blockchain provider is unavailable | Service returns an appropriate error response | Planned |

## 9. End-to-End UI Testing (Selenium)

These scenarios verify the complete application flow through the browser.

| ID | Test Scenario | Expected Result | Status |
|---|---|---|---|
| TC-E2E-001 | Open the customer payment interface | Customer interface loads correctly | Covered |
| TC-E2E-002 | Connect MetaMask and authenticate a customer | Customer wallet is verified using mocked MetaMask | Covered |
| TC-E2E-003 | Complete a customer payment | Payment is confirmed and displayed using mocked API and wallet responses | Covered |
| TC-E2E-004 | Open the merchant dashboard | Merchant dashboard is displayed after authentication | Covered |
| TC-E2E-005 | Search and inspect payment records | Correct payment information is displayed | Covered |
| TC-E2E-006 | Complete a merchant refund | Refund is confirmed and dashboard status is updated using mocked API and wallet responses | Covered |
| TC-E2E-007 | Refresh the dashboard after a refund | Updated refund and payment statuses remain visible | Covered |
| TC-E2E-008 | Attempt to access merchant dashboard without authentication | Dashboard remains inaccessible without authentication | Partial |

**Note:** MetaMask popup interaction and real Sepolia transactions may require a dedicated browser wallet test configuration. The Selenium E2E tests use mocked MetaMask wallet responses and mocked API responses. They verify browser workflows and request sequences without sending real ETH. Real customer payment and merchant refund flows were also manually tested on Sepolia.

---

## 10. Test Data

| Data | Example |
|---|---|
| Payment amount | `0.001 ETH` |
| Currency | `ETH` |
| Blockchain network | Sepolia |
| Chain ID | `11155111` |
| Customer wallet | Valid 20-byte Ethereum address |
| Merchant wallet | Configured merchant Ethereum address |
| Transaction hash | `0x` followed by 64 hexadecimal characters |
| Payment ID | UUID |
| Payment initial status | `awaiting_customer_approval` |
| Refund initial status | `pending` |
| Successful payment status | `confirmed` |
| Successful refund status | `confirmed` |
| Refunded payment status | `refunded` |

Use test accounts and test ETH only. Never store real private keys or wallet secrets in test files or source control.

## 11. Test Execution and Reporting

Backend automated tests are executed using:

```bash
python -m pytest
```

Backend syntax validation:

```bash
python -m compileall -q app
```

Git whitespace and patch validation:

```bash
git diff --check
```

Selenium tests are implemented in `tests/ui/` and can be executed separately:

`python -m pytest -v tests/ui/`

**Recorded regression execution — December 1, 2026:**
- Total tests: 89
- Passed: 89
- Failed: 0
- Skipped: 0
- Warnings: 1
- Execution time: 14.54 seconds

Additional checks completed successfully:
- `python -m compileall -q app`
- `git diff --check`

For each execution, record:
- Total test cases
- Passed tests
- Failed tests
- Skipped tests
- Execution date
- Defects identified
- Corrective actions

## 12. Completion Criteria

Testing is considered complete when:
1. All planned backend unit and API tests have been implemented and executed.
2. Customer payment and merchant refund scenarios pass.
3. Authentication and authorization checks pass.
4. Payment and refund status transitions are verified.
5. Selenium end-to-end tests pass for the supported browser workflows.
6. No unresolved critical or high-severity defects remain.
7. Final regression testing is completed and documented.
