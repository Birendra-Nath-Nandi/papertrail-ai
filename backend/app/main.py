from __future__ import annotations

import logging
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import __version__
from app.api.routes import answers, auth, collections, documents, insights, meta, search
from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.logging import configure_logging
from app.db.session import dispose_engine
from app.llm.client import get_llm_client

logger = logging.getLogger(__name__)


def _warm_llm() -> None:
    """Open the gateway route before the first reader asks a question.

    Free gateways queue a cold model for tens of seconds. A four-token request
    on startup moves that wait off the first answer.
    """
    try:
        get_llm_client().chat(
            [{"role": "user", "content": "Reply with OK."}],
            max_tokens=4,
            temperature=0.0,
        )
        logger.info("LLM warmup complete")
    except Exception:  # noqa: BLE001 - warmup must never block startup
        logger.info("LLM warmup skipped (model unavailable)")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    configure_logging()
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    if settings.is_production and settings.secret_key.startswith("dev-only"):
        raise RuntimeError("Set a strong SECRET_KEY before running in production.")
    logger.info("Starting %s in %s mode", settings.app_name, settings.app_env)
    if settings.llm_ready:
        threading.Thread(target=_warm_llm, name="llm-warmup", daemon=True).start()
    yield
    dispose_engine()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        description=(
            "Upload research PDFs, generate study guides, ask grounded questions "
            "with page-level citations, and search your private workspace."
        ),
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.message, "code": exc.code},
        )

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("X-Frame-Options", "DENY")
        if request.url.path.startswith(settings.api_v1_prefix):
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    prefix = settings.api_v1_prefix
    app.include_router(auth.router, prefix=prefix)
    app.include_router(documents.router, prefix=prefix)
    app.include_router(collections.router, prefix=prefix)
    app.include_router(search.router, prefix=prefix)
    app.include_router(answers.router, prefix=prefix)
    app.include_router(insights.router, prefix=prefix)
    app.include_router(meta.router, prefix=prefix)

    @app.get("/", tags=["meta"])
    def root() -> dict[str, str]:
        return {
            "name": settings.app_name,
            "version": __version__,
            "docs": "/docs",
            "api": prefix,
        }

    return app


app = create_app()
