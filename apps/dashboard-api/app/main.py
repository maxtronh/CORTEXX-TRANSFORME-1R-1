from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import health as health_router
from app.api.v1 import overview as overview_router
from app.errors import register_exception_handlers
from app.settings import get_settings


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=settings.version,
        description="CORTEXX dashboard HTTP boundary (M1). Additive; no scientific-core changes; offline.",
        docs_url="/docs",
        openapi_url="/openapi.json",
        redoc_url=None,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET"],
        allow_headers=["Content-Type"],
    )

    app.include_router(health_router.router, prefix="/api/v1")
    app.include_router(overview_router.router, prefix="/api/v1")
    register_exception_handlers(app)

    @app.get("/", include_in_schema=False, tags=["meta"])
    def root() -> dict[str, str]:
        return {"name": settings.app_name, "version": settings.version, "docs": "/docs"}

    return app


app = create_app()
