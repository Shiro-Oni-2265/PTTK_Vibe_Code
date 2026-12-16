import { Component, type FormEvent } from 'react';
import {
  CUSTOMER_TIER_LABELS, formatVND, formatVnDateTime, matchesVnDateRange, ORDER_STATUS_LABELS, PAYMENT_STATUS_LABELS,
  SETTLEMENT_STATUS_LABELS, SHIPMENT_STATUS_LABELS,
} from '@/lib/format';
import type { Order } from '@/types/api';
import type { SellerProps } from './SellerPortalPage';

const field = 'min-w-0 rounded-lg border border-bm-border px-3 py-2 bg-white text-sm';
const primary = 'px-4 py-2 rounded-lg text-xs font-semibold bm-btn-primary disabled:opacity-50';
const steps: Record<string, [string, string]> = {
  placed: ['confirm', 'Xác nhận đơn'],
  confirmed: ['pack', 'Chuẩn bị / Đóng gói'],
  packing: ['handover', 'Bàn giao vận chuyển'],
};
const returnLabels: Record<string, string> = {
  requested: 'Chờ phản hồi',
  seller_responded: 'Đã phản hồi',
  authorized: 'Chờ khách gửi hàng',
  shipped: 'Khách đã gửi hàng',
  received: 'Đã nhận, chờ kiểm tra',
  approved: 'Đã duyệt, chờ hoàn tiền',
  refunded: 'Đã hoàn tiền',
  rejected: 'Đã từ chối',
};

