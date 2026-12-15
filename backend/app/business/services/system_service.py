from sqlalchemy.orm import Session

from app.data.repositories.system_repo import SystemRepository


class SystemService:
    def __init__(self, db: Session):
        self.repo = SystemRepository(db)

    def validate_environment(self, production: bool) -> None:
        initialized = self.repo.has_event("production_initialized")
        if initialized and not production:
            raise RuntimeError("Production database requires APP_ENV=production")
        if production and (not initialized or self.repo.has_event("seed_initialized") or not self.repo.has_admin()):
            raise RuntimeError("Use a clean database and run python -m scripts.bootstrap_admin")

    def is_ready(self) -> bool:
        return self.repo.can_read_users()
