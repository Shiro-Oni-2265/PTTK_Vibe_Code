import { useState } from 'react';
import type { Order, RefundRecord, ReturnRequest, SupportTicket } from '@/types/api';
import { formatVND, formatVnDateTime } from '@/lib/format';
import { OrderDetail } from './AdminOrder';
import type { AdminActions } from './AdminReview';

export const ticketStatuses: Record<string, string> = {
  open: 'Đã tiếp nhận',
  in_progress: 'Đang xử lý',
  waiting_customer: 'Chờ khách phản hồi',
  resolved: 'Đã xử lý',
};

const returnStatuses: Record<string, string> = {
  requested: 'Chờ xét duyệt',
  seller_responded: 'Shop đã phản hồi',
  authorized: 'Chờ khách gửi hàng',
  shipped: 'Chờ shop nhận hàng',
  received: 'Đã nhận hàng trả',
  approved: 'Đã duyệt kiểm hàng — chờ hoàn tiền',
  refunded: 'Đã hoàn tiền',
  rejected: 'Đã từ chối',
};

const refundStatuses: Record<string, { label: string; cls: string }> = {
  succeeded: { label: 'Thành công', cls: 'bg-emerald-50 text-emerald-800 border-emerald-200' },
  failed: { label: 'Thất bại', cls: 'bg-rose-50 text-bm-sale border-rose-200' },
  pending: { label: 'Đang chờ', cls: 'bg-amber-50 text-amber-800 border-amber-200' },
};

const field = 'w-full block mt-1 rounded-lg border border-bm-border p-2 bg-white text-sm';
const primary = 'bm-btn-primary rounded-lg px-3 py-2 text-xs font-semibold disabled:opacity-50';
const secondary = 'rounded-lg border border-bm-border px-3 py-2 text-xs font-semibold hover:bg-bm-bg-soft disabled:opacity-50';