class OrderDetail extends Component<{ order: Order }> {
  render() {
    const { order: o } = this.props;
    const a = o.shipping_address;
    const paid = o.settlement_status === 'settled';
    const cancelled = ['cancelled', 'returned'].includes(o.order_status);
    const tierInfo = CUSTOMER_TIER_LABELS[o.customer_tier_snapshot ?? 'new'];
    const voucherDiscount = o.voucher_discount ?? 0;
    const vipShipDiscount = o.vip_shipping_discount ?? 0;

    const timeline = [
      { date: o.created_at, label: 'Đặt hàng' },
      ...o.payment_events.map(e => ({
        date: e.created_at,
        label: (e.note || PAYMENT_STATUS_LABELS[e.status]?.label || 'Thanh toán') + ' · ' + formatVND(e.amount),
      })),
      ...o.shipment_events.map(e => ({
        date: e.created_at,
        label: e.description + (e.tracking_code ? ` [${e.tracking_code}]` : ''),
      })),
      ...(o.cod_collected_at ? [{ date: o.cod_collected_at, label: 'Đã thu tiền COD' }] : []),
      ...(o.cancelled_at ? [{ date: o.cancelled_at, label: 'Hủy đơn · ' + (o.cancel_reason ?? '') }] : []),
    ].sort((x, y) => Date.parse(x.date) - Date.parse(y.date));

    return (
      <div className="space-y-3 text-xs">
        <ul className="divide-y divide-bm-border">
          {o.items.map(i => (
            <li key={i.id} className="flex justify-between flex-wrap gap-2 py-2">
              <span><strong>{i.product_name_snapshot}</strong> · {i.variant_name_snapshot} · SKU {i.sku_snapshot}</span>
              <span className="tabular-nums">
                {i.quantity} × {formatVND(i.unit_price_snapshot)} = <strong>{formatVND(i.line_total)}</strong>
                {(i.returned_qty ?? 0) > 0 && ` (Đã trả: ${i.returned_qty})`}
              </span>
            </li>
          ))}
        </ul>
        <div className="grid gap-3 md:grid-cols-2 bg-bm-bg-soft p-3 rounded-lg leading-relaxed">
          <div className="space-y-0.5">
            <p>
              <strong>Người nhận</strong> · {a.recipient_name} · {a.phone}
              {tierInfo && <span className="ml-2 font-medium text-bm-primary">({tierInfo.label})</span>}
            </p>
            <p>{[a.street_address, a.ward, a.district, a.province].filter(Boolean).join(', ')}</p>
            <p>Ghi chú: {o.note || 'Không có'}</p>
            <p>
              Vận chuyển: <strong>{SHIPMENT_STATUS_LABELS[o.shipment_status] ?? o.shipment_status}</strong>
              {o.shipment?.tracking_code && ` · Mã vận đơn: ${o.shipment.tracking_code}`}
              {(o.shipment?.delivery_attempts ?? 0) > 0 && ` · Đã thử giao ${o.shipment!.delivery_attempts} lần`}
            </p>
            <p>{o.payment_method === 'cod' ? 'COD' : 'Trực tuyến'} · {PAYMENT_STATUS_LABELS[o.payment_status]?.label ?? o.payment_status}</p>
            {o.payment_method === 'cod' && !cancelled && !o.cod_collected_at && o.payment_status === 'unpaid' && (
              <p className="tabular-nums">Cần thu hộ: <strong>{formatVND(o.total_amount)}</strong></p>
            )}
            {o.cancel_reason && <p className="text-bm-sale">Lý do hủy: {o.cancel_reason}</p>}
          </div>
          <div className="space-y-0.5 tabular-nums">
            <p>
              Tiền hàng {formatVND(o.subtotal)}
              {voucherDiscount > 0 && ` · Voucher shop${o.voucher_code_snapshot ? ` (${o.voucher_code_snapshot})` : ''}: -${formatVND(voucherDiscount)}`}
            </p>
            <p>
              Phí giao hàng khách trả: {formatVND(o.shipping_fee)}
              {vipShipDiscount > 0 && ` (VIP được sàn trợ giá ${formatVND(vipShipDiscount)})`}
            </p>
            <p>Phí nền tảng (5% hàng ròng): {formatVND(o.platform_fee)}</p>
            <strong>{paid ? 'Đã nhận' : 'Dự kiến nhận'} {formatVND(cancelled && !paid ? 0 : o.seller_payout_amount)}</strong>
            <p>{o.payout_eligible ? SETTLEMENT_STATUS_LABELS.eligible : SETTLEMENT_STATUS_LABELS[o.settlement_status] ?? o.settlement_status}</p>
            {!paid && !cancelled && o.payout_available_at && <p>Mốc xét chi trả: {formatVnDateTime(o.payout_available_at)}</p>}
            {!paid && o.payout_block_reason && <p className="text-bm-text-muted">{o.payout_block_reason}</p>}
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

class FailedReturnInspection extends Component<{ order: Order; change: SellerProps['change'] }> {
  state: { goodMap: Record<number, number>; note: string };

  constructor(props: { order: Order; change: SellerProps['change'] }) {
    super(props);
    const goodMap: Record<number, number> = {};
    for (const item of props.order.items) {
      goodMap[item.id] = item.quantity;
    }
    this.state = {
      goodMap,
      note: 'Gian hàng đã nhận và kiểm kiện chuyển hoàn',
    };
  }

  submitInspection(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const { order: o, change } = this.props;
    change.mutate({
      path: `seller/orders/${o.id}/receive-failed-return`,
      method: 'POST',
      body: {
        items: o.items.map(it => ({
          order_item_id: it.id,
          good_quantity: this.state.goodMap[it.id] ?? it.quantity,
        })),
        note: this.state.note.trim(),
      },
      message: `Đã nhận và kiểm kiện chuyển hoàn cho đơn ${o.order_code}.`,
    });
  }

  render() {
    const { order: o } = this.props;
    const { goodMap, note } = this.state;
    return (
      <form onSubmit={e => this.submitInspection(e)} className="rounded-xl border border-amber-200 bg-amber-50/70 p-3 space-y-2.5 text-xs">
        <h4 className="font-bold text-amber-950">Nhận &amp; kiểm kiện chuyển hoàn (giao thất bại)</h4>
        <p className="text-amber-900">
          Nhập số lượng đạt chuẩn cho từng sản phẩm trước khi hệ thống nhập lại tồn kho và hoàn tiền đơn trả trước (nếu có).
        </p>
        <div className="space-y-1.5">
          {o.items.map(it => (
            <div key={it.id} className="flex flex-wrap items-center justify-between gap-2 bg-white rounded-lg px-2.5 py-1.5 border border-amber-200">
              <span><strong>{it.product_name_snapshot}</strong> ({it.variant_name_snapshot} · {it.sku_snapshot}) · Giao đi: {it.quantity}</span>
              <label className="inline-flex items-center gap-1.5 font-medium">
                SL đạt chuẩn:
                <input
                  type="number"
                  min={0}
                  max={it.quantity}
                  required
                  className="w-20 rounded border border-bm-border px-2 py-1 tabular-nums"
                  value={goodMap[it.id] ?? it.quantity}
                  onChange={e => {
                    const val = Math.max(0, Math.min(it.quantity, Number(e.target.value) || 0));
                    this.setState({ goodMap: { ...goodMap, [it.id]: val } });
                  }}
                />
              </label>
            </div>
          ))}
        </div>
        <label className="block font-medium text-amber-950">
          Ghi chú kiểm hàng chuyển hoàn
          <input
            type="text"
            required
            minLength={3}
            maxLength={400}
            className="block w-full mt-1 rounded-lg border border-bm-border px-2.5 py-1.5 bg-white"
            value={note}
            onChange={e => this.setState({ note: e.target.value })}
          />
        </label>
        <button className={primary}>Xác nhận nhận &amp; kiểm kiện hoàn</button>
      </form>
    );
  }
}

export class SellerOrders extends Component<SellerProps> {
  state: { trackingByOrder: Record<number, string> } = { trackingByOrder: {} };

  render() {
    const {
      orders, change, query, setQuery, statusFilter, setStatusFilter,
      dateFrom, setDateFrom, dateTo, setDateTo, focusId, clearFilters,
    } = this.props;
    const term = query.trim().toLowerCase();
    const rows = orders.filter(o =>
      (!statusFilter || statusFilter === o.order_status) &&
      matchesVnDateRange(o.created_at, dateFrom, dateTo) &&
      (!term || [
        o.order_code, o.customer_name, o.shipping_address.recipient_name, o.shipping_address.phone,
        o.shipment?.tracking_code ?? '',
        ...o.items.flatMap(i => [i.sku_snapshot, i.product_name_snapshot]),
      ].some(s => s?.toLowerCase().includes(term)))
    );

    return (
      <div className="space-y-3">
        <div className="bm-card p-3 flex gap-2 flex-wrap items-center">
          <input
            className={field + ' flex-1 min-w-[200px]'}
            type="search"
            aria-label="Tìm đơn hàng"
            placeholder="Mã đơn, khách hàng, điện thoại, vận đơn, SKU"
            value={query}
            onChange={e => setQuery(e.target.value)}
          />
          <select
            className={field}
            aria-label="Trạng thái đơn"
            value={statusFilter}
            onChange={e => setStatusFilter(e.target.value)}
          >
            <option value="">Tất cả trạng thái</option>
            {Object.entries(ORDER_STATUS_LABELS).map(([key, value]) => <option value={key} key={key}>{value.label}</option>)}
          </select>
          <input
            type="date"
            aria-label="Từ ngày"
            value={dateFrom}
            onChange={e => setDateFrom(e.target.value)}
            className={field}
          />
          <input
            type="date"
            aria-label="Đến ngày"
            value={dateTo}
            onChange={e => setDateTo(e.target.value)}
            className={field}
          />
          {(query || statusFilter || dateFrom || dateTo || focusId) && (
            <button type="button" className="text-xs font-semibold text-bm-primary hover:underline px-2" onClick={clearFilters}>
              Xóa bộ lọc
            </button>
          )}
        </div>

        {!rows.length && <p className="text-xs text-bm-text-muted">Không có đơn hàng phù hợp.</p>}
        {rows.map(o => {
          const st = ORDER_STATUS_LABELS[o.order_status];
          const step = steps[o.order_status];
          const path = 'seller/orders/' + o.id + '/';
          const needsTracking = o.order_status === 'confirmed' || o.order_status === 'packing';
          const trackingVal = this.state.trackingByOrder[o.id] ?? o.shipment?.tracking_code ?? '';

          return (
            <article
              className={`bm-card p-4 space-y-3 ${focusId === String(o.id) ? 'border-bm-primary ring-2 ring-bm-primary/20' : ''}`}
              key={o.id}
            >
              <div className="flex flex-wrap gap-2 items-center">
                <strong className="text-bm-primary">{o.order_code}</strong>
                <span className="mr-auto text-xs text-bm-text-muted">{o.customer_name} · {formatVnDateTime(o.created_at)}</span>
                <span className={'px-2 py-1 rounded-lg text-xs border font-semibold ' + (st?.cls ?? 'bg-slate-100')}>{st?.label ?? o.order_status}</span>
                <strong className="tabular-nums">{formatVND(o.total_amount)}</strong>
              </div>
              <OrderDetail order={o} />

              {step && (
                <div className="flex flex-wrap gap-2 items-center pt-1">
                  {needsTracking && (
                    <input
                      type="text"
                      maxLength={80}
                      aria-label={`Mã vận đơn ${o.order_code}`}
                      placeholder="Mã vận đơn (tùy chọn)"
                      className={field + ' w-52 text-xs'}
                      value={trackingVal}
                      onChange={e => this.setState({
                        trackingByOrder: { ...this.state.trackingByOrder, [o.id]: e.target.value },
                      })}
                    />
                  )}
                  <button
                    type="button"
                    className={primary}
                    onClick={() => change.mutate({
                      path: path + step[0],
                      body: needsTracking && trackingVal.trim() ? { tracking_code: trackingVal.trim() } : undefined,
                      message: 'Đã cập nhật trạng thái xử lý đơn hàng.',
                    })}
                  >
                    {step[1]}
                  </button>
                  <details className="text-xs flex-1 min-w-[220px]">
                    <summary className="text-bm-sale cursor-pointer py-2 font-medium">Từ chối đơn</summary>
                    <form className="flex gap-2 flex-wrap mt-1" onSubmit={e => {
                      e.preventDefault();
                      change.mutate({ path: path + 'reject', body: Object.fromEntries(new FormData(e.currentTarget)), message: 'Đã từ chối đơn hàng.' });
                    }}>
                      <input className={field + ' flex-1 text-xs'} required name="reason" minLength={3} maxLength={300} placeholder="Lý do từ chối" aria-label="Lý do từ chối" />
                      <button className="rounded-lg bg-rose-700 text-white px-3 py-2 text-xs font-semibold">Xác nhận từ chối</button>
                    </form>
                  </details>
                </div>
              )}

              {o.shipment_status === 'returning_to_seller' && (
                <FailedReturnInspection key={o.id + o.shipment_status} order={o} change={change} />
              )}
            </article>
          );
        })}
      </div>
    );
  }
}

export class SellerReturns extends Component<SellerProps> {
  render() {
    const {
      orders, returns, change, query, setQuery, statusFilter, setStatusFilter, focusId, clearFilters,
    } = this.props;
    const byId = new Map(orders.map(o => [o.id, o]));
    const term = query.trim().toLowerCase();
    const filtered = returns.filter(r =>
      (!statusFilter || r.status === statusFilter) &&
      (!term || [r.order_code ?? '', r.reason, r.tracking ?? ''].some(s => s.toLowerCase().includes(term)))
    );

    return (
      <div className="space-y-3">
        <div className="bm-card p-3 flex flex-wrap gap-2 items-center">
          <input
            className={field + ' flex-1 min-w-[200px]'}
            type="search"
            aria-label="Tìm yêu cầu trả hàng"
            placeholder="Mã đơn, vận đơn gửi trả, lý do"
            value={query}
            onChange={e => setQuery(e.target.value)}
          />
          <select
            className={field}
            aria-label="Trạng thái trả hàng"
            value={statusFilter}
            onChange={e => setStatusFilter(e.target.value)}
          >
            <option value="">Tất cả trạng thái</option>
            {Object.entries(returnLabels).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
          </select>
          {(query || statusFilter || focusId) && (
            <button type="button" className="text-xs font-semibold text-bm-primary hover:underline px-2" onClick={clearFilters}>
              Xóa bộ lọc
            </button>
          )}
        </div>

        {!filtered.length && <p className="text-xs text-bm-text-muted">Chưa có yêu cầu trả hàng nào.</p>}
        {filtered.map(r => {
          const order = byId.get(r.order_id);
          const path = 'returns/' + r.id + '/progress';
          const items = r.items ?? [];
          return (
            <article
              key={r.id}
              className={`bm-card p-4 space-y-3 ${focusId === String(r.id) ? 'border-bm-primary ring-2 ring-bm-primary/20' : ''}`}
            >
              <div className="flex flex-wrap justify-between gap-2 text-xs">
                <strong className="text-sm">Trả hàng #{r.id} · Đơn {r.order_code} · {order?.customer_name}</strong>
                <span>{formatVnDateTime(r.created_at)} · <strong>{returnLabels[r.status] ?? r.status}</strong></span>
              </div>
              <p className="text-xs">Lý do: {r.reason}</p>

              {items.length > 0 && (
                <ul className="rounded-lg bg-bm-bg-soft p-2.5 text-xs divide-y divide-bm-border">
                  {items.map(it => (
                    <li key={it.id} className="py-1 flex flex-wrap justify-between gap-2">
                      <span>{it.product_name_snapshot} · {it.variant_name_snapshot} ({it.sku_snapshot})</span>
                      <span className="tabular-nums font-medium">SL trả: {it.quantity} · Dự kiến/hoàn: {formatVND(it.refund_amount)}</span>
                    </li>
                  ))}
                </ul>
              )}

              {order && <OrderDetail order={order} />}
              <div className="flex flex-wrap gap-2">
                {r.evidence_images.filter(url => url.startsWith('/api/v1/evidence/')).map((url, i) => (
                  <a key={url} href={url} target="_blank" rel="noreferrer">
                    <img src={url} alt={'Ảnh minh chứng ' + (i + 1)} className="size-20 rounded-lg object-cover border border-bm-border" />
                  </a>
                ))}
              </div>
              {r.seller_response && <p className="text-xs">Phản hồi ({formatVnDateTime(r.seller_responded_at)}): {r.seller_response}</p>}
              {r.instructions && <p className="text-xs">Hướng dẫn gửi trả: {r.instructions}</p>}
              {r.tracking && <p className="text-xs">Thông tin vận chuyển: {r.tracking}</p>}
              {r.received_at && <p className="text-xs text-emerald-800 font-medium">Đã nhận kiện hàng trả lúc: {formatVnDateTime(r.received_at)}</p>}
              {r.admin_inspection_note && <p className="text-xs">Kết quả kiểm tra: {r.admin_inspection_note}</p>}
              {r.refunded_at && <p className="text-xs font-medium text-emerald-800 tabular-nums">Đã hoàn {formatVND(r.refund_amount)} · {formatVnDateTime(r.refunded_at)}</p>}
              {r.restock_done_at && <p className="text-xs text-bm-text-muted">Đã nhập lại kho · {formatVnDateTime(r.restock_done_at)}</p>}
              {['requested', 'seller_responded'].includes(r.status) && (
                <div className="grid gap-3 md:grid-cols-2">
                  {[false, true].map(authorize => (
                    <form key={String(authorize)} className="space-y-2 text-xs" onSubmit={e => {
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
                      <label className="block font-medium">
                        {authorize ? 'Địa chỉ nhận và hướng dẫn gửi trả' : 'Phản hồi khách hàng'}
                        <textarea name="note" required minLength={3} maxLength={1000} className={field + ' block w-full mt-1'} />
                      </label>
                      <button className={primary}>{authorize ? 'Đồng ý nhận hàng và gửi hướng dẫn' : 'Gửi phản hồi'}</button>
                    </form>
                  ))}
                </div>
              )}
              {r.status === 'shipped' && (
                <button type="button" className={primary} onClick={() => {
                  if (window.confirm('Bạn đã nhận kiện hàng trả về?')) {
                    change.mutate({ path, body: { action: 'receive', note: '' }, message: 'Đã xác nhận nhận hàng trả về.' });
                  }
                }}>
                  Xác nhận đã nhận hàng trả
                </button>
              )}
            </article>
          );
        })}
      </div>
    );
  }
}

export class SellerSettlements extends Component<SellerProps> {
  render() {
    const { settlements, query, setQuery, dateFrom, setDateFrom, dateTo, setDateTo, focusId, clearFilters } = this.props;
    if (!settlements) return null;
    const term = query.trim().toLowerCase();

    const settledRows = settlements.settlements.filter(s =>
      matchesVnDateRange(s.settled_at, dateFrom, dateTo) &&
      (!term || s.order_code.toLowerCase().includes(term) || (s.note ?? '').toLowerCase().includes(term))
    );
    const pendingRows = settlements.pending_orders.filter(po =>
      (!term || po.order_code.toLowerCase().includes(term) || (po.block_reason ?? '').toLowerCase().includes(term))
    );

    return (
      <div className="space-y-4">
        <div className="portal-stats">
          <div className="bm-card p-4">
            <p className="text-xs text-bm-text-muted">Tổng tiền đã quyết toán</p>
            <p className="text-xl font-bold mt-1 text-emerald-700 tabular-nums">{formatVND(settlements.settled_total)}</p>
          </div>
          <div className="bm-card p-4">
            <p className="text-xs text-bm-text-muted">Phí nền tảng 5% đã khấu trừ</p>
            <p className="text-xl font-bold mt-1 text-bm-sale tabular-nums">{formatVND(settlements.platform_fee_total)}</p>
          </div>
          <div className="bm-card p-4 sm:col-span-2">
            <p className="text-xs text-bm-text-muted">Đủ điều kiện chờ quyết toán (ước tính thực nhận)</p>
            <p className="text-xl font-bold mt-1 text-bm-primary tabular-nums">{formatVND(settlements.pending_estimated_total)}</p>
          </div>
        </div>

        <div className="bm-card p-3 flex flex-wrap gap-2 items-center">
          <input
            className={field + ' flex-1 min-w-[200px]'}
            type="search"
            aria-label="Tìm đối soát theo mã đơn"
            placeholder="Tìm theo mã đơn hàng hoặc ghi chú"
            value={query}
            onChange={e => setQuery(e.target.value)}
          />
          <input type="date" aria-label="Từ ngày" value={dateFrom} onChange={e => setDateFrom(e.target.value)} className={field} />
          <input type="date" aria-label="Đến ngày" value={dateTo} onChange={e => setDateTo(e.target.value)} className={field} />
          {(query || dateFrom || dateTo || focusId) && (
            <button type="button" className="text-xs font-semibold text-bm-primary hover:underline px-2" onClick={clearFilters}>
              Xóa bộ lọc
            </button>
          )}
        </div>

        <div className="bm-card p-4 space-y-2 overflow-x-auto">
          <h2 className="font-bold text-sm">Lịch sử quyết toán đã chi trả ({settledRows.length})</h2>
          {!settledRows.length ? (
            <p className="text-xs text-bm-text-muted">Chưa có giao dịch quyết toán nào.</p>
          ) : (
            <table className="w-full text-xs text-left tabular-nums">
              <thead>
                <tr className="text-bm-text-muted border-b border-bm-border">
                  <th className="py-2 pr-3">Mã đơn</th>
                  <th className="py-2 pr-3">Doanh thu hàng ròng</th>
                  <th className="py-2 pr-3">Phí nền tảng 5%</th>
                  <th className="py-2 pr-3">Thực nhận (Payout)</th>
                  <th className="py-2 pr-3">Ngày quyết toán</th>
                  <th className="py-2">Ghi chú</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-bm-border">
                {settledRows.map(s => (
                  <tr key={s.id} className={focusId === String(s.order_id) ? 'bg-bm-bg-soft' : ''}>
                    <td className="py-2 pr-3 font-semibold text-bm-primary">{s.order_code}</td>
                    <td className="py-2 pr-3">{formatVND(s.gross_amount)}</td>
                    <td className="py-2 pr-3 text-bm-sale">-{formatVND(s.platform_fee)}</td>
                    <td className="py-2 pr-3 font-bold text-emerald-700">{formatVND(s.net_payout_amount)}</td>
                    <td className="py-2 pr-3 text-bm-text-muted">{formatVnDateTime(s.settled_at)}</td>
                    <td className="py-2 text-bm-text-muted">{s.note || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        <div className="bm-card p-4 space-y-2 overflow-x-auto">
          <h2 className="font-bold text-sm">Đơn hàng đang chờ quyết toán ({pendingRows.length})</h2>
          {!pendingRows.length ? (
            <p className="text-xs text-bm-text-muted">Không có đơn hàng nào đang chờ quyết toán.</p>
          ) : (
            <table className="w-full text-xs text-left tabular-nums">
              <thead>
                <tr className="text-bm-text-muted border-b border-bm-border">
                  <th className="py-2 pr-3">Mã đơn</th>
                  <th className="py-2 pr-3">Trạng thái</th>
                  <th className="py-2 pr-3">Hàng ròng</th>
                  <th className="py-2 pr-3">Phí 5% (dự kiến)</th>
                  <th className="py-2 pr-3">Thực nhận (dự kiến)</th>
                  <th className="py-2 pr-3">Mốc mở chi trả</th>
                  <th className="py-2">Điều kiện / Lý do giữ</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-bm-border">
                {pendingRows.map(po => (
                  <tr key={po.order_id} className={focusId === String(po.order_id) ? 'bg-bm-bg-soft' : ''}>
                    <td className="py-2 pr-3 font-semibold text-bm-primary">{po.order_code}</td>
                    <td className="py-2 pr-3">
                      {ORDER_STATUS_LABELS[po.order_status]?.label ?? po.order_status}
                      <span className="block text-[11px] text-bm-text-muted">{PAYMENT_STATUS_LABELS[po.payment_status]?.label ?? po.payment_status}</span>
                    </td>
                    <td className="py-2 pr-3">
                      {formatVND(po.net_merchandise_amount)}
                      {po.voucher_discount > 0 && <span className="block text-[11px] text-bm-text-muted">Voucher: -{formatVND(po.voucher_discount)}</span>}
                    </td>
                    <td className="py-2 pr-3 text-bm-sale">-{formatVND(po.estimated_platform_fee)}</td>
                    <td className="py-2 pr-3 font-semibold text-bm-text">{formatVND(po.estimated_net_payout)}</td>
                    <td className="py-2 pr-3 text-bm-text-muted">{formatVnDateTime(po.payout_available_at)}</td>
                    <td className="py-2">
                      {po.payout_eligible ? (
                        <span className="px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200 font-semibold">Đủ điều kiện chi trả</span>
                      ) : (
                        <span className="text-bm-text-muted">{po.block_reason || 'Chưa đủ điều kiện'}</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    );
  }
}
