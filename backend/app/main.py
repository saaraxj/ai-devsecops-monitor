from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import router
from app.api.system_routes import router as system_router
from app.core.config import Settings
from app.db.database import Database
from app.monitoring.service import MonitoringService
from app.monitoring.system_service import SystemMonitoringService


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        database = Database(settings.database_url)
        database.initialize()
        monitor = MonitoringService(database)
        monitor.recover()
        system_monitor = SystemMonitoringService(database)
        system_monitor.recover()
        application.state.monitor = monitor
        application.state.system_monitor = system_monitor
        try:
            yield
        finally:
            await monitor.shutdown()
            await system_monitor.shutdown()
            database.engine.dispose()

    application = FastAPI(title="AppMonitor AI", version="0.1.0", lifespan=lifespan)
    application.state.settings = settings
    application.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.frontend_origins),
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )

    @application.middleware("http")
    async def check_browser_origin(request: Request, call_next):
        origin = request.headers.get("origin")
        if origin and origin not in settings.frontend_origins:
            return JSONResponse({"detail": "Browser origin is not allowed"}, status_code=403)
        return await call_next(request)

    application.include_router(router)
    application.include_router(system_router)
    return application


app = create_app()
