# Crypto Payment System

A cryptocurrency payment backend built with **FastAPI, PostgreSQL, SQLAlchemy and Web3.py**. Customers pay in ETH on the Ethereum Sepolia test network with MetaMask; the merchant sees payments in a dashboard and can refund them.

**Network:** Ethereum Sepolia Testnet\
**Currency:** ETH

This project is intended for educational and testing purposes. It is not a production payment processor for real funds.

## 1. Features

- Customer management.
- Wallet ownership verification with a signed one-time challenge (MetaMask).
- Payments only for wallets verified by signature.
- Idempotent payment creation (`Idempotency-Key`).
- Unsigned transaction preparation; the customer signs in MetaMask (non-custodial: the server never holds private keys).
- Independent transaction verification on Sepolia: sender, recipient, amount, receipt status, network, block confirmations, transaction age.
- Asynchronous confirmation: the server never waits for the blockchain inside a request.
- Merchant login with a wallet signature, merchant dashboard, refunds.
- Payment and refund state machines.
- Protection against race conditions (row locks, unique constraints) and double refunds.
- API key and JWT authentication, rate limiting, logging, database migrations.
- 179 automated tests (Pytest and Selenium).

## 2. Technologies

| Technology | Purpose |
|---|---|
| Python 3.11 | Backend |
| FastAPI | REST API |
| PostgreSQL 16 | Database |
| SQLAlchemy 2, Alembic | ORM, migrations |
| Web3.py | Ethereum Sepolia integration |
| MetaMask | Non-custodial wallet |
| PyJWT, SlowAPI | JWT authentication, rate limiting |
| Pytest, Selenium | Automated testing |
| Docker | Local database, deployment image |

## 3. Architecture

| Layer | Folder | Responsibility |
|---|---|---|
| API | `app/api/` | HTTP endpoints, authentication, request validation |
| Services | `app/services/` | Payment, refund, wallet and customer logic |
| State machines | `app/core/statuses.py` | Allowed payment and refund status changes |
| Blockchain | `app/blockchain/` | Preparing and checking transactions on Sepolia |
| Database | `app/db/`, `migrations/` | Models and Alembic migrations |
| Security | `app/security/` | API key, JWT, rate limiter |
| Frontend | `frontend/index.html` | Customer checkout and merchant dashboard |

### Payment lifecycle

```text
awaiting_customer_approval --(hash submitted)--> pending_confirmation --(verified)--> confirmed --(refund verified)--> refunded
          |                                              |
          | (cancelled by API client)                    | (transaction rejected)
          v                                              v
        failed                               awaiting_customer_approval
```

Refund lifecycle: `pending` → `pending_confirmation` → `confirmed` (a rejected transaction returns the refund to `pending`).

### Payment flow

1. The customer connects MetaMask.
2. The backend creates a one-time challenge; the customer signs it; the backend verifies the signature, marks the wallet as verified and returns a Customer JWT.
3. The customer creates a payment (`Idempotency-Key` prevents duplicates).
4. The backend prepares an unsigned transaction; the customer signs and sends it in MetaMask.
5. The web app submits the transaction hash. The backend saves it and answers immediately (`pending_confirmation`, or `confirmed` if already mined).
6. The web app checks the status every 3 seconds; a background task also checks pending transactions every 20 seconds, so a payment is confirmed even if the browser was closed.
7. The payment becomes `confirmed` only when the transaction is mined and matches the payment.

### Refund flow

1. The merchant logs in by signing a challenge with the configured merchant wallet.
2. The merchant chooses a confirmed payment and creates a refund (one refund per payment).
3. The backend prepares an unsigned refund transaction; the merchant signs it in MetaMask.
4. The refund hash is saved immediately (`pending_confirmation`). From now on the refund can only be checked ("Check Refund Status"), never sent again.
5. When the transaction is verified, the refund becomes `confirmed` and the payment `refunded`.

Sequence diagrams: `docs/diagrams/`.

## 4. Project Structure

```text
crypto-payment-system/
├── app/
│   ├── api/            HTTP endpoints
│   ├── blockchain/     Web3 client and transaction checks
│   ├── core/           Logging, state machines
│   ├── db/             Database models and session
│   ├── schemas/        Request and response models
│   ├── security/       API key, JWT, rate limiter
│   ├── services/       Business logic, background confirmation
│   ├── config.py
│   └── main.py
├── frontend/           Web app (served by the backend at "/")
├── migrations/         Alembic migrations
├── tests/              Pytest tests; tests/ui: Selenium tests
├── docs/
│   ├── diagrams/       Sequence diagrams
│   ├── testing/        Test strategy, test cases, defect log, test report
│   └── deployment.md   Deployment guide
├── .env.example
├── alembic.ini
├── create_tables.py    Creates or upgrades the database schema
├── docker-compose.yml  Local PostgreSQL
├── Dockerfile
├── render.yaml         Render deployment (Blueprint)
└── requirements.txt
```

## 5. Installation and Setup

### Requirements

- Python 3.11
- Docker Desktop
- MetaMask browser extension
- Ethereum Sepolia RPC provider (Infura, Alchemy, ...)

### Steps

```bash
git clone https://github.com/risolatkhonmadaminova-sys/crypto-payment-system.git
cd crypto-payment-system

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env        # then fill in your values

docker compose up -d        # PostgreSQL on port 5434
python create_tables.py     # create or upgrade the database schema
uvicorn app.main:app --reload
```

The backend runs at `http://127.0.0.1:8000` and also serves the web app there. For frontend development you can serve `frontend/` on port 5500 instead (`python3 -m http.server 5500` in that folder).

