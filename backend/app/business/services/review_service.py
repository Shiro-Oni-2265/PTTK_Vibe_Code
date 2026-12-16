import json
from sqlalchemy.orm import Session

from app.business.domain.cart_order import APPROVED_OR_REFUNDED_RETURN_STATUSES, OPEN_RETURN_STATUSES
from app.business.domain.customer import DomainRuleError
from app.business.domain.review import Review as DomainReview
from app.business.dto.commerce import CreateReviewRequest, UpdateReviewRequest
from app.business.mappers import ReviewMapper
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationAppError
from app.data.entities.commerce import Review
from app.data.entities.user import User
from app.data.repositories.commerce_repo import CommerceRepository


class ReviewService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = CommerceRepository(db)

    def _assert_order_item_reviewable(self, user: User, order_item_id: int):
        item = self.repo.get_order_item(order_item_id)
        if not item:
            raise NotFoundError("Không tìm thấy dòng sản phẩm trong đơn hàng.")
        o = self.repo.get_order_by_id(item.order_id)
        if not o or o.customer_id != user.id:
            raise ForbiddenError("Bạn chỉ có thể đánh giá sản phẩm từ đơn hàng của mình.")
        if o.order_status != "delivered":
            raise ConflictError("Chỉ có thể đánh giá đơn hàng đã giao thành công.", code="CANNOT_REVIEW")

        open_returns = [rr for rr in o.return_requests if rr.status in OPEN_RETURN_STATUSES]
        if open_returns:
            raise ConflictError("Đơn hàng đang có yêu cầu trả hàng đang xử lý.", code="CANNOT_REVIEW")

        approved_qty_map = self.repo.returned_quantities_by_item(o.id, statuses=APPROVED_OR_REFUNDED_RETURN_STATUSES)
        remaining_qty = item.quantity - approved_qty_map.get(item.id, 0)
        if remaining_qty <= 0:
            raise ConflictError("Sản phẩm này đã được trả hàng toàn bộ, không thể đánh giá.", code="CANNOT_REVIEW")
        return item, o

    def create_review(self, user: User, payload: CreateReviewRequest):
        item, o = self._assert_order_item_reviewable(user, payload.order_item_id)
        if item.review is not None:
            raise ConflictError("Bạn đã đánh giá sản phẩm này cho đơn hàng rồi.", code="REVIEW_EXISTS")

        dom = DomainReview(
            id=None,
            order_item_id=item.id,
            order_id=o.id,
            product_id=item.product_id,
            customer_id=user.id,
            rating=payload.rating,
            comment="",
        )
        try:
            dom.edit(payload.rating, payload.comment)
        except DomainRuleError as exc:
            raise ValidationAppError(exc.message, code=exc.code)

        rev = Review(
            order_item_id=item.id,
            order_id=o.id,
            product_id=item.product_id,
            customer_id=user.id,
            rating=dom.rating,
            comment=dom.comment,
        )
        self.repo.add(rev)
        self.db.flush()
        self.repo.add_audit(
            actor_id=user.id,
            actor_role=user.role,
            action="review_created",
            entity_type="review",
            entity_id=rev.id,
            detail_json=json.dumps({"product_id": item.product_id, "rating": rev.rating}),
        )
        self.db.commit()
        self.repo.refresh(rev)
        return rev

    def update_review(self, user: User, review_id: int, payload: UpdateReviewRequest):
        rev = self.repo.get_review_by_id(review_id)
        if not rev:
            raise NotFoundError("Không tìm thấy đánh giá.")
        if rev.customer_id != user.id:
            raise ForbiddenError("Bạn không có quyền chỉnh sửa đánh giá của người mua khác.")

        self._assert_order_item_reviewable(user, rev.order_item_id)
        rev_dom = ReviewMapper.to_domain(rev)
        try:
            rev_dom.edit(payload.rating, payload.comment)
        except DomainRuleError as exc:
            raise ValidationAppError(exc.message, code=exc.code)

        rev.rating = rev_dom.rating
        rev.comment = rev_dom.comment
        rev.updated_at = rev_dom.updated_at
        self.repo.add_audit(
            actor_id=user.id,
            actor_role=user.role,
            action="review_updated",
            entity_type="review",
            entity_id=rev.id,
            detail_json=json.dumps({"product_id": rev.product_id, "rating": rev.rating}),
        )
        self.db.commit()
        self.repo.refresh(rev)
        return rev
