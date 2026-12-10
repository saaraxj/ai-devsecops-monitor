"""Same-origin production frontend and narrowly scoped native desktop controls."""

import os
import secrets
from pathlib import Path

from fastapi import HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict
from starlette.exceptions import HTTPException as StaticHTTPException
from starlette.middleware.trustedhost import TrustedHostMiddleware

COOKIE = "appmonitor_desktop"


def matches(value, expected):
    return isinstance(value, str) and secrets.compare_digest(
        value.encode("utf-8"), expected.encode("utf-8")
    )


class PreferenceChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str
    value: str


class FrontendFiles(StaticFiles):
    def __init__(self, directory):
        super().__init__(directory=directory)
        self.index = Path(directory, "index.html")

    async def get_response(self, path, scope):
        # Starlette normalizes route paths with os.path, yielding backslashes on
        # Windows. Policy checks and SPA routing must use one canonical separator.
        path = path.replace("\\", "/")
        # Unknown API/control URLs must never masquerade as successful SPA routes.
        if path.split("/", 1)[0] in {"api", "ws", "_desktop", ".git", ".env"}:
            raise HTTPException(404, "Not found")
        try:
            if path not in ("", ".", "index.html"):
                result = await super().get_response(path, scope)
                if result.status_code != 404:
                    if path.startswith("assets/"):
                        result.headers["Cache-Control"] = "public, max-age=31536000, immutable"
                    return result
        except StaticHTTPException as exc:
            if exc.status_code != 404:
                raise
        if scope["method"] not in {"GET", "HEAD"} or (
            "." in path.rsplit("/", 1)[-1] and path not in {"", ".", "index.html"}
        ):
            raise HTTPException(404, "Not found")
        content = self.index.read_text(encoding="utf-8").replace(
            "</head>", '<script src="/_desktop/bridge.js"></script></head>'
        )
        return HTMLResponse(content, headers={"Cache-Control": "no-store"})


def install_desktop(app, runtime, directory):
    if not Path(directory, "index.html").is_file():
        raise FileNotFoundError("Production frontend is missing; run npm run build")
    app.state.desktop = runtime
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1"])

    @app.middleware("http")
    async def private_desktop_headers(request, call_next):
        response = await call_next(request)
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Content-Type-Options"] = "nosniff"
        if request.url.path.startswith("/api/desktop/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    def authorize(request, *, mutation=False):
        supplied = request.headers.get("x-appmonitor-token", "")
        native = bool(supplied and matches(supplied, runtime.token))
        cookie = request.cookies.get(COOKIE, "")
        browser = bool(cookie and matches(cookie, runtime.token))
        if not (native or browser):
            raise HTTPException(403, "Open the dashboard from the AppMonitor window")
        if mutation and not native:
            if (
                request.headers.get("origin") != runtime.origin
                or request.headers.get("x-appmonitor-desktop") != "1"
            ):
                raise HTTPException(403, "Desktop control requires a same-origin request")

    @app.get("/_desktop/open", include_in_schema=False)
    def open_dashboard(request: Request):
        # Ephemeral instance capability, never a Gemini key. Access logging is disabled.
        value = request.query_params.get("ticket", "")
        if not matches(value, runtime.token):
            raise HTTPException(403, "Invalid desktop session")
        response = RedirectResponse("/", status_code=303)
        response.set_cookie(COOKIE, runtime.token, httponly=True, samesite="strict", path="/")
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/_desktop/bridge.js", include_in_schema=False)
    def bridge():
        return Response(
            "window.__APPMONITOR_DESKTOP__ = true;",
            media_type="application/javascript",
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/api/desktop/status")
    def status():
        return {
            "desktop": True,
            "native_configuration": runtime.native_configuration,
            "credential_notice": runtime.credential_notice,
        }

    @app.get("/api/desktop/health", include_in_schema=False)
    def health(request: Request):
        authorize(request)
        return {"ready": True, "instance": runtime.token, "pid": os.getpid()}

    @app.get("/api/desktop/preferences")
    def preferences(request: Request):
        authorize(request)
        return runtime.preferences.get()

    @app.post("/api/desktop/preferences")
    def save_preference(body: PreferenceChange, request: Request):
        authorize(request, mutation=True)
        try:
            runtime.preferences.set(body.key, body.value)
        except ValueError as exc:
            raise HTTPException(422, "Unsupported preference") from exc
        return {"saved": True}

    @app.post("/api/desktop/configure", status_code=202)
    def configure(request: Request):
        authorize(request, mutation=True)
        if not runtime.native_configuration:
            raise HTTPException(409, "Use the native Windows application to configure Gemini")
        runtime.configure_requested.set()
        return {"message": "Enter the key only in the native AppMonitor dialog"}

    @app.post("/api/desktop/shutdown", status_code=202)
    def shutdown(request: Request):
        authorize(request, mutation=True)
        runtime.stop_requested.set()
        return {"message": "Graceful shutdown requested"}

    # Existing API and documentation routes have priority over the SPA fallback.
    app.mount("/", FrontendFiles(directory), name="desktop-frontend")
