import { Component } from 'react';
import {
  formatVND, formatVnDateTime, ORDER_STATUS_LABELS, PAYMENT_STATUS_LABELS,
  SETTLEMENT_STATUS_LABELS, SHIPMENT_STATUS_LABELS,
} from '@/lib/format';
import type { Order } from '@/types/api';
import type { SellerProps } from './SellerPortalPage';

const field = 'min-w-0 rounded-lg border border-bm-border px-3 py-2 bg-white';
const primary = 'px-4 py-2 rounded-lg text-xs font-semibold bm-btn-primary';
const steps: Record<string, [string, string]> = {
  placed: ['confirm', 'Xác nhận đơn'],
  confirmed: ['pack', 'Chuẩn bị / Đóng gói'],
  packing: ['handover', 'Bàn giao vận chuyển'],
};
const returnLabels: Record<string, string> = {
  requested: 'Chờ phản hồi', seller_responded: 'Đã phản hồi', authorized: 'Chờ khách gửi hàng',
  shipped: 'Khách đã gửi hàng', received: 'Đã nhận, chờ kiểm tra', refunded: 'Đã hoàn tiền', rejected: 'Đã từ chối',
};

class OrderDetail extends Component<{ order: Order }> {
  render() {
    const { order: o } = this.props;
    const a = o.shipping_address;
    const paid = o.settlement_status === 'settled';
    const cancelled = ['cancelled', 'returned'].includes(o.order_status);
    const timeline = [
      { date: o.created_at, label: 'Đặt hàng' },
      ...o.payment_events.map(e => ({
        date: e.created_at, label: (e.note || PAYMENT_STATUS_LABELS[e.status]?.label || 'Thanh toán') + ' · ' + formatVND(e.amount),
      })),
      ...o.shipment_events.map(e => ({ date: e.created_at, label: e.description })),
      ...(o.cod_collected_at ? [{ date: o.cod_collected_at, label: 'Đã thu tiền COD' }] : []),
      ...(o.cancelled_at ? [{ date: o.cancelled_at, label: 'Hủy đơn · ' + (o.cancel_reason ?? '') }] : []),
    ].sort((a, b) => Date.parse(a.date) - Date.parse(b.date));
    return (
      <div className="space-y-3 text-xs">
        <ul className="divide-y divide-bm-border">
          {o.items.map(i => <li key={i.id} className="flex justify-between flex-wrap gap-2 py-2">
            <span><strong>{i.product_name_snapshot}</strong> · {i.variant_name_snapshot} · SKU {i.sku_snapshot}</span>
            <span>{i.quantity} × {formatVND(i.unit_price_snapshot)} = <strong>{formatVND(i.line_total)}</strong></span>
          </li>)}
        </ul>
        <div className="grid gap-3 md:grid-cols-2 bg-bm-bg-soft p-3 rounded-lg leading-relaxed">
          <div>
            <p><strong>Người nhận</strong> · {a.recipient_name} · {a.phone}</p>
            <p>{[a.street_address, a.ward, a.district, a.province].filter(Boolean).join(', ')}</p>
            <p>Ghi chú: {o.note || 'Không có'}</p>
            <p>{SHIPMENT_STATUS_LABELS[o.shipment_status] ?? o.shipment_status}</p>
            <p>{o.payment_method === 'cod' ? 'COD' : 'Trực tuyến'} · {PAYMENT_STATUS_LABELS[o.payment_status]?.label ?? o.payment_status}</p>
            {o.payment_method === 'cod' && !cancelled && !o.cod_collected_at && o.payment_status === 'unpaid' &&
              <p>Cần thu hộ: {formatVND(o.total_amount)}</p>}
            {o.cancel_reason && <p>Lý do hủy: {o.cancel_reason}</p>}
          </div>
          <div>
            <p>Tiền hàng {formatVND(o.subtotal)} · Phí giao hàng {formatVND(o.shipping_fee)}</p>
            <p>Phí nền tảng {formatVND(o.platform_fee)}</p>
            <strong>{paid ? 'Đã nhận' : 'Dự kiến nhận'} {formatVND(cancelled && !paid ? 0 : o.seller_payout_amount)}</strong>
            <p>{o.payout_eligible ? SETTLEMENT_STATUS_LABELS.eligible : SETTLEMENT_STATUS_LABELS[o.settlement_status] ?? o.settlement_status}</p>
            {!paid && !cancelled && o.payout_available_at && <p>Mốc xét chi trả: {formatVnDateTime(o.payout_available_at)}</p>}
            {!paid && o.payout_block_reason && <p>{o.payout_block_reason}</p>}
          </div>
        </div>
        <details>
          <summary className="cursor-pointer font-medium">Lịch sử thanh toán và vận chuyển</summary>
          <ol>{timeline.map((event, i) => <li key={i} className="mt-2">{formatVnDateTime(event.date)} · {event.label}</li>)}</ol>
        </details>
      </div>
    );
  }
}

