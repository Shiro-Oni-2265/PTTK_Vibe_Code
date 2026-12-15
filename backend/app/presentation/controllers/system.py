from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from app.business.services.system_service import SystemService
from app.presentation.dependencies import provide


router = APIRouter(prefix="/api/v1")


class SystemController:
    @staticmethod
    @router.get("/health")
    def health():
        return {"status": "ok", "brand": "Băng Market"}

    @staticmethod
    @router.get("/ready")
    def ready(service: SystemService = Depends(provide(SystemService))):
        if not service.is_ready():
            return JSONResponse({"status": "unavailable"}, 503)
        return {"status": "ok"}
