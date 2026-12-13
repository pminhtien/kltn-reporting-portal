import logging
from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.modules.data_mart.router import router as data_mart_router
from app.modules.data_quality.router import router as data_quality_router
from app.modules.etl.router import router as etl_router
from app.modules.etl.errors import EtlError
from app.modules.etl.service import get_etl_service
from app.modules.health.router import router as health_router
from app.modules.reporting.router import router as reporting_router
from app.modules.source_data.errors import register_source_data_exception_handlers
from app.modules.source_data.router import router as source_data_router

logger = logging.getLogger(__name__)


def register_etl_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(EtlError)
    async def handle_etl_error(_: object, exc: EtlError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.http_status,
            content={
                "detail": {
                    "code": exc.code,
                    "message": exc.message,
                }
            },
        )


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    try:
        get_etl_service().reconcile_interrupted()
    except EtlError:
        logger.warning("etl_startup_reconciliation_unavailable")
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="Phần mềm báo cáo",
        version="0.1.0",
        debug=False,
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=get_settings().cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Accept", "Content-Type"],
    )
    app.include_router(etl_router)
    app.include_router(data_mart_router)
    app.include_router(data_quality_router)
    app.include_router(health_router)
    app.include_router(reporting_router)
    app.include_router(source_data_router)
    register_source_data_exception_handlers(app)
    register_etl_exception_handlers(app)

    return app


app = create_app()