export class SellerOrders extends Component<SellerProps> {
  state = { status: '', search: '' };
  render() {
    const { orders, change } = this.props;
    const { search, status } = this.state;
    const term = search.trim().toLowerCase();
    const rows = orders.filter(o => (!status || status === o.order_status) && [
      o.order_code, o.customer_name, o.shipping_address.recipient_name, o.shipping_address.phone,
      ...o.items.flatMap(i => [i.sku_snapshot, i.product_name_snapshot]),
    ].some(s => s?.toLowerCase().includes(term)));
    return (
      <div className="space-y-3">
        <div className="flex gap-2 flex-wrap">
          <input className={field + ' flex-1'} type="search" aria-label="Tìm đơn hàng" placeholder="Mã đơn, khách hàng, điện thoại, SKU hoặc sản phẩm"
            value={search} onChange={e => this.setState({ search: e.target.value })} />
          <select className={field} aria-label="Trạng thái đơn" value={status} onChange={e => this.setState({ status: e.target.value })}>
            <option value="">Tất cả trạng thái</option>
            {Object.entries(ORDER_STATUS_LABELS).map(([key, value]) => <option value={key} key={key}>{value.label}</option>)}
          </select>
        </div>
        {!rows.length && <p>Không có đơn hàng phù hợp.</p>}
        {rows.map(o => {
          const st = ORDER_STATUS_LABELS[o.order_status];
          const step = steps[o.order_status];
          const path = 'seller/orders/' + o.id + '/';
          return (
            <article className="bm-card p-4 space-y-3" key={o.id}>
              <div className="flex flex-wrap gap-2 items-center">
                <strong className="text-bm-primary">{o.order_code}</strong>
                <span className="mr-auto">{o.customer_name} · {formatVnDateTime(o.created_at)}</span>
                <span className={'px-2 py-1 rounded-lg text-xs ' + st?.cls}>{st?.label ?? o.order_status}</span>
                <strong>{formatVND(o.total_amount)}</strong>
              </div>
              <OrderDetail order={o} />
              {step && <div className="flex flex-wrap gap-3 items-start">
                <button className={primary} onClick={() => change.mutate({
                  path: path + step[0], message: 'Đã cập nhật trạng thái xử lý đơn hàng.',
                })}>{step[1]}</button>
                <details className="text-xs flex-1">
                  <summary className="text-bm-sale cursor-pointer py-2">Từ chối đơn</summary>
                  <form className="flex gap-2 flex-wrap" onSubmit={e => {
                    e.preventDefault();
                    change.mutate({ path: path + 'reject', body: Object.fromEntries(new FormData(e.currentTarget)), message: 'Đã từ chối đơn hàng.' });
                  }}>
                    <input className={field + ' flex-1'} required name="reason" minLength={3} maxLength={300} placeholder="Lý do từ chối" aria-label="Lý do từ chối" />
                    <button className="rounded-lg bg-rose-700 text-white p-2">Xác nhận từ chối</button>
                  </form>
                </details>
              </div>}
            </article>
          );
        })}
      </div>
    );
  }
}

export class SellerReturns extends Component<SellerProps> {
  render() {
    const { orders, returns, change } = this.props;
    const byId = new Map(orders.map(o => [o.id, o]));
    return (
      <div className="space-y-3">
        {!returns.length && <p>Chưa có yêu cầu trả hàng nào.</p>}
        {returns.map(r => {
          const order = byId.get(r.order_id);
          const path = 'returns/' + r.id + '/progress';
          return (
            <article key={r.id} className="bm-card p-4 space-y-3">
              <div className="flex flex-wrap justify-between gap-2">
                <strong>Trả hàng #{r.id} · Đơn {r.order_code} · {order?.customer_name}</strong>
                <span>{formatVnDateTime(r.created_at)} · {returnLabels[r.status] ?? r.status}</span>
              </div>
              <p>Lý do: {r.reason}</p>
              {order && <OrderDetail order={order} />}
              <div className="flex flex-wrap gap-2">
                {r.evidence_images.filter(url => url.startsWith('/api/v1/evidence/')).map((url, i) => (
                  <a key={url} href={url} target="_blank" rel="noreferrer"><img src={url} alt={'Ảnh minh chứng ' + (i + 1)} className="size-20 rounded-lg object-cover" /></a>
                ))}
              </div>
              {r.seller_response && <p>Phản hồi ({formatVnDateTime(r.seller_responded_at)}): {r.seller_response}</p>}
              {r.instructions && <p>Hướng dẫn gửi trả: {r.instructions}</p>}
              {r.tracking && <p>Thông tin vận chuyển: {r.tracking}</p>}
              {r.admin_inspection_note && <p>Kết quả kiểm tra: {r.admin_inspection_note}</p>}
              {r.refunded_at && <p>Đã hoàn {formatVND(r.refund_amount)} · {formatVnDateTime(r.refunded_at)}</p>}
              {r.restock_done_at && <p>Đã nhập lại kho · {formatVnDateTime(r.restock_done_at)}</p>}
              {['requested', 'seller_responded'].includes(r.status) && <div className="grid gap-3 md:grid-cols-2">
                {[false, true].map(authorize => (
                  <form key={String(authorize)} className="space-y-2" onSubmit={e => {
                    e.preventDefault();
                    const form = e.currentTarget;
                    const note = new FormData(form).get('note');
                    change.mutate({
                      path: authorize ? path : 'seller/returns/' + r.id + '/respond',
                      body: authorize ? { action: 'authorize', note } : { response: note },
                      message: authorize ? 'Đã gửi hướng dẫn trả hàng.' : 'Đã gửi phản hồi.',
                      done: () => form.reset(),
                    });
                  }}>
                    <label>{authorize ? 'Địa chỉ nhận và hướng dẫn gửi trả' : 'Phản hồi khách hàng'}
                      <textarea name="note" required minLength={3} maxLength={1000} className={field + ' block w-full'} />
                    </label>
                    <button className={primary}>{authorize ? 'Đồng ý nhận hàng và gửi hướng dẫn' : 'Gửi phản hồi'}</button>
                  </form>
                ))}
              </div>}
              {r.status === 'shipped' && <button className={primary} onClick={() => {
                if (window.confirm('Bạn đã nhận kiện hàng trả về?')) {
                  change.mutate({ path, body: { action: 'receive', note: '' }, message: 'Đã xác nhận nhận hàng trả về.' });
                }
              }}>Xác nhận đã nhận hàng trả</button>}
            </article>
          );
        })}
      </div>
    );
  }
}
