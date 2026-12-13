from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.modules.etl.router import router as etl_router
from app.modules.health.router import router as health_router
from app.modules.reporting.router import router as reporting_router
from app.modules.source_data.errors import register_source_data_exception_handlers
from app.modules.source_data.router import router as source_data_router


def create_app() -> FastAPI:
    app = FastAPI(title="Phần mềm báo cáo", version="0.1.0", debug=False)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=get_settings().cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Accept", "Content-Type"],
    )
    app.include_router(etl_router)
    app.include_router(health_router)
    app.include_router(reporting_router)
    app.include_router(source_data_router)
    register_source_data_exception_handlers(app)
    return app


app = create_app()