export function TicketReview({
  ticket: t, order, highlighted, busy, submit,
}: AdminActions & { ticket: SupportTicket; order?: Order; highlighted?: boolean }) {
  const [reply, setReply] = useState('');
  const messages = t.messages ?? [];
  const sendResolve = (status: 'in_progress' | 'resolved') => submit({
    url: `/api/v1/admin/tickets/${t.id}/resolve`,
    body: { status, admin_reply: reply.trim() },
    onDone: () => setReply(''),
  });
  const sendMessage = () => submit({
    url: `/api/v1/support/tickets/${t.id}/messages`,
    body: { body: reply.trim() },
    onDone: () => setReply(''),
  });

  return (
    <article
      className={`bm-card p-4 space-y-3 text-sm break-words ${highlighted ? 'border-bm-primary ring-2 ring-bm-primary/20' : ''}`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-bold text-bm-text">#{t.id} · {t.subject}</h3>
        <span className="px-2.5 py-0.5 rounded-full bg-bm-bg-soft text-bm-primary text-xs font-semibold">
          {ticketStatuses[t.status] ?? t.status}
        </span>
      </div>
      <p className="text-xs text-bm-text-muted">{t.user_name ?? `Người dùng #${t.user_id}`} · {formatVnDateTime(t.created_at)}</p>
      {order ? <OrderDetail original order={order} /> : t.order_id && (
        <p className="text-xs text-bm-text-muted">Đơn {t.order_code ?? `#${t.order_id}`}</p>
      )}

      {messages.length > 0 ? (
        <div className="space-y-2 border-t border-bm-border pt-2">
          {messages.map(m => {
            const isAdmin = m.is_from_admin ?? (m.sender_role === 'admin');
            return (
              <div
                key={m.id}
                className={`rounded-lg p-2.5 text-xs ${isAdmin ? 'bg-emerald-50 text-emerald-950 border border-emerald-200' : 'bg-bm-bg-soft text-bm-text'}`}
              >
                <div className="flex justify-between gap-2 font-semibold mb-1">
                  <span>{isAdmin ? `Quản trị viên${m.sender_name ? ` (${m.sender_name})` : ''}` : (m.sender_name || t.user_name || 'Khách hàng')}</span>
                  <span className="font-normal text-bm-text-muted">{formatVnDateTime(m.created_at)}</span>
                </div>
                <p className="whitespace-pre-line">{m.body}</p>
              </div>
            );
          })}
        </div>
      ) : (
        <p className="whitespace-pre-line text-xs">{t.message}</p>
      )}

      {t.admin_reply && (
        <p className="whitespace-pre-line bg-bm-bg-soft p-2.5 rounded-lg text-xs">
          <strong>Đã trả lời</strong> · {t.admin_reply}
        </p>
      )}

      {t.status !== 'resolved' && (
        <div className="space-y-2 border-t border-bm-border pt-2">
          <label className="block text-xs font-medium text-bm-text">
            Phản hồi cho khách (ít nhất 2 ký tự để nhắn tin, 3 ký tự để đóng/cập nhật)
            <textarea
              className={field}
              maxLength={2000}
              rows={2}
              value={reply}
              onChange={e => setReply(e.target.value)}
            />
          </label>
          <fieldset disabled={busy} className="flex gap-2 flex-wrap">
            <button
              type="button"
              disabled={reply.trim().length < 2}
              className={secondary}
              onClick={sendMessage}
            >
              Gửi tin nhắn
            </button>
            <button
              type="button"
              disabled={reply.trim().length < 3}
              className={secondary}
              onClick={() => sendResolve('in_progress')}
            >
              Phản hồi đang xử lý
            </button>
            <button
              type="button"
              disabled={reply.trim().length < 3}
              className={primary}
              onClick={() => sendResolve('resolved')}
            >
              Đánh dấu đã xử lý
            </button>
          </fieldset>
        </div>
      )}
    </article>
  );
}

export function ReturnReview({
  request: r, order, highlighted, busy, submit,
}: AdminActions & { request: ReturnRequest; order?: Order; highlighted?: boolean }) {
  const [instructions, setInstructions] = useState('');
  const [note, setNote] = useState('');
  const [simulateFailure, setSimulateFailure] = useState(false);
  const [goodQtyMap, setGoodQtyMap] = useState<Record<number, number>>(() => {
    const init: Record<number, number> = {};
    for (const item of r.items ?? []) {
      init[item.order_item_id] = item.quantity;
    }
    return init;
  });
  const [itemNoteMap, setItemNoteMap] = useState<Record<number, string>>({});

  const items = r.items ?? [];
  const canInspect = r.status === 'received' && (!order || ['paid', 'partially_refunded'].includes(order.payment_status));

  const resolveItems = () => submit({
    url: `/api/v1/admin/returns/${r.id}/resolve`,
    body: {
      action: 'approve_refund',
      inspection_note: note.trim(),
      simulate_refund_failure: simulateFailure,
      items: items.map(it => ({
        order_item_id: it.order_item_id,
        good_quantity: goodQtyMap[it.order_item_id] ?? it.quantity,
        note: itemNoteMap[it.order_item_id]?.trim() || note.trim(),
      })),
    },
  });

  const resolveLegacy = (condition?: 'good' | 'damaged') => submit({
    url: `/api/v1/admin/returns/${r.id}/resolve`,
    body: {
      action: condition ? 'approve_refund' : 'reject',
      item_condition: condition,
      inspection_note: note.trim(),
      simulate_refund_failure: simulateFailure,
    },
  });

  return (
    <article
      className={`bm-card p-4 space-y-3 text-sm break-words ${highlighted ? 'border-bm-primary ring-2 ring-bm-primary/20' : ''}`}
    >
      <div className="flex flex-wrap justify-between items-center gap-2">
        <h3 className="font-bold text-bm-text">Trả hàng #{r.id} · {r.shop_name}</h3>
        <span className="px-2.5 py-0.5 rounded-full bg-bm-bg-soft text-bm-primary text-xs font-semibold">
          {returnStatuses[r.status] ?? r.status}
        </span>
      </div>
      {order ? <OrderDetail original order={order} /> : <p className="text-xs text-bm-text-muted">Đơn {r.order_code}</p>}
      <p className="text-xs">{formatVnDateTime(r.created_at)} · Lý do: {r.reason}</p>

      {r.evidence_images.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {r.evidence_images.filter(url => url.startsWith('/api/v1/evidence/')).map((url, i) => (
            <a key={url} href={url} target="_blank" rel="noreferrer">
              <img src={url} alt={`Ảnh minh chứng ${i + 1}`} className="size-24 rounded-lg object-contain border border-bm-border" />
            </a>
          ))}
        </div>
      )}

      {items.length > 0 && (
        <div className="rounded-lg border border-bm-border overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-bm-bg-soft text-bm-text-muted">
              <tr>
                <th className="p-2">Sản phẩm</th>
                <th className="p-2">SKU</th>
                <th className="p-2">SL trả</th>
                {canInspect ? (
                  <>
                    <th className="p-2">SL đạt chuẩn (nhập kho)</th>
                    <th className="p-2">Ghi chú dòng hàng</th>
                  </>
                ) : (
                  <>
                    <th className="p-2">Đạt / Hư</th>
                    <th className="p-2">Hoàn tiền</th>
                  </>
                )}
              </tr>
            </thead>
            <tbody className="divide-y divide-bm-border">
              {items.map(it => (
                <tr key={it.id}>
                  <td className="p-2 font-medium">{it.product_name_snapshot} · {it.variant_name_snapshot}</td>
                  <td className="p-2">{it.sku_snapshot}</td>
                  <td className="p-2 tabular-nums">{it.quantity}</td>
                  {canInspect ? (
                    <>
                      <td className="p-2">
                        <input
                          type="number"
                          min={0}
                          max={it.quantity}
                          aria-label={`SL đạt chuẩn ${it.sku_snapshot}`}
                          className="w-20 rounded border border-bm-border px-2 py-1 tabular-nums"
                          value={goodQtyMap[it.order_item_id] ?? it.quantity}
                          onChange={e => {
                            const val = Math.max(0, Math.min(it.quantity, Number(e.target.value) || 0));
                            setGoodQtyMap(prev => ({ ...prev, [it.order_item_id]: val }));
                          }}
                        />
                      </td>
                      <td className="p-2">
                        <input
                          type="text"
                          maxLength={400}
                          placeholder="Ghi chú tình trạng (tùy chọn)"
                          className="w-full min-w-[140px] rounded border border-bm-border px-2 py-1"
                          value={itemNoteMap[it.order_item_id] ?? ''}
                          onChange={e => setItemNoteMap(prev => ({ ...prev, [it.order_item_id]: e.target.value }))}
                        />
                      </td>
                    </>
                  ) : (
                    <>
                      <td className="p-2 tabular-nums">
                        {['approved', 'refunded'].includes(r.status) ? `${it.good_quantity} đạt / ${it.damaged_quantity} hư` : '—'}
                      </td>
                      <td className="p-2 tabular-nums font-medium">{formatVND(it.refund_amount)}</td>
                    </>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {r.seller_response && <p className="text-xs">Phản hồi của shop · {r.seller_response}</p>}
      {r.instructions && <p className="whitespace-pre-line text-xs">Hướng dẫn gửi trả · {r.instructions}</p>}
      {r.tracking && <p className="text-xs">Vận đơn gửi trả · <strong>{r.tracking}</strong></p>}
      {r.received_at && <p className="text-xs text-emerald-800 font-medium">Gian hàng đã nhận hàng trả · {formatVnDateTime(r.received_at)}</p>}
      {r.admin_inspection_note && <p className="text-xs">Kết quả xử lý · {r.admin_inspection_note}</p>}
      {['approved', 'refunded'].includes(r.status) && (
        <div className="space-y-1.5">
          <p className={`text-xs font-medium tabular-nums ${r.status === 'refunded' ? 'text-emerald-800' : 'text-amber-800'}`}>
            Khoản hoàn {formatVND(r.refund_amount)}
            {r.status === 'refunded' && r.refunded_at
              ? ` · Đã hoàn lúc ${formatVnDateTime(r.refunded_at)}`
              : ` · Đã chấp thuận kiểm hàng — giao dịch hoàn tiền đang lỗi/chờ thử lại${r.refund_attempt_count ? ` (đã thử ${r.refund_attempt_count} lần)` : ''}`}
            {r.restock_done_at ? ' · Đã nhập kho' : ' · Không nhập kho'}
          </p>
          {r.refund_last_error && (
            <p className="text-xs text-bm-sale">Lỗi cổng hoàn tiền: {r.refund_last_error}</p>
          )}
          {r.can_retry_refund && r.refund_id && (
            <button
              type="button"
              disabled={busy}
              className={primary}
              onClick={() => submit({
                url: `/api/v1/admin/refunds/${r.refund_id}/retry`,
                body: { simulate_failure: false, note: 'Thử hoàn lại từ phiếu kiểm hàng trả' },
              })}
            >
              Thử hoàn tiền lại ngay
            </button>
          )}
        </div>
      )}

      {['requested', 'seller_responded'].includes(r.status) && (
        <div className="space-y-2 border-t border-bm-border pt-2">
          <label className="block text-xs font-medium">
            Địa chỉ và hướng dẫn gửi trả
            <textarea className={field} maxLength={1000} rows={2} value={instructions} onChange={e => setInstructions(e.target.value)} />
          </label>
          <button
            type="button"
            className={primary}
            disabled={busy || instructions.trim().length < 3}
            onClick={() => submit({
              url: `/api/v1/returns/${r.id}/progress`,
              body: { action: 'authorize', note: instructions.trim() },
            })}
          >
            Cho phép gửi trả
          </button>
        </div>
      )}

      {['requested', 'seller_responded', 'authorized', 'received'].includes(r.status) && (
        <div className="space-y-2 border-t border-bm-border pt-2">
          <label className="block text-xs font-medium">
            Ghi chú kiểm hàng hoặc lý do từ chối (ít nhất 3 ký tự)
            <textarea className={field} maxLength={1000} rows={2} value={note} onChange={e => setNote(e.target.value)} />
          </label>
          {r.status === 'received' && order && !['paid', 'partially_refunded'].includes(order.payment_status) && (
            <p className="text-xs text-bm-sale">Cần đối soát thu tiền trước khi hoàn.</p>
          )}
          {canInspect && (
            <label className="inline-flex items-center gap-2 text-xs text-bm-text-muted">
              <input
                type="checkbox"
                checked={simulateFailure}
                onChange={e => setSimulateFailure(e.target.checked)}
              />
              Mô phỏng lỗi cổng hoàn tiền (test cơ chế thử hoàn lại)
            </label>
          )}
          <fieldset className="flex gap-2 flex-wrap" disabled={busy || note.trim().length < 3}>
            {canInspect && (
              items.length > 0 ? (
                <button type="button" className={primary} onClick={resolveItems}>
                  Ghi nhận đã hoàn tiền & Nhập tồn
                </button>
              ) : (
                <>
                  <button type="button" className={primary} onClick={() => resolveLegacy('good')}>
                    Ghi nhận đã hoàn tiền & Nhập tồn (Hàng tốt)
                  </button>
                  <button type="button" className={secondary} onClick={() => resolveLegacy('damaged')}>
                    Ghi nhận đã hoàn tiền (Hàng hư, không nhập tồn)
                  </button>
                </>
              )
            )}
            <button type="button" className={secondary + ' text-bm-sale'} onClick={() => resolveLegacy()}>
              Từ chối
            </button>
          </fieldset>
        </div>
      )}
    </article>
  );
}

export function RefundReview({
  refund: rf, highlighted, busy, submit, onViewAudit,
}: AdminActions & { refund: RefundRecord; highlighted?: boolean }) {
  const [note, setNote] = useState('');
  const st = refundStatuses[rf.status] ?? { label: rf.status, cls: 'bg-slate-100 text-slate-700 border-slate-200' };
  const canRetry = rf.can_retry ?? (rf.status === 'failed' || rf.status === 'pending');

  return (
    <article
      className={`bm-card p-4 space-y-2.5 text-xs break-words ${highlighted ? 'border-bm-primary ring-2 ring-bm-primary/20' : ''}`}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <strong className="text-sm text-bm-text">Hoàn tiền #{rf.id}</strong>
          <span className="font-semibold text-bm-primary">{rf.order_code ?? `Đơn #${rf.order_id}`}</span>
          {rf.return_request_id && <span className="text-bm-text-muted">· Trả hàng #{rf.return_request_id}</span>}
        </div>
        <div className="flex items-center gap-2">
          <span className={`px-2 py-0.5 rounded-full border font-semibold ${st.cls}`}>{st.label}</span>
          <strong className="text-sm tabular-nums text-bm-sale">{formatVND(rf.amount)}</strong>
        </div>
      </div>

      <div className="grid gap-2 sm:grid-cols-3 text-bm-text-muted tabular-nums">
        <span>Tiền hàng hoàn: <strong className="text-bm-text">{formatVND(rf.merchandise_amount)}</strong></span>
        <span>Phí ship hoàn: <strong className="text-bm-text">{formatVND(rf.shipping_amount)}</strong></span>
        <span>Số lần thử: <strong className="text-bm-text">{rf.attempt_count}</strong></span>
      </div>

      <p className="text-bm-text">Lý do: {rf.reason} · Nguồn: {rf.trigger_type}</p>
      {rf.last_error && (
        <p className="rounded-lg bg-rose-50 border border-rose-200 px-3 py-2 text-bm-sale">
          Lỗi gần nhất: {rf.last_error}
        </p>
      )}
      <p className="text-bm-text-muted">
        Tạo lúc {formatVnDateTime(rf.created_at)}
        {rf.processed_at ? ` · Hoàn tất lúc ${formatVnDateTime(rf.processed_at)}` : ''}
      </p>
      {onViewAudit && (
        <div>
          <button
            type="button"
            onClick={() => onViewAudit('refund', rf.id)}
            className="px-2.5 py-1 rounded-lg border border-bm-border bg-white text-xs font-semibold text-bm-primary hover:bg-bm-bg-soft"
          >
            Xem nhật ký hoàn tiền #{rf.id}
          </button>
        </div>
      )}

      {canRetry && (
        <fieldset disabled={busy} className="flex flex-wrap items-center gap-2 pt-1 border-t border-bm-border">
          <input
            type="text"
            maxLength={300}
            value={note}
            onChange={e => setNote(e.target.value)}
            placeholder="Ghi chú đối soát thử hoàn lại (tùy chọn)"
            className="flex-1 min-w-[200px] rounded-lg border border-bm-border px-2.5 py-1.5 bg-white"
          />
          <button
            type="button"
            className={primary}
            onClick={() => submit({
              url: `/api/v1/admin/refunds/${rf.id}/retry`,
              body: { simulate_failure: false, note: note.trim() || undefined },
              onDone: () => setNote(''),
            })}
          >
            Thử hoàn lại
          </button>
        </fieldset>
      )}
    </article>
  );
}
