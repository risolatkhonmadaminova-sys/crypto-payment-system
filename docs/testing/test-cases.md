# Test Cases — Crypto Payment System

## 1. Document Information

**Project:** Crypto Payment System  
**Document:** Test Cases  
**Version:** 1.1\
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
| TC-CP-016 | Submit a valid payment transaction hash | Blockchain transaction is independently verified and payment status is updated | Covered |
| TC-CP-017 | Attempt to set a payment to `confirmed` (or `pending_confirmation` / `refunded`) manually through `PATCH /api/payments/{id}/status` | Request is rejected; a payment becomes `confirmed` only after blockchain verification (regression test for DEF-001) | Covered |
| TC-CP-018 | Cancel a payment that is awaiting customer approval | Payment status becomes `failed` | Covered |
| TC-CP-019 | Change the status of a `confirmed` or `refunded` payment | Change is rejected; final statuses cannot be changed (regression test for DEF-002) | Covered |
| TC-CP-020 | Create payment without an API key | HTTP 401 response | Covered |
| TC-CP-021 | Retrieve the payment list and a single payment using an API key | Payment data is returned | Covered |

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
| TC-MR-007 | Submit a valid refund transaction hash | Transaction is verified and refund becomes confirmed | Covered |
| TC-MR-008 | Submit an invalid transaction hash format | HTTP 422 response | Covered |
| TC-MR-009 | Submit a transaction hash for a nonexistent refund | HTTP 400 response | Covered |
| TC-MR-010 | Submit a refund transaction with an incorrect sender | Transaction verification fails | Covered |
| TC-MR-011 | Submit a refund transaction with an incorrect recipient | Transaction verification fails | Covered |
| TC-MR-012 | Submit a refund transaction with an incorrect amount | Transaction verification fails | Covered |
| TC-MR-013 | Submit a transaction with a failed blockchain receipt | Refund is not confirmed | Covered |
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
| TC-BC-010 | Verify a transaction with incorrect recipient or amount | Verification fails | Covered |
| TC-BC-011 | Blockchain provider is unavailable | Service returns an appropriate error response | Covered |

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
| Expected Result | "Payment confirmed successfully!" is displayed, the amount field is cleared, and the API calls happen in the order of the sequence diagram with correct headers and body. |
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

The matrix links every test case to the automated test that implements it. Test functions added in version 1.1 contain the test case ID in their name (for example `test_tc_cp_012_...`), and every Selenium test has the test case ID in its docstring.

