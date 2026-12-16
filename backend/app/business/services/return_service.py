import json
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.business.domain.cart_order import (
    APPROVED_OR_REFUNDED_RETURN_STATUSES,
    COMMITTED_RETURN_STATUSES,
    OPEN_RETURN_STATUSES,
)
from app.business.domain.customer import DomainRuleError
from app.business.domain.returns import (
    ReturnItem as DomainReturnItem,
    ReturnRequest as DomainReturnRequest,
)
from app.business.dto.commerce import (
    AdminReturnResolveRequest,
    CreateReturnRequest,
    ReturnProgressRequest,
    ReturnRequestOut,
    SellerReturnResponseRequest,
)
from app.business.mappers import CartOrderMapper, ReturnMapper
from app.business.services.inventory_service import InventoryService
from app.business.services.order_service import build_return_out, recompute_order_financial_and_return_state
from app.business.services.upload_service import resolve_evidence
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationAppError
from app.core.time_utils import utc_now
from app.data.database import begin_write
from app.data.entities.commerce import PaymentEvent, Refund, ReturnItem, ReturnRequest
from app.data.entities.user import User
from app.data.repositories.catalog_repo import CatalogRepository
from app.data.repositories.commerce_repo import CommerceRepository


class ReturnService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = CommerceRepository(db)
        self.cat_repo = CatalogRepository(db)
        self.inventory = InventoryService(db)

    def create_return_request(self, user: User, order_id: int, payload: CreateReturnRequest) -> ReturnRequestOut:
        begin_write(self.db, restart=True)
        try:
            o = self.repo.get_order_by_id(order_id)
            if not o or o.customer_id != user.id:
                raise ForbiddenError("Bạn không có quyền yêu cầu trả hàng cho đơn này.")

            open_returns = [rr for rr in o.return_requests if rr.status in OPEN_RETURN_STATUSES]
            if open_returns:
                raise ConflictError("Đơn hàng này đang có yêu cầu trả hàng chưa hoàn tất kiểm hàng.", code="RETURN_EXISTS")

            committed_map = self.repo.returned_quantities_by_item(o.id, statuses=COMMITTED_RETURN_STATUSES)
            order_dom = CartOrderMapper.order_to_domain(o, returned_qty_by_item=committed_map)
            now = utc_now()
            try:
                order_dom.assert_return_window_open(now)
            except DomainRuleError as exc:
                raise ConflictError(exc.message, code=exc.code)

            item_map = {it.id: it for it in o.items}
            requested_lines: list[tuple[int, int]] = []
            if payload.items:
                seen_ids: set[int] = set()
                for line in payload.items:
                    if line.order_item_id in seen_ids or line.order_item_id not in item_map:
                        raise ValidationAppError("Dòng sản phẩm yêu cầu trả không hợp lệ.")
                    seen_ids.add(line.order_item_id)
                    remaining = item_map[line.order_item_id].quantity - committed_map.get(line.order_item_id, 0)
                    if line.quantity > remaining:
                        raise ConflictError(
                            f"Số lượng trả vượt quá phần còn lại ({remaining}) cho sản phẩm '{item_map[line.order_item_id].product_name_snapshot}'.",
                            code="RETURN_QTY_EXCEEDED",
                        )
                    requested_lines.append((line.order_item_id, line.quantity))
            else:
                for it in o.items:
                    remaining = it.quantity - committed_map.get(it.id, 0)
                    if remaining > 0:
                        requested_lines.append((it.id, remaining))

            if not requested_lines:
                raise ConflictError("Tất cả sản phẩm trong đơn này đã được yêu cầu trả.", code="RETURN_EXISTS")

            evidence = [resolve_evidence(user.id, url)[0] for url in payload.evidence_images]

            approved_qty_map = self.repo.returned_quantities_by_item(o.id, statuses=APPROVED_OR_REFUNDED_RETURN_STATUSES)
            oi_dom_map = {
                oid: CartOrderMapper.order_item_to_domain(item_map[oid], returned_qty=approved_qty_map.get(oid, 0))
                for oid, _ in requested_lines
            }
            succeeded_merch = self.repo.succeeded_merchandise_refunds(o.id)
            max_balance = max(0, max(0, o.subtotal - o.voucher_discount) - succeeded_merch)
            rr_dom = DomainReturnRequest(
                id=None,
                order_id=o.id,
                customer_id=user.id,
                reason=payload.reason.strip(),
                status="requested",
                items=[DomainReturnItem(id=None, order_item_id=oid, quantity=qty) for oid, qty in requested_lines],
                order_items_by_id=oi_dom_map,
                approved_offset_by_item=approved_qty_map,
                max_refundable_balance=max_balance,
            )
            try:
                estimated_refund = rr_dom.calculate_refund()
            except DomainRuleError as exc:
                raise ConflictError(exc.message, code=exc.code)

            rr = ReturnRequest(
                order_id=o.id,
                customer_id=user.id,
                reason=rr_dom.reason,
                evidence_images_json=json.dumps([image.image_url for image in evidence], ensure_ascii=False),
                status=rr_dom.status,
                refund_amount=estimated_refund,
            )
            o.order_status = "return_requested"
            o.settlement_status = "blocked"
            self.repo.add(rr)
            self.db.flush()

            for ri_dom in rr_dom.items:
                self.repo.add(
                    ReturnItem(
                        return_request_id=rr.id,
                        order_item_id=ri_dom.order_item_id,
                        quantity=ri_dom.quantity,
                        refund_amount=ri_dom.refund_amount,
                    )
                )

            self.repo.add_audit(
                actor_id=user.id,
                actor_role=user.role,
                action="return_requested",
                entity_type="return_request",
                entity_id=rr.id,
                detail_json=json.dumps({"order_id": o.id, "items": requested_lines}, ensure_ascii=False),
            )
            self.db.commit()
            return build_return_out(self.repo.get_return(rr.id))
        except IntegrityError:
            self.db.rollback()
            raise ConflictError("Đơn hàng này đang có yêu cầu trả hàng chưa hoàn tất.", code="RETURN_EXISTS")
        except Exception:
            self.db.rollback()
            raise

    def seller_respond_return(self, user: User, return_id: int, payload: SellerReturnResponseRequest) -> ReturnRequestOut:
        shop = self.cat_repo.get_shop_by_owner(user.id)
        if not shop:
            raise NotFoundError("Không tìm thấy gian hàng.")
        rr = self.repo.get_return(return_id)
        if not rr or rr.order.shop_id != shop.id:
            raise ForbiddenError("Bạn không có quyền phản hồi yêu cầu trả hàng này.")

        rr_dom = ReturnMapper.to_domain(rr)
        now = utc_now()
        try:
            rr_dom.respond(payload.response, now)
        except DomainRuleError as exc:
            if exc.status_code == 409:
                raise ConflictError(exc.message, code=exc.code)
            raise ValidationAppError(exc.message, code=exc.code)

        rr.seller_response = rr_dom.seller_response
        rr.seller_responded_at = rr_dom.seller_responded_at
        rr.status = rr_dom.status
        self.repo.add_audit(
            actor_id=user.id,
            actor_role=user.role,
            action="seller_return_responded",
            entity_type="return_request",
            entity_id=rr.id,
        )
        self.db.commit()
        return build_return_out(self.repo.get_return(rr.id))

    def progress_return(self, user: User, return_id: int, payload: ReturnProgressRequest) -> ReturnRequestOut:
        rr = self.repo.get_return(return_id)
        if not rr:
            raise NotFoundError("Không tìm thấy yêu cầu trả hàng.")
        seller = user.role == "seller" and rr.order.shop.owner_id == user.id
        note = payload.note.strip()
        if payload.action == "authorize":
            allowed = seller or user.role == "admin"
        elif payload.action == "ship":
            allowed = user.id == rr.customer_id
        else:
            allowed = seller
        if not allowed:
            raise ForbiddenError("Bạn không thể thực hiện bước trả hàng này.")

        rr_dom = ReturnMapper.to_domain(rr)
        now = utc_now()
        try:
            if payload.action == "authorize":
                rr_dom.authorize(note)
            elif payload.action == "ship":
                rr_dom.ship(note)
            else:
                rr_dom.receive(now)
        except DomainRuleError as exc:
            if exc.status_code == 409:
                raise ConflictError(exc.message, code=exc.code)
            raise ValidationAppError(exc.message, code=exc.code)

        rr.instructions = rr_dom.instructions
        rr.tracking = rr_dom.tracking
        rr.received_at = rr_dom.received_at
        rr.status = rr_dom.status
        self.repo.add_audit(
            actor_id=user.id,
            actor_role=user.role,
            action=f"return_{rr.status}",
            entity_type="return_request",
            entity_id=rr.id,
            detail_json=json.dumps({"note": note}, ensure_ascii=False),
        )
        self.db.commit()
        return build_return_out(self.repo.get_return(rr.id))

    def resolve_return(self, admin: User, return_id: int, payload: AdminReturnResolveRequest) -> ReturnRequestOut:
        begin_write(self.db, restart=True)
        try:
            rr = self.repo.get_return(return_id)
            if not rr:
                raise NotFoundError("Không tìm thấy yêu cầu trả hàng.")
            o = self.repo.get_order_by_id(rr.order_id)
            if rr.status in ("approved", "refunded", "rejected"):
                self.db.rollback()
                return build_return_out(rr)

            if rr.status == "shipped" or (payload.action == "approve_refund" and rr.status != "received"):
                raise ConflictError(
                    "Gian hàng cần xác nhận đã nhận kiện trả trước khi kiểm hàng.",
                    code="RETURN_NOT_RECEIVED",
                )
            if len(payload.inspection_note.strip()) < 3:
                raise ValidationAppError("Cần ghi rõ kết quả xử lý.")

            now = utc_now()
            rr.admin_inspection_note = payload.inspection_note.strip()
            rr.resolved_by = admin.id

            if payload.action == "approve_refund":
                if o.payment_status not in ("paid", "partially_refunded"):
                    raise ConflictError("Cần đối soát thu tiền trước khi hoàn.", code="PAYMENT_NOT_COLLECTED")

                if not rr.items:
                    # Safety fallback if a legacy return lacks ReturnItem rows
                    for oi in o.items:
                        ri = ReturnItem(return_request_id=rr.id, order_item_id=oi.id, quantity=oi.quantity, is_legacy=True)
                        self.repo.add(ri)
                    self.db.flush()
                    rr = self.repo.get_return(rr.id)

                valid_return_item_ids = {ri.order_item_id for ri in rr.items}
                inspect_map = {}
                if payload.items:
                    for item in payload.items:
                        if item.order_item_id in inspect_map:
                            raise ValidationAppError(
                                "Danh sách kiểm hàng chứa order_item_id trùng lặp.",
                                field_errors={"items": "Mỗi dòng sản phẩm trả chỉ được khai báo một lần."},
                            )
                        if item.order_item_id not in valid_return_item_ids:
                            raise ValidationAppError(
                                "Dòng sản phẩm kiểm hàng không thuộc yêu cầu trả hàng này.",
                                field_errors={"items": "order_item_id không thuộc yêu cầu trả hàng hiện tại."},
                            )
                        inspect_map[item.order_item_id] = item
                    if payload.item_condition is None and set(inspect_map.keys()) != valid_return_item_ids:
                        raise ValidationAppError(
                            "Cần nhập đầy đủ kết quả kiểm tra cho tất cả dòng hàng trong yêu cầu trả.",
                            field_errors={"items": "Thiếu kết quả kiểm hàng cho một số dòng trả."},
                        )

                approved_before_map = self.repo.returned_quantities_by_item(
                    o.id, statuses=APPROVED_OR_REFUNDED_RETURN_STATUSES
                )
                oi_dom_map = {
                    ri.order_item_id: CartOrderMapper.order_item_to_domain(
                        ri.order_item,
                        returned_qty=approved_before_map.get(ri.order_item_id, 0),
                    )
                    for ri in rr.items
                }
                succeeded_merch = self.repo.succeeded_merchandise_refunds(o.id)
                max_balance = max(0, max(0, o.subtotal - o.voucher_discount) - succeeded_merch)
                rr_dom = ReturnMapper.to_domain(
                    rr,
                    order_items_by_id=oi_dom_map,
                    approved_offset_by_item=approved_before_map,
                    max_refundable_balance=max_balance,
                )

                ri_rec_by_id = {ri.id: ri for ri in rr.items}
                try:
                    for ri_dom in rr_dom.items:
                        ri_rec = ri_rec_by_id[ri_dom.id]
                        if ri_dom.order_item_id in inspect_map:
                            inp = inspect_map[ri_dom.order_item_id]
                            good_qty = inp.good_quantity
                            ri_rec.inspection_note = inp.note
                        else:
                            if payload.item_condition not in ("good", "damaged"):
                                raise ValidationAppError("Vui lòng chọn tình trạng hàng kiểm tra (good/damaged).")
                            good_qty = ri_dom.quantity if payload.item_condition == "good" else 0
                            ri_rec.inspection_note = payload.inspection_note.strip()

                        ri_dom.inspect(good_qty)
                        if ri_dom.remaining_quantity() != 0:
                            raise ValidationAppError("Chưa hoàn tất kiểm tra đủ số lượng trên dòng hàng trả.")

                    overall_condition = rr_dom.summarize_inspected_condition()
                    total_refund = rr_dom.calculate_refund()
                except DomainRuleError as exc:
                    if exc.status_code == 409:
                        raise ConflictError(exc.message, code=exc.code)
                    raise ValidationAppError(exc.message, code=exc.code)

                for ri_dom in rr_dom.items:
                    ri_rec = ri_rec_by_id[ri_dom.id]
                    ri_rec.good_quantity = ri_dom.good_quantity
                    ri_rec.damaged_quantity = ri_dom.damaged_quantity
                    ri_rec.item_condition = ri_dom.item_condition
                    ri_rec.refund_amount = ri_dom.refund_amount

                rr.item_condition = overall_condition
                rr.refund_amount = total_refund

                # Restock ONLY good_quantity ONCE
                if rr.restock_done_at is None:
                    self.inventory.restock_good_items(
                        items=[(ri.order_item.variant_id, ri.good_quantity) for ri in rr.items if ri.good_quantity > 0],
                        actor_id=admin.id,
                        reason=f"Nhập lại tồn từ đơn trả hàng đạt chuẩn ({o.order_code}, yêu cầu #{rr.id})",
                        reference_type="return_restock",
                        reference_id=rr.id,
                    )
                    rr.restock_done_at = now

                refund_status = "failed" if payload.simulate_refund_failure else "succeeded"
                if refund_status == "succeeded":
                    rr.status = "refunded"
                    rr.refunded_at = now
                else:
                    rr.status = "approved"
                    rr.refunded_at = None

                refund_rec = Refund(
                    order_id=o.id,
                    payment_id=o.payment_record.id if o.payment_record else None,
                    return_request_id=rr.id,
                    amount=total_refund,
                    merchandise_amount=total_refund,
                    shipping_amount=0,
                    reason=f"Hoàn tiền kiểm hàng trả #{rr.id} ({rr.item_condition})",
                    trigger_type="customer_return",
                    status=refund_status,
                    attempt_count=1,
                    last_error="Cổng thanh toán hoàn tiền mô phỏng gặp lỗi tạm thời" if refund_status == "failed" else None,
                    processed_by=admin.id,
                    processed_at=now if refund_status == "succeeded" else None,
                )
                self.repo.add(refund_rec)
                self.db.flush()
                self.repo.add_audit(
                    actor_id=admin.id,
                    actor_role=admin.role,
                    action="refund_created",
                    entity_type="refund",
                    entity_id=refund_rec.id,
                    detail_json=json.dumps({"order_id": o.id, "return_request_id": rr.id, "status": refund_status, "amount": total_refund}),
                )

                o = self.repo.get_order_by_id(o.id)
                recompute_order_financial_and_return_state(o)

                if refund_status == "succeeded":
                    self.repo.add(
                        PaymentEvent(
                            order_id=o.id,
                            method=o.payment_method,
                            event_type="refund_completed",
                            amount=total_refund,
                            status=o.payment_status,
                            note=f"Hoàn tiền trả hàng #{rr.id} ({rr.item_condition}): {total_refund:,}đ".replace(",", "."),
                            actor_id=admin.id,
                        )
                    )
                else:
                    self.repo.add(
                        PaymentEvent(
                            order_id=o.id,
                            method=o.payment_method,
                            event_type="refund_failed",
                            amount=total_refund,
                            status=o.payment_status,
                            note=f"Chấp thuận hoàn tiền trả hàng #{rr.id} nhưng cổng hoàn tiền gặp lỗi — chờ Admin thử lại",
                            actor_id=admin.id,
                        )
                    )
            else:
                rr.status = "rejected"
                self.db.flush()
                o = self.repo.get_order_by_id(o.id)
                recompute_order_financial_and_return_state(o)

            self.repo.add_audit(
                actor_id=admin.id,
                actor_role=admin.role,
                action=f"return_{payload.action}",
                entity_type="return_request",
                entity_id=rr.id,
                detail_json=json.dumps(
                    {"condition": rr.item_condition, "refund_amount": rr.refund_amount, "note": payload.inspection_note},
                    ensure_ascii=False,
                ),
            )
            self.db.commit()
            return build_return_out(self.repo.get_return(rr.id))
        except Exception:
            self.db.rollback()
            raise
