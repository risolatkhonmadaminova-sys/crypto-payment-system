# Test Cases — Crypto Payment System

## 1. Document Information

**Project:** Crypto Payment System  
**Document:** Test Cases  
**Version:** 1.2\
**Date:** December 20, 2026

## 2. Test Case Format

Test cases are documented on two levels:

1. **Summary tables (sections 3–9)**: every test case with its ID, scenario, expected result and status.
2. **Detailed test case specifications (section 9.1)**: the end-to-end scenarios derived from the Customer Payment and Merchant Refund sequence diagrams. Each one includes:
   - Test Case ID
   - Test Scenario
   - Preconditions
   - Test Steps
   - Test Data
   - Expected Result
   - Actual Result
   - Status (Pass / Fail)

Section 13 contains the traceability matrix that links every test case to the automated test that implements it. Section 14 maps every step of the sequence diagrams to its test cases.

Statuses:
- **Covered** — an automated test for this scenario exists in the inspected test files.
- **Partial** — only part of the scenario is covered.
- **Planned** — additional automated testing is required.

All test cases in this version are **Covered**. Blockchain responses are mocked in automated tests; real Sepolia transactions were verified manually (see the note in section 9).

---

## 3. Customer Wallet Authentication

| ID | Test Scenario | Expected Result | Status |
|---|---|---|---|
| TC-CW-001 | Request wallet challenge with valid customer ID and wallet address | Challenge nonce and expiration are returned | Covered |
| TC-CW-002 | Submit an invalid wallet address | HTTP 422 validation error | Covered |
| TC-CW-003 | Customer does not exist when requesting a challenge | HTTP 404 response | Covered |
| TC-CW-004 | Verify wallet using a valid signature | Wallet is verified and Customer JWT is returned | Covered |
| TC-CW-005 | Verify wallet with an unknown nonce | HTTP 404 response | Covered |
| TC-CW-006 | Reuse an already consumed nonce | HTTP 409 response | Covered |
| TC-CW-007 | Verify using an expired nonce | HTTP 410 response | Covered |
| TC-CW-008 | Submit an invalid wallet signature | HTTP 400 response | Covered |
| TC-CW-009 | Verify a wallet already linked to another customer | HTTP 409 response | Covered |
| TC-CW-010 | Submit an invalid customer ID or signature format | HTTP 422 response | Covered |
| TC-CW-011 | Verify a declared wallet with a real Ethereum signature, then create a payment | `wallet_verified_at` is set; payment creation is allowed | Covered |
| TC-CW-012 | Sign the challenge with a different wallet | Verification is rejected; the wallet stays unverified | Covered |

## 4. Customer Payment

| ID | Test Scenario | Expected Result | Status |
|---|---|---|---|
| TC-CP-001 | Create payment with valid customer data and API key | Payment is created with HTTP 201 | Covered |
| TC-CP-002 | Create payment without Idempotency-Key | HTTP 422 response | Covered |
| TC-CP-003 | Create payment with a negative amount | HTTP 422 response | Covered |
| TC-CP-004 | Create payment with zero amount | HTTP 422 response | Covered |
| TC-CP-005 | Create payment with unsupported currency | HTTP 422 response | Covered |
| TC-CP-006 | Create payment with an existing idempotency key and identical data | Existing payment is returned without duplication | Covered |
| TC-CP-007 | Reuse an idempotency key with different payment data | HTTP 409 conflict | Covered |
| TC-CP-008 | Create payment for a nonexistent customer | HTTP 404 response | Covered |
| TC-CP-009 | Create payment for a customer without a linked wallet | HTTP 409 response | Covered |
| TC-CP-010 | Create customer payment without authentication | HTTP 401 response | Covered |
| TC-CP-011 | Create customer payment with a valid Customer JWT | Payment is created using the customer ID from the JWT | Covered |
| TC-CP-012 | Prepare a payment belonging to another customer | HTTP 403 response | Covered |
| TC-CP-013 | Prepare a payment with a wallet that does not match the verified wallet | HTTP 403 response | Covered |
| TC-CP-014 | Prepare a payment that is not awaiting customer approval | HTTP 400 response | Covered |
| TC-CP-015 | Submit an invalid transaction hash | HTTP 422 response | Covered |
| TC-CP-016 | Submit a valid payment transaction hash | The API answers immediately: the hash is saved and the payment becomes `pending_confirmation` (or `confirmed` if the transaction is already mined) | Covered |
| TC-CP-017 | Attempt to set a payment to `confirmed` (or `pending_confirmation` / `refunded`) manually through `PATCH /api/payments/{id}/status` | Request is rejected; a payment becomes `confirmed` only after blockchain verification (regression test for DEF-001) | Covered |
| TC-CP-018 | Cancel a payment that is awaiting customer approval | Payment status becomes `failed` | Covered |
| TC-CP-019 | Change the status of a `confirmed` or `refunded` payment | Change is rejected; final statuses cannot be changed (regression test for DEF-002) | Covered |
| TC-CP-020 | Create payment without an API key | HTTP 401 response | Covered |
| TC-CP-021 | Retrieve the payment list and a single payment using an API key | Payment data is returned | Covered |
| TC-CP-022 | Create a payment for a customer whose wallet is declared but not verified by signature | Rejected (HTTP 409); allowed after verification (regression test for DEF-003) | Covered |
| TC-CP-023 | Submit the hash of a transaction that is not mined yet | Response without waiting; payment `pending_confirmation`, transaction `pending` (regression test for DEF-006) | Covered |
| TC-CP-024 | Check the status after the transaction is mined | Payment becomes `confirmed` | Covered |
| TC-CP-025 | Transaction is rejected during confirmation (reverted, wrong data) | Payment returns to `awaiting_customer_approval` with the reason; the customer can pay again | Covered |
| TC-CP-026 | Submit a transaction that does not match the payment (amount, sender, recipient) | HTTP 400 at once; nothing is saved | Covered |
| TC-CP-027 | Submit the same hash twice, a second hash while one is pending, and five different hashes in parallel | Repeat is idempotent; second hash rejected; only one parallel request succeeds (regression test for DEF-004) | Covered |
| TC-CP-028 | Submit a hash already used by another payment or by a refund | Rejected: a transaction can be used only once (regression test for DEF-005) | Covered |
| TC-CP-029 | Submit a hash while the RPC provider is unavailable | The hash is saved as pending and confirmed later | Covered |
| TC-CP-030 | Transaction never appears on Sepolia (dropped) | After 30 minutes it is rejected and the payment returns to the customer | Covered |
| TC-CP-031 | Check the payment status: as owner, as another customer, without JWT | 200 / 403 / 401 | Covered |
| TC-CP-032 | Customer closes the browser before the transaction is mined | The background check confirms the payment | Covered |
| TC-CP-033 | Cancel a payment after its transaction was sent | Rejected: the payment stays `pending_confirmation` | Covered |
| TC-CP-034 | Amount with more than 8 decimal places or 18 digits; order ID empty or longer than 100 characters | HTTP 422 (regression tests for DEF-009, DEF-013) | Covered |