| Test Case | Automated test(s) |
|---|---|
| TC-CW-001 | `tests/test_wallet_api.py::test_create_wallet_challenge_success` |
| TC-CW-002 | `tests/test_wallet_api.py::test_create_wallet_challenge_invalid_address`<br>`tests/test_wallet_api.py::test_create_wallet_challenge_value_error` |
| TC-CW-003 | `tests/test_wallet_api.py::test_tc_cw_003_challenge_customer_not_found` |
| TC-CW-004 | `tests/test_wallet_api.py::test_verify_wallet_success` |
| TC-CW-005 | `tests/test_wallet_api.py::test_verify_wallet_challenge_not_found` |
| TC-CW-006 | `tests/test_wallet_api.py::test_verify_wallet_challenge_already_used` |
| TC-CW-007 | `tests/test_wallet_api.py::test_verify_wallet_challenge_expired` |
| TC-CW-008 | `tests/test_wallet_api.py::test_verify_wallet_invalid_signature` |
| TC-CW-009 | `tests/test_wallet_api.py::test_verify_wallet_already_linked` |
| TC-CW-010 | `tests/test_wallet_api.py::test_verify_wallet_invalid_customer_id`<br>`tests/test_wallet_api.py::test_verify_wallet_invalid_signature_format`<br>`tests/test_wallet_api.py::test_verify_wallet_customer_not_found` |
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
| TC-CP-017 | `tests/test_payment_api.py::test_update_payment_status_rejects_manual_confirmation`<br>`tests/test_payment_service.py::test_payment_cannot_be_confirmed_manually`<br>`tests/test_payment_service.py::test_payment_status_awaiting_to_pending_rejected` |
| TC-CP-018 | `tests/test_payment_api.py::test_update_payment_status_success`<br>`tests/test_payment_service.py::test_payment_status_awaiting_to_failed` |
| TC-CP-019 | `tests/test_payment_service.py::test_payment_status_confirmed_cannot_change`<br>`tests/test_payment_service.py::test_payment_status_refunded_cannot_change` |
| TC-CP-020 | `tests/test_payment_api.py::test_missing_api_key` |
| TC-CP-021 | `tests/test_payment_api.py::test_get_all_payments`<br>`tests/test_payment_api.py::test_get_payment_success` |
| TC-MA-001 | `tests/test_merchant_auth_service.py::test_create_merchant_challenge_success` |
| TC-MA-002 | `tests/test_merchant_auth_service.py::test_create_merchant_challenge_invalid_address` |
| TC-MA-003 | `tests/test_merchant_auth_service.py::test_verify_merchant_signature_success` |
| TC-MA-004 | `tests/test_merchant_auth_service.py::test_verify_merchant_challenge_not_found`<br>`tests/test_merchant_auth_service.py::test_verify_invalid_signature_rejected`<br>`tests/test_merchant_auth_service.py::test_verify_used_challenge_rejected`<br>`tests/test_merchant_auth_service.py::test_verify_expired_challenge_rejected`<br>`tests/test_merchant_auth_service.py::test_verify_customer_challenge_rejected` |
| TC-MA-005 | `tests/test_payment_api.py::test_merchant_payments_requires_merchant_auth` |
| TC-MA-006 | `tests/test_merchant_token.py::test_tc_ma_006_valid_merchant_token_accepted`<br>`tests/test_merchant_token.py::test_tc_ma_006_expired_merchant_token_rejected`<br>`tests/test_merchant_token.py::test_tc_ma_006_token_with_wrong_secret_rejected`<br>`tests/test_merchant_token.py::test_tc_ma_006_customer_token_rejected`<br>`tests/test_merchant_token.py::test_tc_ma_006_token_for_other_wallet_rejected`<br>`tests/test_merchant_token.py::test_tc_ma_006_malformed_token_rejected` |
| TC-MA-007 | `tests/test_merchant_auth_service.py::test_create_merchant_challenge_unauthorized_wallet`<br>`tests/test_merchant_auth_service.py::test_verify_challenge_with_wrong_wallet_rejected`<br>`tests/test_merchant_auth_service.py::test_verify_signature_from_another_wallet_rejected` |
| TC-MD-001 | `tests/test_payment_api.py::test_merchant_get_payments_success`<br>`tests/ui/test_merchant_dashboard.py::test_merchant_login_and_dashboard_display` |
| TC-MD-002 | `tests/test_payment_service.py::test_merchant_payments_empty_result` |
| TC-MD-003 | `tests/test_payment_api.py::test_merchant_payments_search_and_pagination`<br>`tests/ui/test_merchant_dashboard.py::test_merchant_dashboard_search` |
| TC-MD-004 | `tests/test_payment_api.py::test_merchant_payments_search_and_pagination`<br>`tests/ui/test_merchant_dashboard.py::test_merchant_dashboard_pagination` |
| TC-MD-005 | `tests/test_payment_service.py::test_merchant_payment_can_be_refunded`<br>`tests/ui/test_merchant_dashboard.py::test_merchant_payment_statuses_and_refund_actions` |
| TC-MD-006 | `tests/test_payment_service.py::test_merchant_payment_can_continue_pending_refund`<br>`tests/ui/test_merchant_dashboard.py::test_merchant_payment_statuses_and_refund_actions` |
| TC-MD-007 | `tests/test_payment_api.py::test_merchant_payments_requires_merchant_auth` |
| TC-MR-001 | `tests/test_refund_api.py::test_create_refund_success`<br>`tests/test_refund_service.py::test_create_refund_success` |
| TC-MR-002 | `tests/test_refund_api.py::test_create_refund_payment_not_found`<br>`tests/test_refund_service.py::test_create_refund_payment_not_found` |
| TC-MR-003 | `tests/test_refund_service.py::test_create_refund_only_confirmed_payment` |
| TC-MR-004 | `tests/test_refund_service.py::test_create_refund_already_exists` |
| TC-MR-005 | `tests/test_refund_api.py::test_prepare_refund_success`<br>`tests/test_refund_service.py::test_prepare_refund_success` |
| TC-MR-006 | `tests/test_refund_api.py::test_prepare_refund_not_found`<br>`tests/test_refund_service.py::test_prepare_refund_not_found` |
| TC-MR-007 | `tests/test_refund_api.py::test_save_refund_transaction_success` |
| TC-MR-008 | `tests/test_refund_api.py::test_save_refund_transaction_invalid_hash` |
| TC-MR-009 | `tests/test_refund_api.py::test_save_refund_transaction_not_found`<br>`tests/test_refund_service.py::test_save_refund_not_found`<br>`tests/test_refund_service.py::test_save_refund_payment_not_found` |
| TC-MR-010 | `tests/test_blockchain_service.py::test_tc_mr_010_refund_wrong_sender` |
| TC-MR-011 | `tests/test_blockchain_service.py::test_tc_mr_011_refund_wrong_recipient` |
| TC-MR-012 | `tests/test_blockchain_service.py::test_tc_mr_012_refund_wrong_amount` |
| TC-MR-013 | `tests/test_refund_service.py::test_save_refund_verification_failure`<br>`tests/test_blockchain_service.py::test_verify_refund_transaction_failed` |
| TC-MR-014 | `tests/test_refund_service.py::test_prepare_refund_not_pending`<br>`tests/test_refund_service.py::test_save_refund_not_pending` |
| TC-MR-015 | `tests/test_refund_service.py::test_save_refund_transaction_success` |
| TC-MR-016 | `tests/test_refund_api.py::test_create_refund_without_merchant_token` |
| TC-BC-001 | `tests/test_blockchain_service.py::test_get_wallet_balance_success` |
| TC-BC-002 | `tests/test_blockchain_service.py::test_get_wallet_balance_invalid_address` |
| TC-BC-003 | `tests/test_blockchain_service.py::test_prepare_payment_transaction_success` |
| TC-BC-004 | `tests/test_blockchain_service.py::test_prepare_payment_insufficient_balance` |
| TC-BC-005 | `tests/test_blockchain_service.py::test_prepare_refund_transaction_success` |
| TC-BC-006 | `tests/test_blockchain_service.py::test_verify_blockchain_transaction_success` |
| TC-BC-007 | `tests/test_blockchain_service.py::test_verify_blockchain_transaction_wrong_sender` |
| TC-BC-008 | `tests/test_blockchain_service.py::test_verify_refund_transaction_success` |
| TC-BC-009 | `tests/test_blockchain_service.py::test_verify_refund_transaction_failed` |
| TC-BC-010 | `tests/test_blockchain_service.py::test_tc_bc_010_verify_payment_wrong_recipient`<br>`tests/test_blockchain_service.py::test_tc_bc_010_verify_payment_wrong_amount` |
| TC-BC-011 | `tests/test_blockchain_api.py::test_tc_bc_011_blockchain_provider_unavailable`<br>`tests/test_blockchain_api.py::test_tc_bc_011_prepare_payment_provider_unavailable` |
| TC-E2E-001 | `tests/ui/test_frontend.py::test_frontend_loads`<br>`tests/ui/test_frontend.py::test_customer_payment_controls_initial_state` |
| TC-E2E-002 | `tests/ui/test_customer_payment_e2e.py::test_customer_payment_complete_flow`<br>`tests/ui/test_frontend.py::test_customer_connect_without_metamask` |
| TC-E2E-003 | `tests/ui/test_customer_payment_e2e.py::test_customer_payment_complete_flow` |
| TC-E2E-004 | `tests/ui/test_merchant_dashboard.py::test_merchant_login_and_dashboard_display` |
| TC-E2E-005 | `tests/ui/test_merchant_dashboard.py::test_merchant_dashboard_search`<br>`tests/ui/test_merchant_dashboard.py::test_merchant_payment_statuses_and_refund_actions`<br>`tests/ui/test_merchant_dashboard.py::test_merchant_dashboard_pagination` |
| TC-E2E-006 | `tests/ui/test_merchant_refund_e2e.py::test_merchant_refund_complete_flow` |
| TC-E2E-007 | `tests/ui/test_merchant_refund_e2e.py::test_merchant_refund_complete_flow` |
| TC-E2E-008 | `tests/ui/test_frontend.py::test_merchant_dashboard_is_hidden_initially`<br>`tests/ui/test_frontend.py::test_merchant_login_without_metamask`<br>`tests/ui/test_merchant_access_denied.py::test_tc_e2e_008_dashboard_stays_hidden_when_login_rejected` |

