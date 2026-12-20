# Test Strategy
## Crypto Payment System

**Version:** 1.1\
**Date:** December 20, 2026\
**Project:** Crypto Payment System  
**Testing Stage:** Completed — Pre-deployment

---

## 1. Purpose

The purpose of this Test Strategy is to define the overall testing approach for the Crypto Payment System.

Testing will verify that the system correctly processes customer payments and merchant refunds, securely handles wallet authentication, communicates with the Ethereum Sepolia test network, and maintains consistent payment records in the database.

The strategy is based on the implemented system functionality and the following sequence diagrams:

- Customer Payment Sequence Diagram: `docs/diagrams/customer-payment-sequence.png` ([Lucidchart](https://lucid.app/lucidchart/4bb86383-abc7-4015-8f09-013091169b93/edit))
- Merchant Refund Sequence Diagram: `docs/diagrams/merchant-refund-sequence.png` ([Lucidchart](https://lucid.app/lucidchart/bd508b1a-b7f8-4e81-b9ea-0db9448cc2a2/edit))

The mapping of every sequence step to its test cases is in `test-cases.md`, section 14.

## 2. Testing Objectives

The main testing objectives are:

1. Verify customer wallet authentication using MetaMask and digital signatures.
2. Verify automatic payment creation and idempotency protection.
3. Ensure that payment transactions are correctly prepared, submitted, and verified.
4. Verify merchant authentication and role-based access control.
5. Ensure that merchants can retrieve payment records and initiate refunds.
6. Verify refund transaction processing and blockchain confirmation.
7. Ensure that payment and refund statuses are correctly persisted in PostgreSQL.
8. Identify security vulnerabilities, validation errors, and integration problems.
9. Verify that the frontend provides the expected user experience.

## 3. Scope of Testing

### 3.1 In Scope

**Customer Payment**
- MetaMask wallet connection.
- Wallet challenge generation.
- Digital signature verification.
- Customer JWT authentication.
- Automatic payment creation.
- Idempotency-key validation.
- Payment transaction preparation.
- MetaMask transaction submission.
- Transaction hash submission.
- Independent blockchain transaction verification.
- Payment status updates in the database.

**Merchant Refund**
- Merchant wallet authentication.
- Merchant JWT validation.
- Merchant authorization.
- Retrieving payment records.
- Dashboard statistics and payment information.
- Refund preparation.
- Refund transaction submission.
- Blockchain refund verification.
- Refund status updates in the database.

**Backend and Database**
- API endpoint validation.
- Request and response validation.
- Authentication and authorization.
- Database persistence.
- Error handling.
- Duplicate request handling.
- Payment and refund status consistency.

**Frontend**
- Customer payment interface.
- Merchant dashboard.
- Wallet connection interface.
- Payment and refund status messages.
- Form validation.
- UI responsiveness and usability.

### 3.2 Out of Scope

The following activities are excluded from this testing stage:

- Testing transactions on the Ethereum Mainnet.
- Testing real financial transactions using actual funds.
- Production-scale load and stress testing.
- Testing MetaMask internal functionality.
- Testing the availability and performance of external blockchain infrastructure beyond the application's integration requirements.

## 4. Testing Levels and Types

| Testing Type | Purpose | Tool / Approach |
|---|---|---|
| Unit Testing | Verify individual functions and business logic | Pytest |
| Integration Testing | Verify communication between application components | Pytest, FastAPI TestClient |
| API Testing | Verify API requests, responses, validation, and authorization | Pytest, FastAPI TestClient |
| Database Testing | Verify database operations and data consistency | PostgreSQL, SQLAlchemy, Pytest |
| Security Testing | Verify authentication, authorization, signatures, and access restrictions | Pytest |
| UI Testing | Verify frontend elements and user interactions | Selenium |
| End-to-End Testing | Verify complete customer payment and merchant refund journeys | Selenium and manual integration testing |
| Regression Testing | Ensure existing functionality remains correct after changes | Pytest, Selenium |

## 5. Test Environment

Testing was performed in a local development environment.

| Component | Environment |
|---|---|
| Operating System | macOS |
| Backend | Python 3.11, FastAPI |
| Frontend | HTML, CSS, JavaScript |
| Database | PostgreSQL |
| Blockchain | Ethereum Sepolia Testnet |
| Wallet | MetaMask |
| API Documentation | Swagger UI / OpenAPI |
| Backend Testing | Pytest |
| Browser Automation | Selenium |
| Browser | Google Chrome |
| Version Control | Git |

### 5.1 Test Configuration

The following configuration is required:

- Backend application running locally.
- PostgreSQL test database available.
- Required environment variables configured.
- Frontend accessible through a local web server.
- MetaMask installed and configured with a dedicated test wallet.
- Sepolia test ETH available for blockchain integration tests.
- A valid Sepolia RPC provider configured.

Sensitive credentials, private keys, API keys, and database URLs must be stored in environment variables and must not be committed to the repository.

## 6. Testing Approach

Testing was performed in the following order.

### Phase 1 — Backend Regression Testing

The backend automated test suite was executed to verify the implemented functionality.

Main focus:
- Authentication and authorization.
- Payment services.
- Refund services.
- API validation.
- Database operations.
- Security-related functionality.

### Phase 2 — Test Case Preparation

Detailed test cases were prepared based on the two sequence diagrams.

Each test case will include:
- Test Case ID.
- Test Scenario.
- Preconditions.
- Test Steps.
- Test Data.
- Expected Result.
- Actual Result.
- Status (Pass / Fail).

### Phase 3 — UI Automation

Selenium tests were implemented to verify important frontend interactions.

Main scenarios:
- Customer payment interface.
- Wallet connection interface.
- Payment status display.
- Merchant login interface.
- Merchant dashboard.
- Payment listing.
- Refund interface.
- Success and error messages.

### Phase 4 — Integration and End-to-End Testing

The customer payment and merchant refund workflows were verified.

**Customer Payment Workflow:**

Wallet Connection → Authentication → Payment Creation → Transaction Preparation → MetaMask Confirmation → Blockchain Verification → Payment Confirmation.

**Merchant Refund Workflow:**

Merchant Authentication → Dashboard Access → Payment Selection → Refund Preparation → MetaMask Confirmation → Blockchain Verification → Refund Confirmation.

Selenium E2E tests use mocked MetaMask and API responses. Real customer payment and merchant refund transactions were separately verified manually on Sepolia.

### Phase 5 — Final Regression Testing

The complete automated test suite was executed after implementation and fixes.

Verify that frontend, backend, database, and blockchain integration continue to work together.

## 7. Testing Tools

| Tool | Purpose |
|---|---|
| Pytest | Backend automated testing |
| FastAPI TestClient | API integration testing |
| Selenium | Browser automation |
| PostgreSQL | Test database |
| SQLAlchemy | Database interaction |
| MetaMask | Wallet authentication and transaction confirmation |
| Sepolia | Blockchain integration testing |
| Swagger UI | API inspection and manual verification |
| Git | Version control |

## 8. Entry Criteria

Testing can begin when:

1. The main customer payment workflow is implemented.
2. The merchant refund workflow is implemented.
3. The frontend and backend are integrated.
4. The PostgreSQL database is accessible.
5. The local application starts successfully.
6. Required test configuration and environment variables are available.
7. The test wallet is configured when blockchain integration testing is required.

## 9. Exit Criteria

Testing completion was evaluated using the following criteria:

1. All critical test cases pass.
2. No unresolved critical defects remain. Open high-severity defects are recorded in the defect log with a fix planned before production deployment.
3. Backend automated tests pass.
4. Selenium UI tests pass.
5. Payment and refund workflows have been successfully verified.
6. Database records and transaction statuses are consistent.
7. Regression testing is completed.
8. Test results and discovered defects are documented.

## 10. Risks and Mitigation

| Risk | Mitigation |
|---|---|
| Sepolia network instability | Use controlled test conditions and repeat integration checks when necessary. |
| Insufficient Sepolia test ETH | Maintain a dedicated test wallet with sufficient test ETH. |
| RPC provider failure | Verify RPC configuration and distinguish provider errors from application defects. |
| MetaMask popup automation issues | Use a dedicated browser profile and separate automated UI tests from real wallet integration tests. |
| Duplicate payment requests | Test idempotency behavior with repeated requests. |
| Database test data conflicts | Use an isolated test database and controlled test data. |
| External service delays | Use mocks for deterministic backend tests and real services for integration verification. |

## 11. Test Deliverables

The following testing artifacts will be prepared:

| # | Deliverable | Location |
|---|---|---|
| 1 | Test Strategy document | `docs/testing/test-strategy.md` |
| 2 | Customer Payment Test Cases | `docs/testing/test-cases.md`, sections 3–4 and 9.1 |
| 3 | Merchant Refund Test Cases | `docs/testing/test-cases.md`, sections 5–7 and 9.1 |
| 4 | Selenium automated test scripts | `tests/ui/` |
| 5 | Backend automated tests | `tests/` |
| 6 | Traceability matrix | `docs/testing/test-cases.md`, section 13 |
| 7 | Defect and issue log | `docs/testing/defect-log.md` |
| 8 | Final Test Report with backend, UI and integration results | `docs/testing/test-report.md` |

## 12. Approval Criteria

The pre-deployment testing stage has been completed. All 80 test cases are covered by automated tests, the full regression suite passed, and the customer payment and merchant refund workflows were manually verified on Sepolia. The critical defect found during testing (DEF-001) is fixed. Open high and medium defects are documented in `defect-log.md` and must be fixed before production deployment, which remains a separate next stage.

## Appendix A. Test Execution Results

**Latest execution:** December 20, 2026. Full results are in `docs/testing/test-report.md`.

| Metric | Result |
|---|---:|
| Test cases | 80 (all covered) |
| Total automated tests | 130 |
| Backend tests (Pytest) | 117 |
| UI / E2E tests (Selenium) | 13 |
| Defects found / fixed / open | 11 / 2 / 9 |

**Previous execution (December 1, 2026):** 89 tests passed, 1 warning.

**Automation limitation:** Selenium uses mocked wallet and API responses for deterministic browser testing. It does not send real blockchain transactions. Real transaction processing was verified separately through manual Sepolia testing.
