import json
from sqlalchemy.orm import Session

from app.business.domain.customer import DomainRuleError
from app.business.domain.support import (
    SupportMessage as DomainSupportMessage,
    SupportTicket as DomainSupportTicket,
)
from app.business.dto.commerce import (
    SupportMessageCreateRequest,
    SupportMessageOut,
    SupportTicketCreateRequest,
    SupportTicketOut,
)
from app.business.mappers import SupportMapper
from app.business.services.order_service import OrderService
from app.business.services.upload_service import resolve_evidence
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationAppError
from app.data.entities.commerce import SupportMessage, SupportTicket
from app.data.entities.user import User
from app.data.repositories.commerce_repo import CommerceRepository


def to_ticket_out(t: SupportTicket) -> SupportTicketOut:
    return SupportTicketOut(
        id=t.id,
        user_id=t.user_id,
        user_name=t.user.full_name if t.user else None,
        order_id=t.order_id,
        order_code=t.order.order_code if getattr(t, "order", None) else None,
        subject=t.subject,
        category=t.category,
        message=t.message,
        status=t.status,
        admin_reply=t.admin_reply,
        messages=[
            SupportMessageOut(
                id=m.id,
                ticket_id=m.ticket_id,
                sender_id=m.sender_id,
                sender_name=m.sender.full_name if getattr(m, "sender", None) else None,
                sender_role=m.sender_role,
                is_from_admin=SupportMapper.message_to_domain(m).is_from_admin(),
                body=m.body,
                created_at=m.created_at,
            )
            for m in getattr(t, "messages", [])
        ],
        created_at=t.created_at,
        updated_at=t.updated_at,
    )


class EvidenceService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = CommerceRepository(db)

    def view_evidence(self, owner_id: int, filename: str, user: User):
        url = f"/api/v1/evidence/{owner_id}/{filename}"
        if user.id != owner_id and user.role != "admin":
            if not self.repo.seller_has_evidence(owner_id, user.id, url):
                raise ForbiddenError()
        return resolve_evidence(owner_id, url)


class SupportService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = CommerceRepository(db)

    def list_my_tickets(self, user: User) -> list[SupportTicketOut]:
        tickets = self.repo.list_user_tickets(user.id)
        return [to_ticket_out(t) for t in tickets]

    def create_ticket(self, payload: SupportTicketCreateRequest, user: User) -> SupportTicketOut:
        if payload.order_id is not None:
            OrderService(self.db).get_customer_order(user, payload.order_id)

        ticket_dom = DomainSupportTicket(
            id=None,
            user_id=user.id,
            order_id=payload.order_id,
            subject=payload.subject.strip(),
            category=payload.category.strip(),
            message=payload.message.strip(),
            status="open",
        )
        first_msg_dom = DomainSupportMessage(
            id=None,
            ticket_id=None,
            sender_id=user.id,
            sender_role=user.role,
            body=payload.message,
        )
        try:
            ticket_dom.add_message(first_msg_dom)
        except DomainRuleError as exc:
            raise ValidationAppError(exc.message, code=exc.code)

        t = SupportTicket(
            user_id=user.id,
            order_id=payload.order_id,
            subject=ticket_dom.subject,
            category=ticket_dom.category,
            message=first_msg_dom.body,
            status=ticket_dom.status,
            admin_reply=ticket_dom.admin_reply,
        )
        self.repo.add(t)
        self.db.flush()
        self.repo.add(
            SupportMessage(
                ticket_id=t.id,
                sender_id=user.id,
                sender_role=user.role,
                body=first_msg_dom.body,
            )
        )
        self.repo.add_audit(
            actor_id=user.id,
            actor_role=user.role,
            action="support_ticket_created",
            entity_type="support_ticket",
            entity_id=t.id,
            detail_json=json.dumps({"order_id": payload.order_id}),
        )
        self.db.commit()
        return to_ticket_out(self.repo.get_ticket(t.id))

    def add_message(self, ticket_id: int, payload: SupportMessageCreateRequest, user: User) -> SupportTicketOut:
        t = self.repo.get_ticket(ticket_id)
        if not t:
            raise NotFoundError("Không tìm thấy phiếu hỗ trợ.")
        if user.role != "admin" and t.user_id != user.id:
            raise ForbiddenError("Bạn không có quyền trao đổi trên phiếu hỗ trợ này.")

        ticket_dom = SupportMapper.ticket_to_domain(t)
        msg_dom = DomainSupportMessage(
            id=None,
            ticket_id=t.id,
            sender_id=user.id,
            sender_role=user.role,
            body=payload.body,
        )
        try:
            ticket_dom.add_message(msg_dom)
        except DomainRuleError as exc:
            if exc.status_code == 409:
                raise ConflictError(exc.message, code=exc.code)
            raise ValidationAppError(exc.message, code=exc.code)

        self.repo.add(
            SupportMessage(
                ticket_id=t.id,
                sender_id=user.id,
                sender_role=user.role,
                body=msg_dom.body,
            )
        )
        t.status = ticket_dom.status
        t.admin_reply = ticket_dom.admin_reply
        if msg_dom.is_from_admin():
            t.resolved_by = user.id

        self.repo.add_audit(
            actor_id=user.id,
            actor_role=user.role,
            action="support_message_added",
            entity_type="support_ticket",
            entity_id=t.id,
        )
        self.db.commit()
        return to_ticket_out(self.repo.get_ticket(t.id))