## 14. Sequence Diagram Coverage

Each step of the two sequence diagrams is covered by at least one test case.

### 14.1 Customer Payment Sequence

Diagram: `docs/diagrams/customer-payment-sequence.png`

| Steps | Sequence stage | Test cases |
|---|---|---|
| 1–3 | Connect MetaMask, receive wallet address | TC-E2E-001, TC-E2E-002 |
| 4–7 | Request wallet challenge (`POST /api/wallet/challenge`), store nonce | TC-CW-001, TC-CW-002, TC-CW-003 |
| 8–13 | Sign nonce, verify signature (`POST /api/wallet/verify`), receive Customer JWT | TC-CW-004 … TC-CW-010, TC-E2E-002 |
| 14–17 | Create payment (`POST /api/payments/customer`, `Idempotency-Key`) | TC-CP-001 … TC-CP-011, TC-CP-020, TC-E2E-003 |
| 18–21 | Prepare transaction (`POST /api/blockchain/prepare-payment/{id}`) | TC-CP-012, TC-CP-013, TC-CP-014, TC-BC-003, TC-BC-004, TC-BC-011 |
| 22–27 | Approve and send transaction in MetaMask, receive hash | TC-E2E-003 (mocked wallet); manual Sepolia test |
| 28–33 | Submit hash (`POST /api/blockchain/save-transaction`), verify on Sepolia, save status | TC-CP-015, TC-CP-016, TC-CP-017, TC-BC-006, TC-BC-007, TC-BC-010 |
| 34–35 | Show payment confirmation | TC-E2E-003 |

