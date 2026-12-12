from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.modules.health.router import router as health_router


def create_app() -> FastAPI:
    app = FastAPI(title="Phần mềm báo cáo", version="0.1.0", debug=False)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=get_settings().cors_origins,
        allow_credentials=False,
        allow_methods=["GET"],
        allow_headers=["Accept"],
    )
    app.include_router(health_router)
    return app


app = create_app()