`create_tables.py` runs the Alembic migrations. It creates a new database, or upgrades a database created by an earlier version of the project without losing data.

### Environment variables

| Variable | Required | Description |
|---|---|---|
| `SEPOLIA_RPC_URL` | yes | Sepolia RPC endpoint |
| `MERCHANT_WALLET_ADDRESS` | yes | Wallet that receives payments and sends refunds |
| `DATABASE_URL` | yes | PostgreSQL URL (`postgres://` and `postgresql://` are accepted) |
| `API_KEY` | yes | Key for server-to-server endpoints (`X-API-Key` header) |
| `JWT_SECRET_KEY` | yes | Secret for signing JWTs |
| `JWT_ALGORITHM` | no | Default `HS256` |
| `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` | no | Default `15` |
| `CORS_ORIGINS` | no | Allowed browser origins, comma separated. Default: `http://localhost:5500,http://127.0.0.1:5500` |
| `MIN_CONFIRMATIONS` | no | Blocks required to confirm a transaction. Default `1` |
| `RECONCILER_INTERVAL_SECONDS` | no | Background check interval. Default `20`; `0` disables it |
| `SQL_ECHO` | no | `true` logs every SQL statement. Default `false` |

Never publish `.env` or share private keys, seed phrases, API keys or RPC credentials.

### Demo customer

The web app uses customer ID 1. Create it once with the wallet you will pay from (in Swagger at `/docs`, authorize with `X-API-Key`):

```http
POST /api/customers
{"full_name": "Demo Customer", "email": "demo@example.com", "wallet_address": "0xYOUR_TEST_WALLET"}
```

The wallet is only declared here. It becomes verified when you press **Verify Wallet** in the web app and sign the message.

## 6. API

Interactive documentation: `http://127.0.0.1:8000/docs`.

| Endpoint | Method | Auth | Purpose |
|---|---|---|---|
| `/api/customers` | POST, GET | API key | Create and list customers |
| `/api/customers/{id}` | GET | API key | Customer details |
| `/api/wallet/challenge` | POST | — | Create a wallet challenge |
| `/api/wallet/verify` | POST | — | Verify the signature, get Customer JWT |
| `/api/payments` | POST, GET | API key | Create (server-to-server) and list payments |
| `/api/payments/{payment_id}` | GET | API key | Payment details |
| `/api/payments/{payment_id}/status` | PATCH | API key | Cancel a payment awaiting approval (only `failed` is allowed) |
| `/api/payments/customer` | POST | Customer JWT | Create a payment |
| `/api/blockchain/balance/{wallet}` | GET | — | Wallet balance |
| `/api/blockchain/prepare-payment/{payment_id}` | POST | Customer JWT | Unsigned payment transaction |
| `/api/blockchain/save-transaction` | POST | Customer JWT | Submit the transaction hash |
| `/api/blockchain/payment-status/{payment_id}` | GET | Customer JWT | Check and return the payment status |
| `/api/merchant/auth/challenge` | POST | — | Merchant challenge |
| `/api/merchant/auth/verify` | POST | — | Verify merchant signature, get Merchant JWT |
| `/api/payments/merchant` | GET | Merchant JWT | Dashboard: payments, search, pagination |
| `/api/refunds/` | POST | Merchant JWT | Create a refund |
| `/api/refunds/{payment_id}/prepare` | POST | Merchant JWT | Unsigned refund transaction |
| `/api/refunds/save-transaction` | POST | Merchant JWT | Submit the refund transaction hash |
| `/api/refunds/{payment_id}/status` | GET | Merchant JWT | Check and return the refund status |
| `/health` | GET | — | Service and database health |

## 7. Testing

```bash
python -m pytest tests/ -v
```

- **179 automated tests**: 164 backend tests (Pytest) and 15 Selenium tests (`tests/ui/`, need Google Chrome).
- Database tests use in-memory SQLite by default. Three tests need PostgreSQL (two concurrency tests and the migration test); run them with:

```bash
docker exec -it crypto_payment_db createdb -U crypto_user crypto_test
TEST_DATABASE_URL=postgresql+psycopg://crypto_user:crypto_password@localhost:5434/crypto_test python -m pytest tests/ -v
```

- Blockchain and MetaMask are mocked; no real transactions are sent.

Testing documentation (`docs/testing/`):

| Document | Content |
|---|---|
| `test-strategy.md` | Test strategy: objectives, scope, levels, environment, approach, risks, criteria |
| `test-cases.md` | 109 test cases, detailed E2E specifications, traceability matrix, sequence diagram coverage |
| `defect-log.md` | 14 defects found during testing, all fixed, with regression tests |
| `test-report.md` | Test results |

## 8. Security

- Private keys and seed phrases are never handled by the backend.
- Wallet ownership is proven with signed one-time challenges that expire after 5 minutes.
- Payments are allowed only for verified wallets.
- A payment becomes `confirmed` only after on-chain verification; it cannot be confirmed through the API.
- Each blockchain transaction can be used only once (one payment or one refund).
- One refund per payment; a sent refund cannot be sent again.
- Row locks and unique constraints prevent race conditions.
- Rate limits on authentication and balance endpoints.
- Production deployment requires HTTPS, strong secrets and a dedicated merchant wallet.

## 9. Deployment

See [`docs/deployment.md`](docs/deployment.md). The project is deployed on Render with the `render.yaml` Blueprint (web service from the `Dockerfile` + PostgreSQL). The container runs the migrations and starts the API, which also serves the web app.
