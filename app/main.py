"""Application entry point: probes, database setup, routers and error pages.

Run locally:  uvicorn app.main:app --reload
In the container the Dockerfile CMD starts uvicorn with a 20 s graceful shutdown,
so on SIGTERM in-flight requests finish before the pod stops.
"""

import logging
from contextlib import asynccontextmanager
from urllib.parse import quote, urlsplit

from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse, RedirectResponse
from sqlalchemy import text
from starlette.exceptions import HTTPException as StarletteHTTPException

# Importing each block's models registers its tables with Base before create_all.
import app.auth.models  # noqa: F401
import app.execution.models  # noqa: F401
import app.projects.models  # noqa: F401
import app.requirements.models  # noqa: F401
import app.sprints.models  # noqa: F401
import app.testcases.models  # noqa: F401
from app.auth.recovery import router as recovery_router
from app.auth.routes import router as auth_router
from app.auth.sessions import LoginRequired
from app.config import LOCAL_SQLITE_URL
from app.db import DATABASE_URL, Base, engine, ensure_user_email_column
from app.execution.routes import router as execution_router
from app.projects.routes import router as projects_router
from app.requirements.routes import router as requirements_router
from app.sprints.routes import router as sprints_router
from app.testcases.routes import router as testcases_router
from app.web import templates

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
log = logging.getLogger("tracker")


@asynccontextmanager
async def lifespan(_: FastAPI):
    if DATABASE_URL == LOCAL_SQLITE_URL:
        log.warning("DATABASE_URL is not set: using local SQLite, data is lost when the container restarts")
    # Creates missing tables; existing tables are left as they are (README, "Design decisions").
    Base.metadata.create_all(engine)
    # The one column added to an existing table (users.email); see app/db.py.
    ensure_user_email_column(engine)
    yield
    engine.dispose()  # close pooled DB connections on shutdown


app = FastAPI(title="Requirements, sprint and test tracker", lifespan=lifespan)

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


@app.middleware("http")
async def refuse_cross_site_posts(request: Request, call_next):
    """CSRF defence in depth, next to the SameSite=Lax cookie.

    Browsers send an Origin header with every form post. A post whose Origin is another
    site is refused, so a page elsewhere cannot make a signed-in user change data here.
    """
    origin = request.headers.get("origin")
    if request.method not in SAFE_METHODS and origin and origin != "null":
        # Behind the VibeHub ingress the public host name may arrive as X-Forwarded-Host.
        forwarded = request.headers.get("x-forwarded-host", "").split(",")[0].strip()
        this_site = {name for name in (request.headers.get("host", ""), forwarded) if name}
        if urlsplit(origin).netloc not in this_site:
            return PlainTextResponse("Cross-site request refused", status_code=403)
    return await call_next(request)


# Probes come first and never require login (VibeHub platform rule).
@app.get("/healthz", include_in_schema=False)
def healthz() -> PlainTextResponse:
    """Liveness: the process is up."""
    return PlainTextResponse("ok")


@app.get("/readyz", include_in_schema=False)
def readyz() -> PlainTextResponse:
    """Readiness: only take traffic while the database answers."""
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception as exc:  # any DB error means "not ready", never a crash
        log.warning("readiness: database unreachable (%s)", type(exc).__name__)
        return PlainTextResponse("database unreachable", status_code=503)
    return PlainTextResponse("ok")


@app.get("/", include_in_schema=False)
def home() -> RedirectResponse:
    return RedirectResponse("/projects", status_code=302)


app.include_router(auth_router)  # OPT-1: sign in, sign up, members and roles
app.include_router(recovery_router)  # forgot password and the account security page
app.include_router(projects_router)  # block 1: projects and epics
app.include_router(requirements_router)  # block 2: requirements
app.include_router(testcases_router)  # block 3: test cases and steps
app.include_router(sprints_router)  # block 4: sprints
app.include_router(execution_router)  # block 5: runs, live status, board, traceability


@app.exception_handler(LoginRequired)
async def go_to_login(request: Request, _: LoginRequired) -> RedirectResponse:
    """Pages need a signed-in user. After signing in, a GET page opens again."""
    target = "/login"
    if request.method == "GET":
        path = request.url.path + (f"?{request.url.query}" if request.url.query else "")
        target += "?next=" + quote(path, safe="")
    return RedirectResponse(target, status_code=303)


@app.exception_handler(StarletteHTTPException)
async def error_page(request: Request, exc: StarletteHTTPException):
    """Show errors (404, 409, ...) as a page instead of raw JSON."""
    return templates.TemplateResponse(
        request,
        "error.html",
        {"status_code": exc.status_code, "detail": exc.detail},
        status_code=exc.status_code,
    )