## 5. Merchant Authentication

| ID | Test Scenario | Expected Result | Status |
|---|---|---|---|
| TC-MA-001 | Request merchant wallet challenge using a valid address | Challenge is generated | Covered |
| TC-MA-002 | Request challenge using an invalid wallet address | HTTP 422 response | Covered |
| TC-MA-003 | Verify merchant wallet using a valid signature | Merchant JWT is returned | Covered |
| TC-MA-004 | Verify using an invalid signature or nonce | HTTP 400 response | Covered |
| TC-MA-005 | Access merchant dashboard without a Merchant JWT | HTTP 401 response | Covered |
| TC-MA-006 | Access merchant endpoints using an invalid or expired token | Access is rejected | Covered |
| TC-MA-007 | Attempt merchant authentication with an unauthorized wallet | Authentication is rejected | Covered |
| TC-MA-008 | Send more than 5 merchant challenge requests in one minute | The 6th request returns HTTP 429 (regression test for DEF-007) | Covered |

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
| TC-MR-007 | Submit a valid refund transaction hash | The API answers immediately; the refund becomes `pending_confirmation` (or `confirmed` if already mined) | Covered |
| TC-MR-008 | Submit an invalid transaction hash format | HTTP 422 response | Covered |
| TC-MR-009 | Submit a transaction hash for a nonexistent refund | HTTP 400 response | Covered |
| TC-MR-010 | Submit a refund transaction with an incorrect sender | Transaction verification fails | Covered |
| TC-MR-011 | Submit a refund transaction with an incorrect recipient | Transaction verification fails | Covered |
| TC-MR-012 | Submit a refund transaction with an incorrect amount | Transaction verification fails | Covered |
| TC-MR-013 | Refund transaction fails on the blockchain | Refund is not confirmed; it returns to `pending` with the reason | Covered |
| TC-MR-014 | Attempt to process a refund that is no longer pending | Processing is rejected | Covered |
| TC-MR-015 | Complete a valid refund | Original payment status becomes `refunded` | Covered |
| TC-MR-016 | Access refund endpoints without Merchant JWT | HTTP 401 response | Covered |
| TC-MR-017 | Prepare or send a second refund transaction while the first one is waiting for confirmation | Rejected: no double refund (regression test for DEF-012) | Covered |
| TC-MR-018 | Refund transaction is confirmed | Refund `confirmed`, payment `refunded` | Covered |
| TC-MR-019 | Refund transaction is rejected; a payment transaction hash is reused as a refund | Refund returns to `pending` and can be sent again; reused hash is rejected | Covered |
| TC-MR-020 | Five refund requests for the same payment at the same moment | Exactly one refund is created (regression test for DEF-004) | Covered |
| TC-MR-021 | Check the refund status with and without Merchant JWT | 200 / 401 | Covered |

## 8. Blockchain Service

| ID | Test Scenario | Expected Result | Status |
|---|---|---|---|
| TC-BC-001 | Retrieve balance for a valid wallet | ETH and Wei balances are returned | Covered |
| TC-BC-002 | Retrieve balance for an invalid wallet address | Validation error is raised | Covered |
| TC-BC-003 | Prepare a valid customer payment transaction | Correct sender, recipient, amount and Sepolia chain ID are returned | Covered |
| TC-BC-004 | Prepare payment with insufficient ETH balance | Transaction preparation is rejected | Covered |
| TC-BC-005 | Prepare a valid merchant refund transaction | Correct merchant sender and customer recipient are returned | Covered |
| TC-BC-006 | Check a successful, mined payment transaction | Result `confirmed` | Covered |
| TC-BC-007 | Check a transaction from an incorrect sender | Result `rejected` with the reason | Covered |
| TC-BC-008 | Check a successful refund transaction (merchant to customer) | Result `confirmed` | Covered |
| TC-BC-009 | Check a transaction with a failed receipt | Result `rejected` | Covered |
| TC-BC-010 | Check a transaction with incorrect recipient or amount (±1 wei) | Result `rejected` | Covered |
| TC-BC-011 | Blockchain provider is unavailable | `BlockchainUnavailableError`; API returns HTTP 503 | Covered |
| TC-BC-012 | Transaction is not visible on the node yet | Result `pending` | Covered |
| TC-BC-013 | Transaction is visible but not mined | Result `pending`; the check does not wait | Covered |
| TC-BC-014 | Fewer block confirmations than `MIN_CONFIRMATIONS` | Result `pending` until enough confirmations | Covered |
| TC-BC-015 | Transaction was mined before the payment was created | Result `rejected` (regression test for DEF-008) | Covered |
| TC-BC-016 | Invalid transaction hash format | `ValueError` | Covered |

