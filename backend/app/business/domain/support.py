"""Pure-Python SupportMessage and SupportTicket domain entities managing two-way support threads."""
from dataclasses import dataclass, field
from datetime import datetime

from app.business.domain.users import DomainRuleError


@dataclass
class SupportMessage:
    """Single message inside a SupportTicket conversation."""

    id: int | None
    ticket_id: int | None
    sender_id: int
    sender_role: str
    body: str
    created_at: datetime | None = None

    def is_from_admin(self) -> bool:
        return (self.sender_role or "").strip().lower() == "admin"


@dataclass
class SupportTicket:
    """Support ticket aggregate coordinating customer/seller inquiries, admin replies, reopening, and resolution."""

    id: int | None
    user_id: int
    order_id: int | None
    subject: str
    category: str = "order"
    message: str = ""
    status: str = "open"
    admin_reply: str | None = None
    resolved_by: int | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    messages: list[SupportMessage] = field(default_factory=list)

    def add_message(self, message: SupportMessage) -> None:
        cleaned = (message.body or "").strip()
        if len(cleaned) < 2 or len(cleaned) > 2000:
            raise DomainRuleError(
                "Nội dung tin nhắn hỗ trợ phải từ 2 đến 2.000 ký tự.",
                code="INVALID_SUPPORT_MESSAGE",
                status_code=422,
            )
        if self.status == "resolved" and message.is_from_admin():
            raise DomainRuleError(
                "Phiếu hỗ trợ đã đóng, quản trị viên không thể gửi thêm tin nhắn.",
                code="TICKET_CLOSED",
                status_code=409,
            )
        message.body = cleaned
        message.ticket_id = self.id
        self.messages.append(message)

        if message.is_from_admin():
            self.admin_reply = cleaned
            self.resolved_by = message.sender_id
            if self.status == "open":
                self.status = "waiting_customer"
        else:
            # Customer/seller reply reopens resolved or waiting_customer ticket
            self.status = "open"

    def resolve(self, reply: str) -> None:
        if self.status == "resolved":
            raise DomainRuleError(
                "Phiếu hỗ trợ đã được xử lý.",
                code="TICKET_CLOSED",
                status_code=409,
            )
        cleaned = (reply or "").strip()
        if len(cleaned) < 3 or len(cleaned) > 2000:
            raise DomainRuleError(
                "Cần nhập nội dung phản hồi giải quyết phiếu (từ 3 đến 2.000 ký tự).",
                code="INVALID_SUPPORT_REPLY",
                status_code=422,
            )
        self.admin_reply = cleaned
        self.status = "resolved"

    def has_matching_latest_admin_message(self, reply: str) -> bool:
        cleaned = (reply or "").strip()
        if not self.messages:
            return False
        last = self.messages[-1]
        return last.is_from_admin() and (last.body or "").strip() == cleaned
