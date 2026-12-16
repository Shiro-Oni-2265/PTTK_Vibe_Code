import { useState, type ReactNode } from 'react';
import {
  CUSTOMER_TIER_LABELS, formatVND, formatVnDateTime, ORDER_STATUS_LABELS,
  PAYMENT_STATUS_LABELS, RETURN_STATUS_LABELS, SHIPMENT_STATUS_LABELS,
} from '@/lib/format';
import type { Order } from '@/types/api';

export interface OrderLookupProps {
  orders: Order[];
  children: (order: Order) => ReactNode;
  query: string;
  onQueryChange: (v: string) => void;
  status: string;
  onStatusChange: (v: string) => void;
  payment: string;
  onPaymentChange: (v: string) => void;
  dateFrom: string;
  onDateFromChange: (v: string) => void;
  dateTo: string;
  onDateToChange: (v: string) => void;
  eligible: boolean;
  onEligibleChange: (v: boolean) => void;
  onReset: () => void;
  isFetching?: boolean;
}

export function OrderLookup({
  orders, children, query, onQueryChange, status, onStatusChange,
  payment, onPaymentChange, dateFrom, onDateFromChange, dateTo, onDateToChange,
  eligible, onEligibleChange, onReset, isFetching,
}: OrderLookupProps) {
  const needle = query.trim().toLowerCase();
  const matches = orders.filter(o =>
    (!eligible || o.payout_eligible) &&
    (!status || o.order_status === status) &&
    (!payment || o.payment_status === payment) &&
    (!needle || [o.order_code, o.customer_name, o.shop_name, o.checkout_group_id, o.shipping_address.phone, o.shipping_address.recipient_name]
      .some(value => value?.toLowerCase().includes(needle)))
  );
  return (
    <div className="space-y-3">
      <div className="bm-card p-3 flex flex-wrap gap-3 text-sm items-center">
        <input
          type="search"
          value={query}
          onChange={e => onQueryChange(e.target.value)}
          className="border border-bm-border rounded-lg p-2 min-w-[200px] flex-auto bg-white"
          aria-label="Tìm đơn hàng"
          placeholder="Mã đơn, gian hàng, mã nhóm thanh toán"
        />
        <select
          aria-label="Trạng thái đơn"
          value={status}
          onChange={e => onStatusChange(e.target.value)}
          className="border border-bm-border rounded-lg p-2 bg-white"
        >
          <option value="">Mọi trạng thái đơn</option>
          {Object.entries(ORDER_STATUS_LABELS).map(([key, v]) => <option key={key} value={key}>{v.label}</option>)}
        </select>
        <select
          aria-label="Thanh toán"
          value={payment}
          onChange={e => onPaymentChange(e.target.value)}
          className="border border-bm-border rounded-lg p-2 bg-white"
        >
          <option value="">Mọi thanh toán</option>
          {Object.entries(PAYMENT_STATUS_LABELS).map(([key, v]) => <option key={key} value={key}>{v.label}</option>)}
        </select>
        <input
          type="date"
          aria-label="Từ ngày"
          title="Từ ngày"
          value={dateFrom}
          onChange={e => onDateFromChange(e.target.value)}
          className="border border-bm-border rounded-lg p-2 bg-white"
        />
        <input
          type="date"
          aria-label="Đến ngày"
          title="Đến ngày"
          value={dateTo}
          onChange={e => onDateToChange(e.target.value)}
          className="border border-bm-border rounded-lg p-2 bg-white"
        />
        <label className="inline-flex items-center gap-1.5 text-xs font-medium text-bm-text">
          <input type="checkbox" checked={eligible} onChange={e => onEligibleChange(e.target.checked)} />
          Đủ điều kiện quyết toán
        </label>
        <button type="button" className="text-xs font-semibold text-bm-primary hover:underline" onClick={onReset}>
          Xóa bộ lọc
        </button>
        <span role="status" className="text-xs text-bm-text-muted ml-auto tabular-nums">
          {isFetching ? 'Đang lọc… ' : ''}{matches.length} / {orders.length} đơn
        </span>
      </div>
      {!matches.length && <p className="text-sm text-bm-text-muted py-4">Không có đơn hàng phù hợp bộ lọc.</p>}
      {matches.map(children)}
    </div>
  );
}

const attemptLabels: Record<string, string> = {
  paid: 'Thành công',
  failed: 'Thất bại',
  unknown: 'Chờ đối soát',
};

const refundStatusLabels: Record<string, string> = {
  succeeded: 'Đã hoàn tiền',
  failed: 'Hoàn tiền lỗi',
  pending: 'Đang chờ hoàn',
};

