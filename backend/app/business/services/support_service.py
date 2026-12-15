from sqlalchemy.orm import Session

from app.business.dto.commerce import SupportTicketCreateRequest, SupportTicketOut
from app.business.services.order_service import OrderService
from app.business.services.upload_service import evidence_path
from app.core.exceptions import ForbiddenError
from app.data.entities.commerce import SupportTicket
from app.data.entities.user import User
from app.data.repositories.commerce_repo import CommerceRepository


class EvidenceService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = CommerceRepository(db)

    def view_evidence(self, owner_id: int, filename: str, user: User):
        url = f"/api/v1/evidence/{owner_id}/{filename}"
        if user.id != owner_id and user.role != "admin":
            if not self.repo.seller_has_evidence(owner_id, user.id, url):
                raise ForbiddenError()
        return evidence_path(owner_id, url)


class SupportService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = CommerceRepository(db)

    def list_my_tickets(self, user: User):
        tickets = self.repo.list_user_tickets(user.id)
        return [
            SupportTicketOut(
                id=t.id,
                user_id=t.user_id,
                user_name=user.full_name,
                order_id=t.order_id,
                subject=t.subject,
                category=t.category,
                message=t.message,
                status=t.status,
                admin_reply=t.admin_reply,
                created_at=t.created_at,
                updated_at=t.updated_at,
            )
            for t in tickets
        ]

    def create_ticket(self, payload: SupportTicketCreateRequest, user: User):
        if payload.order_id is not None:
            OrderService(self.db).get_customer_order(user, payload.order_id)
        t = SupportTicket(
            user_id=user.id,
            order_id=payload.order_id,
            subject=payload.subject.strip(),
            category=payload.category.strip(),
            message=payload.message.strip(),
            status="open",
        )
        self.repo.add(t)
        self.db.commit()
        self.repo.refresh(t)
        return SupportTicketOut(
            id=t.id,
            user_id=t.user_id,
            user_name=user.full_name,
            order_id=t.order_id,
            subject=t.subject,
            category=t.category,
            message=t.message,
            status=t.status,
            admin_reply=t.admin_reply,
            created_at=t.created_at,
            updated_at=t.updated_at,
        )
