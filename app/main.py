import asyncio
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from sqlalchemy import text

from app.core.logging_config import setup_logging

setup_logging()

from app.api.payments import router as payments_router  # noqa: E402
from app.api.customers import router as customers_router  # noqa: E402
from app.api.blockchain import router as blockchain_router  # noqa: E402
from app.api.wallet import router as wallet_router  # noqa: E402
from app.api.refunds import router as refunds_router  # noqa: E402
from app.api.merchant_auth import router as merchant_auth_router  # noqa: E402
from app.db.database import engine  # noqa: E402
from app.security.rate_limiter import limiter  # noqa: E402
from app.services import reconciler  # noqa: E402


logger = logging.getLogger("app")

FRONTEND_INDEX = (
    Path(__file__).resolve().parents[1] / "frontend" / "index.html"
)

# Allowed browser origins, comma separated.
# Not needed when the frontend is served by this backend (same origin).
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5500,http://127.0.0.1:5500"
    ).split(",")
    if origin.strip()
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    task = None

    if reconciler.RECONCILER_INTERVAL_SECONDS > 0:
        task = asyncio.create_task(
            reconciler.reconcile_forever(
                reconciler.RECONCILER_INTERVAL_SECONDS
            )
        )
        logger.info(
            "Background transaction check started: every %s s",
            reconciler.RECONCILER_INTERVAL_SECONDS
        )

    yield

    if task is not None:
        task.cancel()


app = FastAPI(
    title="Crypto Payment System",
    description="Backend API for cryptocurrency payments",
    version="1.1.0",
    lifespan=lifespan
)


@app.exception_handler(Exception)
async def global_exception_handler(
    request: Request,
    exc: Exception
):
    logger.exception(
        "Unhandled application error: method=%s path=%s",
        request.method,
        request.url.path
    )

    return JSONResponse(
        status_code=500,
        content={
            "detail": "Internal server error"
        }
    )


logger.info("Crypto Payment System application initialized")

app.state.limiter = limiter

app.add_exception_handler(
    RateLimitExceeded,
    _rate_limit_exceeded_handler
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-API-Key"],
)


app.include_router(payments_router)
app.include_router(customers_router)
app.include_router(blockchain_router)
app.include_router(wallet_router)
app.include_router(refunds_router)
app.include_router(merchant_auth_router)


@app.get("/", include_in_schema=False)
def home():
    # Serve the web application from the same origin as the API.
    if FRONTEND_INDEX.exists():
        return FileResponse(FRONTEND_INDEX)

    return {
        "message": "Welcome to Crypto Payment System",
        "status": "running"
    }


@app.get("/health")
def health_check():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        database = "ok"
    except Exception:
        logger.exception("Health check: database is not reachable")
        database = "unavailable"

    status_code = 200 if database == "ok" else 503

    return JSONResponse(
        status_code=status_code,
        content={
            "status": "healthy" if database == "ok" else "unhealthy",
            "database": database
        }
    )