### 14.2 Merchant Refund Sequence

Diagram: `docs/diagrams/merchant-refund-sequence.png`

| Steps | Sequence stage | Test cases |
|---|---|---|
| 1–4 | Open dashboard, connect merchant wallet | TC-E2E-004, TC-E2E-008 |
| 5–8 | Request merchant challenge, store nonce | TC-MA-001, TC-MA-002, TC-MA-007 |
| 9–13 | Sign nonce, verify signature, merchant role and configured wallet, receive Merchant JWT | TC-MA-003, TC-MA-004, TC-MA-006, TC-MA-007, TC-E2E-008 |
| 14–18 | Load payments (`GET /api/payments/merchant`), display dashboard | TC-MA-005, TC-MD-001 … TC-MD-007, TC-E2E-004, TC-E2E-005 |
| 19–23 | Choose Refund, validate refundable payment, prepare refund transaction | TC-MR-001 … TC-MR-006, TC-MR-016, TC-BC-005 |
| 24–29 | Approve and send refund in MetaMask, receive hash | TC-E2E-006 (mocked wallet); manual Sepolia test |
| 30–35 | Submit refund hash, verify sender, recipient, amount and receipt, update statuses | TC-MR-007 … TC-MR-015, TC-BC-008, TC-BC-009 |
| 36–37 | Show refund confirmation and refreshed dashboard | TC-E2E-006, TC-E2E-007 |
