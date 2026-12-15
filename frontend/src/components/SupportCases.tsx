import { useState } from 'react';
import type { Order, ReturnRequest, SupportTicket } from '@/types/api';
import { formatVND, formatVnDateTime } from '@/lib/format';
import { OrderDetail } from './AdminOrder';
import type { AdminActions } from './AdminReview';

export const ticketStatuses: Record<string, string> = {
  open: 'Đã tiếp nhận', in_progress: 'Đang xử lý', resolved: 'Đã xử lý',
};

const returnStatuses: Record<string, string> = {
  requested: 'Chờ xét duyệt', seller_responded: 'Shop đã phản hồi',
  authorized: 'Chờ khách gửi hàng', shipped: 'Chờ shop nhận hàng', received: 'Đã nhận hàng trả',
  refunded: 'Đã hoàn tiền', rejected: 'Đã từ chối',
};

const field = 'w-full block mt-1 rounded-lg border border-bm-border p-2';
const primary = 'bm-btn-primary rounded-lg px-3 py-2 disabled:opacity-50';
const secondary = 'rounded-lg border border-bm-border px-3 py-2 disabled:opacity-50';

export function TicketReview({ ticket: t, order, busy, submit }: AdminActions & { ticket: SupportTicket; order?: Order }) {
  const [reply, setReply] = useState('');
  const send = (status: 'in_progress' | 'resolved') =>
    submit({ url: `/api/v1/admin/tickets/${t.id}/resolve`, body: { status, admin_reply: reply.trim() } });
  return (
    <article className="bm-card p-4 space-y-3 text-sm break-words">
      <h3 className="font-bold">#{t.id} · {t.subject} · {ticketStatuses[t.status] ?? t.status}</h3>
      <p>{t.user_name} · {formatVnDateTime(t.created_at)}</p>
      {order ? <OrderDetail original order={order} /> : t.order_id && <p>Đơn #{t.order_id}</p>}
      <p className="whitespace-pre-line">{t.message}</p>
      {t.admin_reply && <p className="whitespace-pre-line bg-bm-bg-soft p-2 rounded-lg">Đã trả lời · {t.admin_reply}</p>}
      {t.status !== 'resolved' && <>
        <label className="block">Phản hồi cho khách (ít nhất 3 ký tự)
          <textarea className={field} maxLength={2000} value={reply} onChange={e => setReply(e.target.value)} />
        </label>
        <fieldset disabled={busy || reply.trim().length < 3} className="flex gap-2 flex-wrap">
          <button className={secondary} onClick={() => send('in_progress')}>Phản hồi đang xử lý</button>
          <button className={primary} onClick={() => send('resolved')}>Đánh dấu đã xử lý</button>
        </fieldset>
      </>}
    </article>
  );
}

export function ReturnReview({ request: r, order, busy, submit }: AdminActions & { request: ReturnRequest; order?: Order }) {
  const [instructions, setInstructions] = useState('');
  const [note, setNote] = useState('');
  const resolve = (condition?: 'good' | 'damaged') => submit({
    url: `/api/v1/admin/returns/${r.id}/resolve`,
    body: { action: condition ? 'approve_refund' : 'reject', item_condition: condition, inspection_note: note.trim() },
  });
  return (
    <article className="bm-card p-4 space-y-3 text-sm break-words">
      <h3 className="font-bold">Trả hàng #{r.id} · {r.shop_name} · {returnStatuses[r.status] ?? r.status}</h3>
      {order ? <OrderDetail original order={order} /> : <p>Đơn {r.order_code}</p>}
      <p>{formatVnDateTime(r.created_at)} · {r.reason}</p>
      <div className="flex flex-wrap gap-2">
        {r.evidence_images.filter(url => url.startsWith('/api/v1/evidence/')).map((url, i) => (
          <a key={url} href={url} target="_blank" rel="noreferrer">
            <img src={url} alt={`Ảnh minh chứng ${i + 1}`} className="size-24 rounded-lg object-contain" />
          </a>
        ))}
      </div>
      {r.seller_response && <p>Phản hồi của shop · {r.seller_response}</p>}
      {r.instructions && <p className="whitespace-pre-line">Hướng dẫn gửi trả · {r.instructions}</p>}
      {r.tracking && <p>Vận đơn gửi trả · {r.tracking}</p>}
      {r.admin_inspection_note && <p>Kết quả xử lý · {r.admin_inspection_note}</p>}
      {r.refunded_at && <p>Đã hoàn {formatVND(r.refund_amount)} · {formatVnDateTime(r.refunded_at)}
        {r.restock_done_at ? ' · Đã nhập kho' : ' · Không nhập kho'}</p>}
      {['requested', 'seller_responded'].includes(r.status) && <>
        <label className="block">Địa chỉ và hướng dẫn gửi trả
          <textarea className={field} maxLength={1000} value={instructions} onChange={e => setInstructions(e.target.value)} />
        </label>
        <button className={primary} disabled={busy || instructions.trim().length < 3} onClick={() => submit({
          url: `/api/v1/returns/${r.id}/progress`, body: { action: 'authorize', note: instructions.trim() },
        })}>Cho phép gửi trả</button>
      </>}
      {['requested', 'seller_responded', 'authorized', 'received'].includes(r.status) && <>
        <label className="block">Ghi chú kiểm hàng hoặc lý do từ chối (ít nhất 3 ký tự)
          <textarea className={field} maxLength={1000} value={note} onChange={e => setNote(e.target.value)} />
        </label>
        {r.status === 'received' && order?.payment_status !== 'paid' && <p>Cần đối soát thu tiền trước khi hoàn.</p>}
        <fieldset className="flex gap-2 flex-wrap" disabled={busy || note.trim().length < 3}>
          {r.status === 'received' && order?.payment_status === 'paid' && <>
            <button className={primary} onClick={() => resolve('good')}>Ghi nhận đã hoàn tiền & Nhập tồn (Hàng tốt)</button>
            <button className={secondary} onClick={() => resolve('damaged')}>Ghi nhận đã hoàn tiền (Hàng hư, không nhập tồn)</button>
          </>}
          <button className={secondary + ' text-bm-sale'} onClick={() => resolve()}>Từ chối</button>
        </fieldset>
      </>}
    </article>
  );
}
