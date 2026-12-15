import { useState, type ReactNode } from 'react';
import { formatVND, formatVnDateTime, ORDER_STATUS_LABELS, PAYMENT_STATUS_LABELS, SHIPMENT_STATUS_LABELS } from '@/lib/format';
import type { Order } from '@/types/api';

export function OrderLookup({ orders, children, initialPayment }: {
  orders: Order[]; children: (order: Order) => ReactNode; initialPayment: string;
}) {
  const [query, setQuery] = useState('');
  const [status, setStatus] = useState('');
  const [payment, setPayment] = useState(initialPayment);
  const [eligible, setEligible] = useState(false);
  const needle = query.trim().toLowerCase();
  const matches = orders.filter(o =>
    (!eligible || o.payout_eligible) && (!status || o.order_status === status) &&
    (!payment || o.payment_status === payment) &&
    (!needle || [o.order_code, o.customer_name, o.shop_name, o.shipping_address.phone, o.shipping_address.recipient_name]
      .some(value => value?.toLowerCase().includes(needle)))
  );
  return (
    <div className="space-y-3">
      <div className="bm-card p-3 flex flex-wrap gap-3 text-sm items-center">
        <input type="search" value={query} onChange={e => setQuery(e.target.value)}
          className="border rounded-lg p-2 min-w-0 flex-auto" aria-label="Tìm đơn hàng"
          placeholder="Mã đơn, khách hàng, SĐT, gian hàng" />
        <select aria-label="Trạng thái đơn" value={status} onChange={e => setStatus(e.target.value)} className="border rounded-lg p-2">
          <option value="">Mọi trạng thái đơn</option>
          {Object.entries(ORDER_STATUS_LABELS).map(([key, v]) => <option key={key} value={key}>{v.label}</option>)}
        </select>
        <select aria-label="Thanh toán" value={payment} onChange={e => setPayment(e.target.value)} className="border rounded-lg p-2">
          <option value="">Mọi thanh toán</option>
          {Object.entries(PAYMENT_STATUS_LABELS).map(([key, v]) => <option key={key} value={key}>{v.label}</option>)}
        </select>
        <label><input type="checkbox" checked={eligible} onChange={e => setEligible(e.target.checked)} /> Đủ điều kiện quyết toán</label>
        <button className="text-bm-primary" onClick={() => { setQuery(''); setStatus(''); setPayment(''); setEligible(false); }}>Xóa bộ lọc</button>
        <span role="status">{matches.length} / {orders.length} đơn</span>
      </div>
      {matches.map(children)}
    </div>
  );
}

export function OrderDetail({ order: o, original = false }: { order: Order; original?: boolean }) {
  const [open, setOpen] = useState(false);
  const a = o.shipping_address;
  return (
    <details onToggle={event => setOpen(event.currentTarget.open)}>
      <summary className="text-bm-primary font-semibold cursor-pointer">
        {original ? 'Đơn gốc ' + o.order_code + ' · ' + formatVND(o.total_amount) : 'Chi tiết đơn'} · {formatVnDateTime(o.created_at)}
      </summary>
      {open && <div className="bg-bm-bg-soft rounded-lg mt-2 p-3 space-y-2 break-words text-sm">
        <p>{o.customer_name} · {o.shop_name} · {ORDER_STATUS_LABELS[o.order_status]?.label ?? o.order_status}</p>
        <p>Người nhận {a.recipient_name} · {a.phone} · {[a.street_address, a.ward, a.district, a.province].filter(Boolean).join(', ')}</p>
        {o.note && <p>Ghi chú của khách · {o.note}</p>}
        {o.cancel_reason && <p>Hủy đơn · {o.cancel_reason}</p>}
        {o.items.map(i => <div key={i.id} className="flex gap-2 items-center border-t pt-2">
          {i.image_url_snapshot && <img loading="lazy" alt="" className="size-14 rounded object-contain" src={i.image_url_snapshot} />}
          <div>
            <strong>{i.product_name_snapshot}</strong> · {i.variant_name_snapshot} · {i.sku_snapshot}
            <p>{i.quantity} × {formatVND(i.unit_price_snapshot)} = {formatVND(i.line_total)}</p>
          </div>
        </div>)}
        <p>Tiền hàng {formatVND(o.subtotal)} · Vận chuyển {formatVND(o.shipping_fee)} · Tổng {formatVND(o.total_amount)}</p>
        <p>Phí sàn {formatVND(o.platform_fee)} · Phần của shop {formatVND(o.seller_payout_amount)}</p>
        <h4 className="font-bold">{o.payment_method.toUpperCase()} · {PAYMENT_STATUS_LABELS[o.payment_status]?.label ?? o.payment_status}</h4>
        {o.payment_events.map(e => <p key={e.id}>{formatVnDateTime(e.created_at)} · {e.event_type} · {formatVND(e.amount)} · {e.note}</p>)}
        <h4 className="font-bold">{SHIPMENT_STATUS_LABELS[o.shipment_status] ?? o.shipment_status}</h4>
        {o.shipment_events.map(e => <p key={e.id}>{formatVnDateTime(e.created_at)} · {e.description}</p>)}
        {o.return_request && <p>Trả hàng #{o.return_request.id} · {o.return_request.reason}</p>}
      </div>}
    </details>
  );
}

export function PayoutInfo({ order: o }: { order: Order }) {
  if (o.settlement_status === 'settled') return <p>Đã quyết toán · {formatVND(o.seller_payout_amount)}</p>;
  return <p className={o.payout_eligible ? 'text-emerald-700' : 'text-bm-text-muted'}>
    {o.payout_eligible ? 'Có thể quyết toán ' + formatVND(o.seller_payout_amount) : o.payout_block_reason || 'Chưa đủ điều kiện quyết toán'}
    {o.payout_available_at && ' · Hết hạn trả hàng ' + formatVnDateTime(o.payout_available_at)}
  </p>;
}