### 8.1 Database Migrations

| ID | Test Scenario | Expected Result | Status |
|---|---|---|---|
| TC-DB-001 | Apply all migrations to an empty PostgreSQL database, compare with the models, roll back to 0001 and apply again | No differences between migrations and models; downgrade and upgrade succeed (regression test for DEF-011) | Covered |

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
| TC-E2E-008 | Attempt to access merchant dashboard without authentication | Dashboard remains inaccessible without authentication | Covered |
| TC-E2E-009 | Payment waits for blockchain confirmation | "Waiting for blockchain confirmation" is shown, then "Payment confirmed successfully!" | Covered |
| TC-E2E-010 | Check a refund whose transaction was already sent | "Check Refund Status" confirms it without a second transaction | Covered |

**Note:** MetaMask popup interaction and real Sepolia transactions may require a dedicated browser wallet test configuration. The Selenium E2E tests use mocked MetaMask wallet responses and mocked API responses. They verify browser workflows and request sequences without sending real ETH. Real customer payment and merchant refund flows were also manually tested on Sepolia.

### 9.1 Detailed End-to-End Test Case Specifications

These test cases follow the **Customer Payment** and **Merchant Refund** sequence diagrams. Each one is automated with Selenium in `tests/ui/`. The browser wallet (`window.ethereum`) and the backend API (`window.fetch`) are mocked, so the tests are repeatable and send no real ETH.

**Common preconditions for all E2E test cases**

- The frontend is served by a local web server (started automatically by the `frontend_url` fixture in `tests/ui/conftest.py`).
- Google Chrome is installed; Selenium runs it in headless mode.
- Mocked wallet network: Sepolia (chain ID `0xaa36a7`).

---

#### TC-E2E-001 — Open the customer payment interface

| Field | Value |
|---|---|
| Preconditions | Frontend is available. No wallet is connected. |
| Test Steps | 1. Open the application URL.<br>2. Read the page heading.<br>3. Check the payment controls before wallet verification. |
| Test Data | — |
| Expected Result | Heading "Crypto Payment System" is displayed. Payment controls are disabled until the wallet is verified. |
| Actual Result | As expected. |
| Status | Pass |
| Automated by | `test_frontend.py::test_frontend_loads`, `test_frontend.py::test_customer_payment_controls_initial_state` |

#### TC-E2E-002 — Connect MetaMask and authenticate a customer

| Field | Value |
|---|---|
| Preconditions | Customer exists (ID 1). Mocked MetaMask returns account `0x2222…2222`. |
| Test Steps | 1. Click **Connect Wallet**.<br>2. Check address, network and balance.<br>3. Click **Verify Wallet**.<br>4. The frontend requests a challenge (`POST /api/wallet/challenge`), signs it (`personal_sign`) and sends it for verification (`POST /api/wallet/verify`). |
| Test Data | Wallet `0x2222…2222`, balance 1.25 ETH, customer ID 1. |
| Expected Result | "Wallet connected successfully!", "Network: Sepolia", "Balance: 1.25 ETH", then "Wallet ownership verified successfully!". The challenge contains customer ID 1, and the verification request sends the received nonce and the signature. Without MetaMask, the error "MetaMask is not installed." is shown. |
| Actual Result | As expected. |
| Status | Pass |
| Automated by | `test_customer_payment_e2e.py::test_customer_payment_complete_flow` (steps 1–2), `test_frontend.py::test_customer_connect_without_metamask` |

#### TC-E2E-003 — Complete a customer payment

| Field | Value |
|---|---|
| Preconditions | Customer wallet is verified and a Customer JWT is stored (TC-E2E-002). |
| Test Steps | 1. Enter amount `0.01`.<br>2. Click **Pay**.<br>3. The frontend creates the payment (`POST /api/payments/customer` with Customer JWT and `Idempotency-Key`).<br>4. The frontend prepares the transaction (`POST /api/blockchain/prepare-payment/{id}`).<br>5. Mocked MetaMask sends the transaction (`eth_sendTransaction`).<br>6. The frontend submits the hash (`POST /api/blockchain/save-transaction`). |
| Test Data | Amount 0.01 ETH, currency ETH, transaction hash `0xaaaa…aaaa`. |
| Expected Result | "Payment confirmed successfully!" is displayed, the amount field is cleared, and the API calls happen in the order of the sequence diagram with correct headers and body. (The mocked backend confirms at once; waiting for confirmation is TC-E2E-009.) |
| Actual Result | As expected. |
| Status | Pass |
| Automated by | `test_customer_payment_e2e.py::test_customer_payment_complete_flow` |

#### TC-E2E-004 — Open the merchant dashboard

| Field | Value |
|---|---|
| Preconditions | Mocked MetaMask returns the merchant wallet `0x1111…1111`. API returns 24 payments. |
| Test Steps | 1. Click **Merchant Login**.<br>2. The frontend requests a merchant challenge, signs it and verifies it.<br>3. The dashboard loads payments with the Merchant JWT. |
| Test Data | 24 payments: 2 confirmed, 1 refunded, 1 with a pending refund, 1 failed, 19 pending. |
| Expected Result | "Merchant authenticated successfully!". Statistics: total 24, confirmed 2, refunded 1, pending refunds 1. 20 rows are shown on the first page. |
| Actual Result | As expected. |
| Status | Pass |
| Automated by | `test_merchant_dashboard.py::test_merchant_login_and_dashboard_display` |