export function OrderDetail({ order: o, original = false }: { order: Order; original?: boolean }) {
  const [open, setOpen] = useState(false);
  const a = o.shipping_address;
  const tierInfo = CUSTOMER_TIER_LABELS[o.customer_tier_snapshot ?? 'new'];
  const voucherDiscount = o.voucher_discount ?? 0;
  const vipShipDiscount = o.vip_shipping_discount ?? 0;
  const baseShipFee = o.base_shipping_fee ?? (o.shipping_fee + vipShipDiscount);

  return (
    <details onToggle={event => setOpen(event.currentTarget.open)}>
      <summary className="text-bm-primary font-semibold cursor-pointer">
        {original ? `Đơn gốc ${o.order_code} · ${formatVND(o.total_amount)}` : 'Chi tiết đơn'} · {formatVnDateTime(o.created_at)}
      </summary>
      {open && (
        <div className="bg-bm-bg-soft rounded-lg mt-2 p-3 space-y-3 break-words text-xs">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-semibold text-bm-text">{o.customer_name} · {o.shop_name}</span>
            <span>· {ORDER_STATUS_LABELS[o.order_status]?.label ?? o.order_status}</span>
            {tierInfo && (
              <span className={`px-2 py-0.5 rounded-full border font-medium ${tierInfo.cls}`}>
                {tierInfo.label}
              </span>
            )}
            <span className="text-bm-text-muted">Nhóm: {o.checkout_group_id}</span>
          </div>

          <p>Người nhận: <strong>{a.recipient_name}</strong> · {a.phone} · {[a.street_address, a.ward, a.district, a.province].filter(Boolean).join(', ')}</p>
          {o.note && <p>Ghi chú của khách: {o.note}</p>}
          {o.cancel_reason && <p className="text-bm-sale">Lý do hủy: {o.cancel_reason}</p>}

          <div className="divide-y divide-bm-border border-y border-bm-border">
            {o.items.map(i => (
              <div key={i.id} className="flex gap-2 items-center py-2">
                {i.image_url_snapshot && <img loading="lazy" alt="" className="size-12 rounded object-contain bg-white" src={i.image_url_snapshot} />}
                <div className="flex-1 min-w-0">
                  <strong>{i.product_name_snapshot}</strong> · {i.variant_name_snapshot} · {i.sku_snapshot}
                  <p className="tabular-nums text-bm-text-muted">
                    {i.quantity} × {formatVND(i.unit_price_snapshot)} = <strong className="text-bm-text">{formatVND(i.line_total)}</strong>
                    {(i.allocated_voucher_discount ?? 0) > 0 && ` (Giảm voucher: -${formatVND(i.allocated_voucher_discount)})`}
                    {(i.returned_qty ?? 0) > 0 && ` · Đã trả: ${i.returned_qty}`}
                  </p>
                </div>
              </div>
            ))}
          </div>

          <div className="grid gap-3 md:grid-cols-2 bg-white rounded-lg p-3 border border-bm-border tabular-nums">
            <div className="space-y-1">
              <h4 className="font-bold text-bm-text">Chi tiết thanh toán</h4>
              <p>Tiền hàng: {formatVND(o.subtotal)}</p>
              {voucherDiscount > 0 && (
                <p className="text-emerald-700">
                  Voucher shop {o.voucher_code_snapshot ? `(${o.voucher_code_snapshot})` : ''}: -{formatVND(voucherDiscount)}
                </p>
              )}
              <p>Phí vận chuyển gốc: {formatVND(baseShipFee)}</p>
              {vipShipDiscount > 0 && (
                <p className="text-emerald-700">Ưu đãi vận chuyển VIP: -{formatVND(vipShipDiscount)}</p>
              )}
              <p>Phí vận chuyển khách trả: {formatVND(o.shipping_fee)}</p>
              <p className="font-bold text-bm-text">Tổng thanh toán: {formatVND(o.total_amount)}</p>
            </div>
            <div className="space-y-1">
              <h4 className="font-bold text-bm-text">Đối soát & Vận chuyển</h4>
              <p>Tiền hàng ròng hiện tại: {formatVND(o.net_merchandise_amount ?? Math.max(0, o.subtotal - voucherDiscount - (o.refunded_merchandise_amount ?? 0)))}</p>
              {(o.refunded_amount ?? 0) > 0 && (
                <p className="text-bm-sale">Đã hoàn thành công: {formatVND(o.refunded_amount)} (Hàng: {formatVND(o.refunded_merchandise_amount ?? 0)} · Ship: {formatVND(o.refunded_shipping_amount ?? 0)})</p>
              )}
              {(o.failed_refund_amount ?? 0) > 0 && (
                <p className="text-amber-800 font-semibold">Khoản hoàn đang lỗi/chờ thử lại: {formatVND(o.failed_refund_amount)}</p>
              )}
              <p>Phí sàn (5% hàng ròng): {formatVND(o.platform_fee)}</p>
              <p className="font-bold text-bm-text">Phần của gian hàng: {formatVND(o.seller_payout_amount)}</p>
              <p>Phương thức: {o.payment_method.toUpperCase()} · {PAYMENT_STATUS_LABELS[o.payment_status]?.label ?? o.payment_status}</p>
              {o.payment_expires_at && o.payment_status !== 'paid' && (
                <p className="text-amber-800">Hạn thử thanh toán lại: {formatVnDateTime(o.payment_expires_at)}</p>
              )}
              {o.shipment && (
                <p>
                  Đơn vị vận chuyển: {o.shipment.carrier}
                  {o.shipment.tracking_code ? ` · Mã vận đơn: ${o.shipment.tracking_code}` : ''}
                  {o.shipment.delivery_attempts > 0 ? ` · Số lần giao: ${o.shipment.delivery_attempts}` : ''}
                </p>
              )}
              {o.shipment?.return_received_at && (
                <p>
                  Nhận kiện chuyển hoàn: {formatVnDateTime(o.shipment.return_received_at)}
                  {o.shipment.return_inspected_good_qty != null ? ` · Đạt chuẩn: ${o.shipment.return_inspected_good_qty}` : ''}
                  {o.shipment.return_inspection_note ? ` (${o.shipment.return_inspection_note})` : ''}
                </p>
              )}
            </div>
          </div>

          <div className="grid gap-3 md:grid-cols-2">
            <div className="space-y-1">
              <h4 className="font-bold text-bm-text">Lịch sử thanh toán</h4>
              {(o.payment_attempts?.length ?? 0) > 0 && (
                <div className="space-y-1 mb-1">
                  {o.payment_attempts!.map(att => (
                    <p key={att.id} className="text-bm-text-muted">
                      Lần thử #{att.attempt_number}: <strong>{attemptLabels[att.outcome] ?? att.outcome}</strong> · {formatVND(att.amount)}
                      {att.note ? ` · ${att.note}` : ''} ({formatVnDateTime(att.created_at)})
                    </p>
                  ))}
                </div>
              )}
              {o.payment_events.map(e => {
                const ok = e.is_successful ?? ['paid', 'refunded', 'partially_refunded'].includes(e.status);
                return (
                  <p key={e.id} className={ok ? 'text-emerald-800' : 'text-bm-text-muted'}>
                    {formatVnDateTime(e.created_at)} · {e.event_type} · {formatVND(e.amount)} {e.note ? `· ${e.note}` : ''}
                    {ok ? ' · [Thành công]' : ''}
                  </p>
                );
              })}
              {!o.payment_events.length && !(o.payment_attempts?.length) && <p className="text-bm-text-muted">Chưa có giao dịch.</p>}
            </div>

            <div className="space-y-1">
              <h4 className="font-bold text-bm-text">Vận chuyển: {SHIPMENT_STATUS_LABELS[o.shipment_status] ?? o.shipment_status}</h4>
              {o.shipment_events.map(e => (
                <p key={e.id} className="text-bm-text-muted">
                  {formatVnDateTime(e.created_at)} · {e.description}
                  {e.tracking_code ? ` [${e.tracking_code}]` : ''}
                </p>
              ))}
              {!o.shipment_events.length && <p className="text-bm-text-muted">Chưa có cập nhật vận chuyển.</p>}
            </div>
          </div>

          {(o.return_requests?.length ?? 0) > 0 ? (
            <div className="space-y-1">
              <h4 className="font-bold text-bm-text">Yêu cầu trả hàng ({o.return_requests!.length})</h4>
              {o.return_requests!.map(rr => (
                <p key={rr.id}>
                  Trả hàng #{rr.id} · {RETURN_STATUS_LABELS[rr.status] ?? rr.status}
                  {rr.received_at ? ` · Nhận hàng: ${formatVnDateTime(rr.received_at)}` : ''}
                  {rr.refund_status ? ` (Hoàn tiền: ${refundStatusLabels[rr.refund_status] ?? rr.refund_status})` : ''}
                  {' · '}Giá trị {formatVND(rr.refund_amount)} · {rr.reason}
                </p>
              ))}
            </div>
          ) : o.return_request && (
            <p>Trả hàng #{o.return_request.id} · {o.return_request.reason}</p>
          )}

          {(o.refunds?.length ?? 0) > 0 && (
            <div className="space-y-1">
              <h4 className="font-bold text-bm-text">Khoản hoàn tiền ({o.refunds!.length})</h4>
              {o.refunds!.map(rf => (
                <p key={rf.id} className="tabular-nums">
                  Hoàn #{rf.id} · {formatVND(rf.amount)} · {refundStatusLabels[rf.status] ?? rf.status}
                  {rf.last_error ? ` · Lỗi: ${rf.last_error}` : ''}
                </p>
              ))}
            </div>
          )}
        </div>
      )}
    </details>
  );
}

export function PayoutInfo({ order: o }: { order: Order }) {
  if (o.settlement_status === 'settled') {
    return <p className="text-emerald-700 font-medium tabular-nums">Đã quyết toán · {formatVND(o.seller_payout_amount)}</p>;
  }
  return (
    <p className={`tabular-nums ${o.payout_eligible ? 'text-emerald-700 font-medium' : 'text-bm-text-muted'}`}>
      {o.payout_eligible ? `Có thể quyết toán ${formatVND(o.seller_payout_amount)}` : o.payout_block_reason || 'Chưa đủ điều kiện quyết toán'}
      {o.payout_available_at && ` · Hết hạn trả hàng ${formatVnDateTime(o.payout_available_at)}`}
    </p>
  );
}
