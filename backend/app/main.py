import asyncio
import os
import sys
from pathlib import Path
from contextlib import asynccontextmanager, suppress
from collections import OrderedDict, deque
from time import monotonic
from app.business.services.order_service import OrderService
from app.business.services.system_service import SystemService
from app.data.database import SessionLocal
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.business.ai.index_manager import hybrid_index
from app.core.config import settings
from app.core.exceptions import AppError
from app.presentation.controllers import admin, auth, cart_orders, catalog, search, seller, system


async def _expire_overdue_orders_loop(interval_seconds: int = 60) -> None:
    while True:
        await asyncio.sleep(interval_seconds)
        try:
            with SessionLocal() as db:
                OrderService(db).expire_overdue_orders()
        except Exception:
            pass


@asynccontextmanager
async def lifespan(app: FastAPI):
    with SessionLocal() as db:
        SystemService(db).validate_environment(settings.production)
        try:
            OrderService(db).expire_overdue_orders()
        except Exception:
            pass
    expiry_task: asyncio.Task | None = None
    if (
        "PYTEST_CURRENT_TEST" not in os.environ
        and "pytest" not in sys.modules
    ):
        expiry_task = asyncio.create_task(_expire_overdue_orders_loop(60))
    if (
        not settings.production
        and "PYTEST_CURRENT_TEST" not in os.environ
        and "pytest" not in sys.modules
    ):
        hybrid_index.load_from_disk()
        if settings.local_ai_enabled and settings.ai_warmup_on_startup:
            hybrid_index.start_background_warmup()
    try:
        yield
    finally:
        if expiry_task is not None:
            expiry_task.cancel()
            with suppress(asyncio.CancelledError):
                await expiry_task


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

        @app.middleware("http")
        async def production_policy(request: Request, call_next):
            path = request.url.path.rstrip("/")
            if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
                origin = request.headers.get("origin")
                if origin and origin != settings.frontend_origin:
                    return JSONResponse({"code": "ORIGIN_DENIED", "message": "Nguồn yêu cầu không hợp lệ."}, 403)
                if path.startswith(("/api/v1/auth/", "/api/v1/search/", "/api/v1/uploads/")):
                    key = (request.client.host if request.client else "unknown", path)
                    now = monotonic()
                    hits = buckets.setdefault(key, deque())
                    buckets.move_to_end(key)
                    if len(buckets) > 10000:
                        buckets.popitem(last=False)
                    while hits and hits[0] <= now - 60:
                        hits.popleft()
                    if len(hits) >= 12:
                        return JSONResponse({"code": "RATE_LIMIT", "message": "Quá nhiều yêu cầu. Vui lòng thử lại sau một phút."},
                                            429, headers={"Retry-After": "60"})
                    hits.append(now)
            response = await call_next(request)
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

    app.include_router(system.router)
    app.include_router(auth.router)
    app.include_router(catalog.router)
    app.include_router(cart_orders.router)
    app.include_router(seller.router)
    app.include_router(admin.router)
    app.include_router(search.router)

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