#### TC-E2E-005 — Search and inspect payment records

| Field | Value |
|---|---|
| Preconditions | Merchant is logged in (TC-E2E-004). |
| Test Steps | 1. Check the action shown for each payment status.<br>2. Enter `ORDER-003` in search.<br>3. Use the pagination buttons. |
| Test Data | Search term `ORDER-003`. |
| Expected Result | Confirmed payment shows **Refund**; pending refund shows **Continue Refund**; refunded payment shows "Refunded"; failed payment shows "Not available". Search shows "Showing 1 of 1 payments." with `payment-003`. Pagination shows the remaining records. |
| Actual Result | As expected. |
| Status | Pass |
| Automated by | `test_merchant_dashboard.py::test_merchant_payment_statuses_and_refund_actions`, `::test_merchant_dashboard_search`, `::test_merchant_dashboard_pagination` |

#### TC-E2E-006 — Complete a merchant refund

| Field | Value |
|---|---|
| Preconditions | Merchant is logged in. Payment `payment-refund-001` is confirmed and can be refunded. |
| Test Steps | 1. Click **Refund** for the payment.<br>2. The frontend creates the refund, prepares the transaction, sends it through mocked MetaMask and submits the hash.<br>3. Wait for the result. |
| Test Data | Merchant `0x1111…1111`, customer `0x2222…2222`, amount 0.01 ETH (10¹⁶ wei). |
| Expected Result | "Refund confirmed successfully!". All refund requests use the Merchant JWT. The MetaMask transaction goes from the merchant to the customer with exactly 10¹⁶ wei. |
| Actual Result | As expected. |
| Status | Pass |
| Automated by | `test_merchant_refund_e2e.py::test_merchant_refund_complete_flow` (steps 1–4, 6–7) |

#### TC-E2E-007 — Refresh the dashboard after a refund

| Field | Value |
|---|---|
| Preconditions | Refund from TC-E2E-006 is confirmed. |
| Test Steps | 1. Wait for the dashboard to reload payments after the refund.<br>2. Read the payment row. |
| Test Data | — |
| Expected Result | The payment row shows "Refunded". |
| Actual Result | As expected. |
| Status | Pass |
| Automated by | `test_merchant_refund_e2e.py::test_merchant_refund_complete_flow` (step 5) |

#### TC-E2E-008 — Access the merchant dashboard without authentication

| Field | Value |
|---|---|
| Preconditions | Frontend is open. Merchant is not logged in. |
| Test Steps | 1. Open the page and check the dashboard.<br>2. Click **Merchant Login** without MetaMask.<br>3. Click **Merchant Login** with a wallet that is not the merchant wallet (challenge rejected).<br>4. Click **Merchant Login** with a signature that is rejected by the backend. |
| Test Data | Non-merchant wallet `0x3333…3333`. Backend errors: "Wallet is not the configured merchant wallet", "Signature does not belong to merchant wallet". |
| Expected Result | The dashboard stays hidden in every case, the error is shown as "Merchant login failed: …", and payment data (`/api/payments/merchant`) is never requested. |
| Actual Result | As expected (final regression run, December 20, 2026). |
| Status | Pass |
| Automated by | `test_frontend.py::test_merchant_dashboard_is_hidden_initially`, `test_frontend.py::test_merchant_login_without_metamask`, `test_merchant_access_denied.py::test_tc_e2e_008_dashboard_stays_hidden_when_login_rejected` |

#### TC-E2E-009 — Payment waits for blockchain confirmation

| Field | Value |
|---|---|
| Preconditions | Mocked backend answers the hash submission with `pending_confirmation`; the first status check is still pending, the second is confirmed. |
| Test Steps | 1. Connect and verify the wallet.<br>2. Enter `0.01` and click **Pay**.<br>3. Watch the payment status text.<br>4. Wait for confirmation. |
| Test Data | Amount 0.01 ETH, transaction hash `0xbbbb…bbbb`. |
| Expected Result | "Waiting for blockchain confirmation..." is shown, then "Payment confirmed successfully!". The status endpoint `GET /api/blockchain/payment-status/{id}` is called twice; MetaMask sends exactly one transaction. |
| Actual Result | As expected. |
| Status | Pass |
| Automated by | `test_confirmation_e2e.py::test_tc_e2e_009_payment_waits_for_blockchain_confirmation` |

#### TC-E2E-010 — Check a refund that was already sent

| Field | Value |
|---|---|
| Preconditions | Merchant is logged in. A payment has a refund in status `pending_confirmation` (its transaction was already sent). |
| Test Steps | 1. Open the dashboard.<br>2. Click **Check Refund Status**.<br>3. Wait for the result. |
| Test Data | Payment `payment-check-001`, refund transaction `0xbbbb…bbbb`. |
| Expected Result | The row offers only **Check Refund Status** (not "Continue Refund"), the pending refund is counted, "Refund confirmed successfully!" is shown, the row becomes "Refunded". No refund is prepared, no MetaMask transaction is sent, no hash is submitted again. |
| Actual Result | As expected. |
| Status | Pass |
| Automated by | `test_confirmation_e2e.py::test_tc_e2e_010_check_refund_status_sends_no_new_transaction` |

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
| Payment statuses | `awaiting_customer_approval` → `pending_confirmation` → `confirmed` → `refunded`; cancelled: `failed` |
| Refund statuses | `pending` → `pending_confirmation` → `confirmed` |

