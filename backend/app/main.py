import logging
from pathlib import Path
from contextlib import asynccontextmanager
from collections import OrderedDict, deque
from time import monotonic
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import SQLAlchemyError
from app.core.database import SessionLocal
from app.models.user import User
from app.models.commerce import AuditLog
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.ai.index_manager import hybrid_index
from app.core.config import settings
from app.core.exceptions import AppError
from app.routers import admin, auth, cart_orders, catalog, operations, search, seller


@asynccontextmanager
async def lifespan(app: FastAPI):
    with SessionLocal() as db:
        initialized = inspect(db.get_bind()).has_table("audit_logs") and db.scalar(
            select(AuditLog.id).filter_by(action="production_initialized").limit(1)
        )
        if initialized and not settings.production:
            raise RuntimeError("Production database requires APP_ENV=production")
        if settings.production and (
            not initialized
            or db.scalar(select(AuditLog.id).filter_by(action="seed_initialized").limit(1))
            or not db.scalar(select(User.id).filter_by(role="admin", is_active=True).limit(1))
        ):
            raise RuntimeError("Use a clean database and run python -m scripts.bootstrap_admin")
        if settings.ai_warmup_on_startup and settings.app_env != "test":
            hybrid_index.refresh_catalog(db)
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="Băng Market API",
        version="1.0.0",
        lifespan=lifespan,
        docs_url=None if settings.production else "/api/docs",
        redoc_url=None if settings.production else "/redoc",
        openapi_url=None if settings.production else "/api/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_origin] if settings.production else [settings.frontend_origin, "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    if settings.production:
        # Single-worker deployment. Only the loopback proxy may supply client IPs.
        buckets = OrderedDict()

        logger = logging.getLogger("uvicorn.error")

        def check_policy(request: Request, path: str) -> JSONResponse | None:
            if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
                origin = request.headers.get("origin")
                if origin and origin != settings.frontend_origin:
                    return JSONResponse({"code": "ORIGIN_DENIED", "message": "Nguồn yêu cầu không hợp lệ."}, 403)
                if path == "/api/v1/search" or path.startswith(("/api/v1/auth/", "/api/v1/search/", "/api/v1/uploads/")):
                    key = (request.client.host if request.client else "unknown", path)
                    now = monotonic()
                    hits = buckets.setdefault(key, deque())
                    buckets.move_to_end(key)
                    if len(buckets) > 10000:
                        buckets.popitem(last=False)
                    while hits and hits[0] <= now - 60:
                        hits.popleft()
                    if len(hits) >= (60 if path == "/api/v1/search" else 12):
                        return JSONResponse({"code": "RATE_LIMIT", "message": "Quá nhiều yêu cầu. Vui lòng thử lại sau một phút."},
                                            429, headers={"Retry-After": "60"})
                    hits.append(now)
            return None

        @app.middleware("http")
        async def production_policy(request: Request, call_next):
            started = monotonic()
            path = request.url.path.rstrip("/")
            response = check_policy(request, path)
            status = 500
            try:
                if response is None:
                    response = await call_next(request)
                status = response.status_code
            finally:
                # The route template omits IDs, query strings, uploads and user input.
                route = getattr(request.scope.get("route"), "path", "-")
                if status >= 400 or path not in {"/api/v1/ready", "/api/v1/health"}:
                    logger.info("method=%s route=%s status=%d duration_ms=%.1f",
                                request.method, route, status, 1000 * (monotonic() - started))
            response.headers["X-Content-Type-Options"] = "nosniff"
            if path.startswith("/api/"):
                response.headers["Cache-Control"] = "no-store"
            return response

    @app.exception_handler(AppError)
    async def app_error_handler(_request: Request, exc: AppError):
        body = {"code": exc.code, "message": exc.message}
        if exc.field_errors:
            body["field_errors"] = exc.field_errors
        if exc.extra:
            body["extra"] = exc.extra
        return JSONResponse(status_code=exc.status_code, content=body)

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(_request: Request, exc: RequestValidationError):
        field_errors: dict[str, str] = {}
        for err in exc.errors():
            loc = [str(p) for p in err.get("loc", []) if p not in ("body", "query", "path")]
            key = ".".join(loc) or "general"
            field_errors[key] = err.get("msg", "Giá trị không hợp lệ.")
        return JSONResponse(
            status_code=422,
            content={
                "code": "VALIDATION_ERROR",
                "message": "Vui lòng kiểm tra lại thông tin đã nhập.",
                "field_errors": field_errors,
            },
        )

    @app.get("/api/v1/health")
    def health():
        return {"status": "ok", "brand": "Băng Market"}

    @app.get("/api/v1/ready")
    def ready():
        try:
            with SessionLocal() as db:
                db.execute(text("SELECT id FROM users LIMIT 1"))
        except SQLAlchemyError:
            return JSONResponse({"status": "unavailable"}, 503)
        return {"status": "ok"}

    app.include_router(auth.router)
    app.include_router(catalog.router)
    app.include_router(cart_orders.router)
    app.include_router(seller.router)
    app.include_router(admin.router)
    app.include_router(search.router)
    app.include_router(operations.router)

    # Return evidence is served only by the authenticated API.
    for url, directory in [
        ("/static/catalog", Path(settings.catalog_dir)),
        ("/static/uploads/products", Path(settings.upload_dir) / "products"),
        ("/static/uploads/general", Path(settings.upload_dir) / "general"),
    ]:
        directory.mkdir(parents=True, exist_ok=True)
        app.mount(url, StaticFiles(directory=directory), name=directory.name)

    return app


app = create_app()
