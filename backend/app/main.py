from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import __version__
from app.agents.config import AgentConfig
from app.agents.service import InvestigationService
from app.analytics.service import AnalyticsService
from app.api.analytics_routes import router as analytics_router
from app.api.home_routes import router as home_router
from app.api.investigation_routes import router as investigation_router
from app.api.report_routes import router as report_router
from app.api.routes import router
from app.api.security_routes import router as security_router
from app.api.system_routes import router as system_router
from app.core.config import Settings
from app.db.database import Database
from app.monitoring.home import HomeSnapshotService
from app.monitoring.service import MonitoringService
from app.monitoring.system_service import SystemMonitoringService
from app.reporting.config import ReportConfig
from app.reporting.service import ReportService
from app.security.service import SecurityAuditService


def create_app(
    settings: Settings | None = None,
    agent_config=None,
    agent_provider_factory=None,
    report_config=None,
    security_provider_factory=None,
) -> FastAPI:
    settings = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        database = Database(settings.database_url)
        database.initialize()
        analytics = AnalyticsService(database)
        analytics.recover()
        investigations = InvestigationService(
            database, agent_config or AgentConfig.from_env(), agent_provider_factory
        )
        investigations.recover()
        security = SecurityAuditService(database, investigations.config, security_provider_factory)
        security.recover()
        application.state.security = security
        reports = ReportService(
            database, analytics, investigations, report_config or ReportConfig.from_env()
        )
        reports.recover()
        monitor = MonitoringService(database)
        monitor.recover()
        system_monitor = SystemMonitoringService(database)
        system_monitor.recover()
        application.state.monitor = monitor
        application.state.system_monitor = system_monitor
        application.state.analytics = analytics
        application.state.investigations = investigations
        application.state.reports = reports
        monitor.analytics = analytics
        system_monitor.analytics = analytics
        monitor.reports = reports
        system_monitor.reports = reports
        try:
            yield
        finally:
            await monitor.shutdown()
            await system_monitor.shutdown()
            # Reports may queue/shield analytics; stop those producers before draining analysis.
            await reports.shutdown()
            await analytics.shutdown()
            await investigations.shutdown()
            await security.shutdown()
            database.engine.dispose()

    application = FastAPI(title="AppMonitor AI", version=__version__, lifespan=lifespan)
    application.state.settings = settings
    application.state.home_snapshot = HomeSnapshotService()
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
    application.include_router(home_router)
    application.include_router(analytics_router)
    application.include_router(investigation_router)
    application.include_router(report_router)
    application.include_router(security_router)
    return application


app = create_app()