Use test accounts and test ETH only. Never store real private keys or wallet secrets in test files or source control.

## 11. Test Execution and Reporting

All automated tests (backend and Selenium):

```bash
python -m pytest tests/ -v
```

Database tests use an in-memory SQLite database by default. To run them on PostgreSQL, including the concurrency tests (TC-MR-020, TC-CP-027) and the migration test (TC-DB-001), create a test database and set `TEST_DATABASE_URL`:

```bash
docker exec -it crypto_payment_db createdb -U crypto_user crypto_test
TEST_DATABASE_URL=postgresql+psycopg://crypto_user:crypto_password@localhost:5434/crypto_test python -m pytest tests/ -v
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

**Latest regression execution:** see `docs/testing/test-report.md` for the results per suite and the defects found.

Previous execution (December 1, 2026, version 1.0): 89 tests passed.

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

## 13. Traceability Matrix

The matrix links every test case to the automated tests that implement it: 109 test cases and 151 test functions, with no test case and no test function left unlinked. New test functions contain the test case ID in their name (for example `test_tc_cp_012_...`), and every Selenium test has the test case ID in its docstring.

| Test Case | Automated test(s) |
|---|---|
| TC-CW-001 | `tests/test_wallet_api.py::test_create_wallet_challenge_success` |
| TC-CW-002 | `tests/test_wallet_api.py::test_create_wallet_challenge_invalid_address`<br>`tests/test_wallet_api.py::test_create_wallet_challenge_value_error` |
| TC-CW-003 | `tests/test_wallet_api.py::test_tc_cw_003_challenge_customer_not_found` |
| TC-CW-004 | `tests/test_wallet_api.py::test_verify_wallet_success`<br>`tests/test_wallet_flow.py::test_tc_cw_011_signature_verifies_wallet_and_allows_payment` |
| TC-CW-005 | `tests/test_wallet_api.py::test_verify_wallet_challenge_not_found` |
| TC-CW-006 | `tests/test_wallet_api.py::test_verify_wallet_challenge_already_used` |
| TC-CW-007 | `tests/test_wallet_api.py::test_verify_wallet_challenge_expired` |
| TC-CW-008 | `tests/test_wallet_api.py::test_verify_wallet_invalid_signature` |
| TC-CW-009 | `tests/test_wallet_api.py::test_verify_wallet_already_linked` |
| TC-CW-010 | `tests/test_wallet_api.py::test_verify_wallet_invalid_customer_id`<br>`tests/test_wallet_api.py::test_verify_wallet_invalid_signature_format`<br>`tests/test_wallet_api.py::test_verify_wallet_customer_not_found` |
| TC-CW-011 | `tests/test_wallet_flow.py::test_tc_cw_011_signature_verifies_wallet_and_allows_payment` |
| TC-CW-012 | `tests/test_wallet_flow.py::test_tc_cw_012_signature_from_other_wallet_rejected` |
| TC-CP-001 | `tests/test_payment_api.py::test_create_payment_success`<br>`tests/test_payment_service.py::test_create_payment_successfully` |
| TC-CP-002 | `tests/test_payment_api.py::test_missing_idempotency_key` |
| TC-CP-003 | `tests/test_payment_api.py::test_invalid_payment_amount` |
| TC-CP-004 | `tests/test_payment_api.py::test_tc_cp_004_zero_payment_amount` |
| TC-CP-005 | `tests/test_payment_api.py::test_tc_cp_005_unsupported_currency` |
| TC-CP-006 | `tests/test_payment_service.py::test_idempotency_accepts_same_payment_data`<br>`tests/test_payment_service.py::test_create_payment_returns_existing_payment` |
| TC-CP-007 | `tests/test_payment_service.py::test_idempotency_rejects_different_amount`<br>`tests/test_payment_service.py::test_idempotency_rejects_different_order` |
| TC-CP-008 | `tests/test_payment_service.py::test_create_payment_customer_not_found` |
| TC-CP-009 | `tests/test_payment_service.py::test_create_payment_without_wallet` |
| TC-CP-010 | `tests/test_payment_api.py::test_create_customer_payment_requires_authentication` |
| TC-CP-011 | `tests/test_payment_api.py::test_create_customer_payment_success` |
| TC-CP-012 | `tests/test_blockchain_api.py::test_tc_cp_012_prepare_payment_of_another_customer` |
| TC-CP-013 | `tests/test_blockchain_api.py::test_tc_cp_013_prepare_payment_wallet_mismatch` |
| TC-CP-014 | `tests/test_blockchain_api.py::test_tc_cp_014_prepare_payment_wrong_status` |
| TC-CP-015 | `tests/test_blockchain_api.py::test_tc_cp_015_save_invalid_transaction_hash` |
| TC-CP-016 | `tests/test_blockchain_api.py::test_tc_cp_016_save_valid_transaction_hash` |
| TC-CP-017 | `tests/test_payment_api.py::test_update_payment_status_rejects_manual_confirmation`<br>`tests/test_payment_flow.py::test_tc_cp_017_manual_confirmation_rejected` |
| TC-CP-018 | `tests/test_payment_api.py::test_update_payment_status_success`<br>`tests/test_payment_flow.py::test_tc_cp_018_cancel_awaiting_payment` |
| TC-CP-019 | `tests/test_payment_flow.py::test_tc_cp_019_final_status_cannot_change` |
| TC-CP-020 | `tests/test_payment_api.py::test_missing_api_key` |
| TC-CP-021 | `tests/test_payment_api.py::test_get_all_payments`<br>`tests/test_payment_api.py::test_get_payment_success` |
| TC-CP-022 | `tests/test_payment_flow.py::test_tc_cp_022_payment_requires_verified_wallet`<br>`tests/test_payment_flow.py::test_tc_cp_022_payment_created_for_verified_wallet` |
| TC-CP-023 | `tests/test_payment_flow.py::test_tc_cp_023_submit_returns_immediately_as_pending`<br>`tests/test_payment_flow.py::test_pending_payment_ids_lists_only_pending` |
| TC-CP-024 | `tests/test_payment_flow.py::test_tc_cp_024_status_check_confirms_payment`<br>`tests/test_payment_flow.py::test_tc_cp_024_already_mined_transaction_confirmed_at_submit` |
| TC-CP-025 | `tests/test_payment_flow.py::test_tc_cp_025_rejected_transaction_returns_payment_to_customer` |
| TC-CP-026 | `tests/test_payment_flow.py::test_tc_cp_026_wrong_transaction_rejected_immediately`<br>`tests/test_blockchain_api.py::test_tc_cp_026_save_rejected_transaction_returns_400` |
| TC-CP-027 | `tests/test_payment_flow.py::test_tc_cp_027_repeated_submit_is_idempotent`<br>`tests/test_payment_flow.py::test_tc_cp_027_second_transaction_rejected_while_pending`<br>`tests/test_refund_flow.py::test_tc_cp_027_concurrent_submissions_accept_one_transaction` |
| TC-CP-028 | `tests/test_payment_flow.py::test_tc_cp_028_hash_used_by_another_payment`<br>`tests/test_payment_flow.py::test_tc_cp_028_hash_used_by_refund` |
| TC-CP-029 | `tests/test_payment_flow.py::test_tc_cp_029_hash_saved_when_blockchain_unavailable` |
| TC-CP-030 | `tests/test_payment_flow.py::test_tc_cp_030_dropped_transaction_rejected_after_timeout` |
| TC-CP-031 | `tests/test_blockchain_api.py::test_tc_cp_031_payment_status_check`<br>`tests/test_blockchain_api.py::test_tc_cp_031_payment_status_of_another_customer`<br>`tests/test_blockchain_api.py::test_tc_cp_031_payment_status_requires_authentication` |
| TC-CP-032 | `tests/test_payment_flow.py::test_tc_cp_032_background_check_confirms_pending_payments` |
| TC-CP-033 | `tests/test_payment_flow.py::test_tc_cp_033_pending_payment_cannot_be_cancelled` |
| TC-CP-034 | `tests/test_payment_api.py::test_tc_cp_034_amount_precision_and_order_id_length` |
| TC-MA-001 | `tests/test_merchant_auth_service.py::test_create_merchant_challenge_success` |
| TC-MA-002 | `tests/test_merchant_auth_service.py::test_create_merchant_challenge_invalid_address` |
| TC-MA-003 | `tests/test_merchant_auth_service.py::test_verify_merchant_signature_success` |
| TC-MA-004 | `tests/test_merchant_auth_service.py::test_verify_merchant_challenge_not_found`<br>`tests/test_merchant_auth_service.py::test_verify_invalid_signature_rejected`<br>`tests/test_merchant_auth_service.py::test_verify_used_challenge_rejected`<br>`tests/test_merchant_auth_service.py::test_verify_expired_challenge_rejected`<br>`tests/test_merchant_auth_service.py::test_verify_customer_challenge_rejected` |
| TC-MA-005 | `tests/test_payment_api.py::test_merchant_payments_requires_merchant_auth` |
| TC-MA-006 | `tests/test_merchant_token.py::test_tc_ma_006_valid_merchant_token_accepted`<br>`tests/test_merchant_token.py::test_tc_ma_006_expired_merchant_token_rejected`<br>`tests/test_merchant_token.py::test_tc_ma_006_token_with_wrong_secret_rejected`<br>`tests/test_merchant_token.py::test_tc_ma_006_customer_token_rejected`<br>`tests/test_merchant_token.py::test_tc_ma_006_token_for_other_wallet_rejected`<br>`tests/test_merchant_token.py::test_tc_ma_006_malformed_token_rejected` |
| TC-MA-008 | `tests/test_rate_limits.py::test_tc_ma_008_merchant_challenge_rate_limit` |
| TC-MA-007 | `tests/test_merchant_auth_service.py::test_create_merchant_challenge_unauthorized_wallet`<br>`tests/test_merchant_auth_service.py::test_verify_challenge_with_wrong_wallet_rejected`<br>`tests/test_merchant_auth_service.py::test_verify_signature_from_another_wallet_rejected` |
| TC-MD-001 | `tests/test_payment_api.py::test_merchant_get_payments_success`<br>`tests/ui/test_merchant_dashboard.py::test_merchant_login_and_dashboard_display` |
| TC-MD-002 | `tests/test_payment_service.py::test_merchant_payments_empty_result` |
| TC-MD-003 | `tests/test_payment_api.py::test_merchant_payments_search_and_pagination`<br>`tests/ui/test_merchant_dashboard.py::test_merchant_dashboard_search` |
| TC-MD-004 | `tests/test_payment_api.py::test_merchant_payments_search_and_pagination`<br>`tests/ui/test_merchant_dashboard.py::test_merchant_dashboard_pagination` |
| TC-MD-005 | `tests/test_payment_service.py::test_merchant_payment_can_be_refunded`<br>`tests/ui/test_merchant_dashboard.py::test_merchant_payment_statuses_and_refund_actions` |
| TC-MD-006 | `tests/test_payment_service.py::test_merchant_payment_can_continue_pending_refund`<br>`tests/ui/test_merchant_dashboard.py::test_merchant_payment_statuses_and_refund_actions` |
| TC-MD-007 | `tests/test_payment_api.py::test_merchant_payments_requires_merchant_auth` |
| TC-MR-001 | `tests/test_refund_api.py::test_create_refund_success`<br>`tests/test_refund_service.py::test_create_refund_success`<br>`tests/test_refund_flow.py::test_tc_mr_001_create_refund` |
| TC-MR-002 | `tests/test_refund_api.py::test_create_refund_payment_not_found`<br>`tests/test_refund_service.py::test_create_refund_payment_not_found` |
| TC-MR-003 | `tests/test_refund_service.py::test_create_refund_only_confirmed_payment`<br>`tests/test_refund_flow.py::test_tc_mr_003_refund_requires_confirmed_payment` |
| TC-MR-004 | `tests/test_refund_service.py::test_create_refund_already_exists`<br>`tests/test_refund_flow.py::test_tc_mr_004_second_refund_rejected` |
| TC-MR-005 | `tests/test_refund_api.py::test_prepare_refund_success`<br>`tests/test_refund_service.py::test_prepare_refund_success` |
| TC-MR-006 | `tests/test_refund_api.py::test_prepare_refund_not_found`<br>`tests/test_refund_service.py::test_prepare_refund_not_found` |
| TC-MR-007 | `tests/test_refund_api.py::test_save_refund_transaction_success` |
| TC-MR-008 | `tests/test_refund_api.py::test_save_refund_transaction_invalid_hash` |
| TC-MR-009 | `tests/test_refund_api.py::test_save_refund_transaction_not_found` |
| TC-MR-010 | `tests/test_blockchain_service.py::test_tc_mr_010_refund_wrong_sender` |
| TC-MR-011 | `tests/test_blockchain_service.py::test_tc_mr_011_refund_wrong_recipient` |
| TC-MR-012 | `tests/test_blockchain_service.py::test_tc_mr_012_refund_wrong_amount` |
| TC-MR-013 | `tests/test_refund_flow.py::test_tc_mr_019_rejected_refund_can_be_sent_again` |
| TC-MR-014 | `tests/test_refund_service.py::test_prepare_refund_not_pending`<br>`tests/test_refund_flow.py::test_tc_mr_014_confirmed_refund_cannot_be_processed` |
| TC-MR-015 | `tests/test_refund_flow.py::test_tc_mr_018_refund_confirmation_marks_payment_refunded` |
| TC-MR-016 | `tests/test_refund_api.py::test_create_refund_without_merchant_token` |
| TC-MR-017 | `tests/test_refund_flow.py::test_tc_mr_017_no_second_refund_transaction_while_pending` |
| TC-MR-018 | `tests/test_refund_flow.py::test_tc_mr_018_refund_confirmation_marks_payment_refunded` |
| TC-MR-019 | `tests/test_refund_flow.py::test_tc_mr_019_rejected_refund_can_be_sent_again`<br>`tests/test_refund_flow.py::test_tc_mr_019_payment_hash_cannot_be_reused_for_refund` |
| TC-MR-020 | `tests/test_refund_flow.py::test_tc_mr_020_concurrent_refunds_create_one_refund` |
| TC-MR-021 | `tests/test_refund_api.py::test_tc_mr_021_refund_status_check`<br>`tests/test_refund_api.py::test_tc_mr_021_refund_status_requires_merchant_token` |
| TC-BC-001 | `tests/test_blockchain_service.py::test_get_wallet_balance_success` |
| TC-BC-002 | `tests/test_blockchain_service.py::test_get_wallet_balance_invalid_address` |
| TC-BC-003 | `tests/test_blockchain_service.py::test_prepare_payment_transaction_success` |
| TC-BC-004 | `tests/test_blockchain_service.py::test_prepare_payment_insufficient_balance` |
| TC-BC-005 | `tests/test_blockchain_service.py::test_prepare_refund_transaction_success` |
| TC-BC-006 | `tests/test_blockchain_service.py::test_tc_bc_006_check_transfer_confirmed` |
| TC-BC-007 | `tests/test_blockchain_service.py::test_tc_bc_007_check_transfer_wrong_sender` |
| TC-BC-008 | `tests/test_blockchain_service.py::test_tc_bc_008_check_refund_confirmed` |
| TC-BC-009 | `tests/test_blockchain_service.py::test_tc_bc_009_check_transfer_failed_receipt` |
| TC-BC-010 | `tests/test_blockchain_service.py::test_tc_bc_010_check_transfer_wrong_recipient`<br>`tests/test_blockchain_service.py::test_tc_bc_010_check_transfer_wrong_amount` |
| TC-BC-011 | `tests/test_blockchain_service.py::test_tc_bc_011_check_transfer_provider_unavailable`<br>`tests/test_blockchain_api.py::test_tc_bc_011_blockchain_provider_unavailable`<br>`tests/test_blockchain_api.py::test_tc_bc_011_prepare_payment_provider_unavailable` |
| TC-BC-012 | `tests/test_blockchain_service.py::test_tc_bc_012_check_transfer_not_visible_is_pending` |
| TC-BC-013 | `tests/test_blockchain_service.py::test_tc_bc_013_check_transfer_not_mined_is_pending` |
| TC-BC-014 | `tests/test_blockchain_service.py::test_tc_bc_014_check_transfer_waits_for_confirmations` |
| TC-BC-015 | `tests/test_blockchain_service.py::test_tc_bc_015_check_transfer_older_than_payment` |
| TC-BC-016 | `tests/test_blockchain_service.py::test_check_transfer_invalid_hash` |
| TC-DB-001 | `tests/test_migrations.py::test_tc_db_001_migrations_match_models` |
| TC-E2E-001 | `tests/ui/test_frontend.py::test_frontend_loads`<br>`tests/ui/test_frontend.py::test_customer_payment_controls_initial_state` |
| TC-E2E-002 | `tests/ui/test_customer_payment_e2e.py::test_customer_payment_complete_flow`<br>`tests/ui/test_frontend.py::test_customer_connect_without_metamask` |
| TC-E2E-003 | `tests/ui/test_customer_payment_e2e.py::test_customer_payment_complete_flow` |
| TC-E2E-004 | `tests/ui/test_merchant_dashboard.py::test_merchant_login_and_dashboard_display` |
| TC-E2E-005 | `tests/ui/test_merchant_dashboard.py::test_merchant_dashboard_search`<br>`tests/ui/test_merchant_dashboard.py::test_merchant_payment_statuses_and_refund_actions`<br>`tests/ui/test_merchant_dashboard.py::test_merchant_dashboard_pagination` |
| TC-E2E-006 | `tests/ui/test_merchant_refund_e2e.py::test_merchant_refund_complete_flow` |
| TC-E2E-007 | `tests/ui/test_merchant_refund_e2e.py::test_merchant_refund_complete_flow` |
| TC-E2E-008 | `tests/ui/test_frontend.py::test_merchant_dashboard_is_hidden_initially`<br>`tests/ui/test_frontend.py::test_merchant_login_without_metamask`<br>`tests/ui/test_merchant_access_denied.py::test_tc_e2e_008_dashboard_stays_hidden_when_login_rejected` |
| TC-E2E-009 | `tests/ui/test_confirmation_e2e.py::test_tc_e2e_009_payment_waits_for_blockchain_confirmation` |
| TC-E2E-010 | `tests/ui/test_confirmation_e2e.py::test_tc_e2e_010_check_refund_status_sends_no_new_transaction` |

## 14. Sequence Diagram Coverage

Each step of the two sequence diagrams is covered by at least one test case.

### 14.1 Customer Payment Sequence

Diagram: `docs/diagrams/customer-payment-sequence.png`

| Steps | Sequence stage | Test cases |
|---|---|---|
| 1–3 | Connect MetaMask, receive wallet address | TC-E2E-001, TC-E2E-002 |
| 4–7 | Request wallet challenge (`POST /api/wallet/challenge`), store nonce | TC-CW-001, TC-CW-002, TC-CW-003 |
| 8–13 | Sign nonce, verify signature (`POST /api/wallet/verify`), receive Customer JWT | TC-CW-004 … TC-CW-012, TC-E2E-002 |
| 14–17 | Create payment (`POST /api/payments/customer`, `Idempotency-Key`) | TC-CP-001 … TC-CP-011, TC-CP-020, TC-CP-022, TC-E2E-003 |
| 18–21 | Prepare transaction (`POST /api/blockchain/prepare-payment/{id}`) | TC-CP-012, TC-CP-013, TC-CP-014, TC-BC-003, TC-BC-004, TC-BC-011 |
| 22–27 | Approve and send transaction in MetaMask, receive hash | TC-E2E-003 (mocked wallet); manual Sepolia test |
| 28–33 | Submit hash (`POST /api/blockchain/save-transaction`), verify on Sepolia, save status | TC-CP-015 … TC-CP-017, TC-CP-023 … TC-CP-033, TC-BC-006, TC-BC-007, TC-BC-009 … TC-BC-016, TC-E2E-009 |
| 34–35 | Show payment confirmation | TC-E2E-003 |

### 14.2 Merchant Refund Sequence

Diagram: `docs/diagrams/merchant-refund-sequence.png`

| Steps | Sequence stage | Test cases |
|---|---|---|
| 1–4 | Open dashboard, connect merchant wallet | TC-E2E-004, TC-E2E-008 |
| 5–8 | Request merchant challenge, store nonce | TC-MA-001, TC-MA-002, TC-MA-007, TC-MA-008 |
| 9–13 | Sign nonce, verify signature, merchant role and configured wallet, receive Merchant JWT | TC-MA-003, TC-MA-004, TC-MA-006, TC-MA-007, TC-E2E-008 |
| 14–18 | Load payments (`GET /api/payments/merchant`), display dashboard | TC-MA-005, TC-MD-001 … TC-MD-007, TC-E2E-004, TC-E2E-005 |
| 19–23 | Choose Refund, validate refundable payment, prepare refund transaction | TC-MR-001 … TC-MR-006, TC-MR-016, TC-MR-017, TC-MR-020, TC-BC-005 |
| 24–29 | Approve and send refund in MetaMask, receive hash | TC-E2E-006 (mocked wallet); manual Sepolia test |
| 30–35 | Submit refund hash, verify sender, recipient, amount and receipt, update statuses | TC-MR-007 … TC-MR-015, TC-MR-017 … TC-MR-021, TC-BC-008, TC-BC-009, TC-E2E-010 |
| 36–37 | Show refund confirmation and refreshed dashboard | TC-E2E-006, TC-E2E-007 |

### 14.3 Confirmation after the sequence diagrams

In the diagrams, steps 29–33 (payment) and 31–35 (refund) are drawn as one request. Since version 1.2 the backend answers the hash submission immediately and confirms the transaction when it is mined:

1. `POST .../save-transaction` saves the hash and returns `pending_confirmation` (or `confirmed` if already mined).
2. The web app polls `GET /api/blockchain/payment-status/{payment_id}` or `GET /api/refunds/{payment_id}/status` every 3 seconds.
3. A background check confirms pending transactions even if the browser was closed.

Test cases: TC-CP-023 … TC-CP-032, TC-MR-017 … TC-MR-021, TC-E2E-009, TC-E2E-010.
