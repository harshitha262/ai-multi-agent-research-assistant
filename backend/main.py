"""
FastAPI application entrypoint.

Wires together: CORS, global error handling, request logging middleware,
startup DB initialization, and every API router. Run with:

    uvicorn backend.main:app --reload

or via Docker (see docker/docker-compose.yml).
"""
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from backend.core.config import settings
from backend.core.logging_config import logger
from backend.core.rate_limit import limiter
from backend.database.db import init_db

from backend.api import (
    routes_auth, routes_chat, routes_upload, routes_agents,
    routes_quiz, routes_reports, routes_dashboard, routes_analytics,
    routes_apikeys,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # ---- startup ----
    init_db()
    logger.info(f"{settings.APP_NAME} started | env={settings.ENV} | llm_live={settings.llm_configured}")
    if not settings.llm_configured:
        logger.warning(
            "OPENAI_API_KEY is not set -- agents are running in OFFLINE FALLBACK MODE. "
            "Set OPENAI_API_KEY in your .env for real AI-generated responses."
        )
    yield
    # ---- shutdown ----
    logger.info(f"{settings.APP_NAME} shutting down")


app = FastAPI(
    title=settings.APP_NAME,
    description=(
        "Production-style multi-agent AI platform combining RAG, document intelligence, "
        "code generation/debugging, quiz generation, and automated report writing behind a "
        "single FastAPI backend, orchestrated with LangGraph."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# ----------------------------------------------------------- rate limit ----
app.state.limiter = limiter


@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    logger.warning(f"Rate limit exceeded: {request.url.path} ({exc.detail})")
    return JSONResponse(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        content={"detail": f"Rate limit exceeded: {exc.detail}. Please slow down and try again shortly."},
    )


# ----------------------------------------------------------------- CORS ----
origins = ["*"] if settings.CORS_ORIGINS.strip() == "*" else [o.strip() for o in settings.CORS_ORIGINS.split(",")]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(SlowAPIMiddleware)


# ------------------------------------------------------- request logging ----
@app.middleware("http")
async def log_requests(request: Request, call_next):
    start = time.time()
    response = await call_next(request)
    duration_ms = (time.time() - start) * 1000
    logger.info(f"{request.method} {request.url.path} -> {response.status_code} ({duration_ms:.1f}ms)")
    return response


# -------------------------------------------------------- error handling ----
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    logger.warning(f"Validation error on {request.url.path}: {exc.errors()}")
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": "Validation failed", "errors": exc.errors()},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception(f"Unhandled exception on {request.url.path}")
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "An unexpected error occurred. Check server logs for details."},
    )


# --------------------------------------------------------------- routes ----
@app.get("/", tags=["Health"])
def root():
    return {"status": "ok", "app": settings.APP_NAME, "llm_live": settings.llm_configured}


@app.get("/health", tags=["Health"])
def health():
    return {"status": "healthy"}


# --------------------------------------------------------------- routers ----
app.include_router(routes_auth.router)
app.include_router(routes_chat.router)
app.include_router(routes_upload.router)
app.include_router(routes_agents.router)
app.include_router(routes_quiz.router)
app.include_router(routes_reports.router)
app.include_router(routes_dashboard.router)
app.include_router(routes_analytics.router)
app.include_router(routes_apikeys.router)
