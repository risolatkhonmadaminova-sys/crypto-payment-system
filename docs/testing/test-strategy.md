# Test Strategy
## Crypto Payment System

**Version:** 1.0  
**Project:** Crypto Payment System  
**Testing Stage:** Completed — Pre-deployment

---

## 1. Purpose

The purpose of this Test Strategy is to define the overall testing approach for the Crypto Payment System.

Testing will verify that the system correctly processes customer payments and merchant refunds, securely handles wallet authentication, communicates with the Ethereum Sepolia test network, and maintains consistent payment records in the database.

The strategy is based on the implemented system functionality and the following sequence diagrams:

- Customer Payment Sequence Diagram
- Merchant Refund Sequence Diagram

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
2. No unresolved critical or high-severity defects remain.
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

1. Test Strategy document.
2. Customer Payment Test Cases.
3. Merchant Refund Test Cases.
4. Selenium automated test scripts.
5. Backend automated test results.
6. UI and integration test results.
7. Defect and issue log.
8. Final Test Report.

## 12. Approval Criteria

The pre-deployment testing stage has been completed. The full automated regression suite passed, and the customer payment and merchant refund workflows were manually verified on Sepolia. Deployment remains a separate next stage and has not yet been performed.

## Appendix A. Test Execution Results

**Execution date:** December 1, 2026

| Metric | Result |
|---|---:|
| Total automated tests | 89 |
| Passed | 89 |
| Failed | 0 |
| Skipped | 0 |
| Warnings | 1 |
| Execution time | 14.54 seconds |

**Additional validation:**

- `python -m compileall -q app` — passed.
- `git diff --check` — passed.
- Selenium UI and E2E tests — passed.
- Customer payment — manually verified on Sepolia.
- Merchant refund — manually verified on Sepolia.

**Automation limitation:** Selenium uses mocked wallet and API responses for deterministic browser testing. It does not send real blockchain transactions. Real transaction processing was verified separately through manual Sepolia testing.

The single test warning was recorded and did not cause test failures.
