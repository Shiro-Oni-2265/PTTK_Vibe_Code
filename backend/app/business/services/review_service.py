from sqlalchemy.orm import Session

from app.business.dto.commerce import CreateReviewRequest
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.data.entities.commerce import Review
from app.data.entities.user import User
from app.data.repositories.commerce_repo import CommerceRepository


class ReviewService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = CommerceRepository(db)

    def create_review(self, user: User, payload: CreateReviewRequest):
        item = self.repo.get_order_item(payload.order_item_id)
        if not item:
            raise NotFoundError("Không tìm thấy dòng sản phẩm trong đơn hàng.")
        o = self.repo.get_order_by_id(item.order_id)
        if not o or o.customer_id != user.id:
            raise ForbiddenError("Bạn chỉ có thể đánh giá sản phẩm từ đơn hàng của mình.")
        if o.order_status != "delivered":
            raise ConflictError("Chỉ có thể đánh giá đơn hàng đã giao thành công và không hoàn trả.", code="CANNOT_REVIEW")
        if o.return_request and o.return_request.status != "rejected":
            raise ConflictError("Không thể đánh giá đơn hàng đang hoặc đã hoàn trả.", code="CANNOT_REVIEW")
        if item.review is not None:
            raise ConflictError("Bạn đã đánh giá sản phẩm này cho đơn hàng rồi.", code="REVIEW_EXISTS")

        rev = Review(
            order_item_id=item.id,
            order_id=o.id,
            product_id=item.product_id,
            customer_id=user.id,
            rating=payload.rating,
            comment=payload.comment.strip(),
        )
        self.repo.add(rev)
        self.db.commit()
        self.repo.refresh(rev)
        return rev
