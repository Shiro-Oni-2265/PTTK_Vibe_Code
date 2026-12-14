import { ChevronRight } from 'lucide-react';
import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { BarChart3, CheckCircle2, ClipboardList, FileText, HelpCircle, RotateCcw, ShieldCheck, Store, Wallet } from 'lucide-react';
import { apiRequest, ApiError } from '@/lib/api';
import { formatVND, formatVnDateTime, ORDER_STATUS_LABELS, PAYMENT_STATUS_LABELS } from '@/lib/format';
import type { ProductDetail, ReturnRequest, Shop, SupportTicket } from '@/types/api';
import { DeliveryChart } from '@/components/DeliveryChart';
import { PortalOrders } from '@/components/PortalOrders';
import { ErrorState, LoadingState } from '@/components/StateViews';

export function AdminPortalPage() {
  const qc = useQueryClient();
  const [tab, setTab] = useState<'reports' | 'moderation' | 'orders' | 'returns' | 'settlements' | 'support' | 'audit'>('reports');
  const [orderFilter, setOrderFilter] = useState('');
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const { data: reports, isLoading, isError, refetch } = useQuery({
    queryKey: ['admin', 'reports'],
    queryFn: () => apiRequest<Record<string, number>>('/api/v1/admin/reports'),
  });

  const { data: shops = [] } = useQuery({
    queryKey: ['admin', 'shops'],
    queryFn: () => apiRequest<Shop[]>('/api/v1/admin/shops'),
    enabled: tab === 'moderation',
  });

  const { data: products = [] } = useQuery({
    queryKey: ['admin', 'products'],
    queryFn: () => apiRequest<ProductDetail[]>('/api/v1/admin/products?status=pending'),
    enabled: tab === 'moderation',
  });

  const { data: returns = [] } = useQuery({
    queryKey: ['admin', 'returns'],
    queryFn: () => apiRequest<ReturnRequest[]>('/api/v1/admin/returns'),
    enabled: tab === 'returns',
  });

  const { data: settlements = [] } = useQuery({
    queryKey: ['admin', 'settlements'],
    queryFn: () => apiRequest<any[]>('/api/v1/admin/settlements'),
    enabled: tab === 'settlements',
  });

  const { data: tickets = [] } = useQuery({
    queryKey: ['admin', 'tickets'],
    queryFn: () => apiRequest<SupportTicket[]>('/api/v1/admin/tickets'),
    enabled: tab === 'support',
  });

  const { data: auditLogs = [] } = useQuery({
    queryKey: ['admin', 'audit'],
    queryFn: () => apiRequest<any[]>('/api/v1/admin/audit-logs?limit=80'),
    enabled: tab === 'audit',
  });

  const runAction = useMutation({
    mutationFn: async ({ url, body }: { url: string; body?: Record<string, unknown> }) => {
      const transfer = url.endsWith('/payout') || body?.action === 'approve_refund';
      if (import.meta.env.PROD && transfer && !window.confirm(
        'Hệ thống chỉ ghi nhận giao dịch. Bạn đã chuyển tiền và kiểm tra chứng từ chưa?'
      )) throw new Error('cancelled');
      return apiRequest(url, { method: 'POST', body: body ? JSON.stringify(body) : undefined });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['admin'] });
      setMsg('Thao tác quản trị thành công.');
      setErr(null);
    },
    onError: (e) => setErr(e.message === 'cancelled' ? null : e instanceof ApiError ? e.message : 'Thao tác thất bại.'),
  });

  if (isError) return <ErrorState onRetry={() => refetch()} />;
  if (isLoading) return <div className="bm-container px-4 py-6"><LoadingState /></div>;

  return (
    <div className="bm-container px-3 sm:px-4 py-5 space-y-4">
      <div className="portal-heading">
        <h1 className="text-xl font-bold text-bm-text flex items-center gap-2">
          <ShieldCheck className="h-5 w-5 text-bm-primary" />
          Quản trị Băng Market
        </h1>
        <div className="portal-tabs">
          {[
            { id: 'reports', label: 'Báo cáo', icon: BarChart3 },
            { id: 'moderation', label: 'Kiểm duyệt', icon: Store },
            { id: 'orders', label: import.meta.env.DEV ? 'Đơn & Mô phỏng' : 'Đơn & giao hàng', icon: ClipboardList },
            { id: 'returns', label: 'Trả hàng', icon: RotateCcw },
            { id: 'settlements', label: 'Quyết toán', icon: Wallet },
            { id: 'support', label: 'Hỗ trợ', icon: HelpCircle },
            { id: 'audit', label: 'Nhật ký', icon: FileText },
          ].map((t) => {
            const Icon = t.icon;
            return (
              <button
                key={t.id}
                type="button"
                aria-pressed={tab === t.id}
                onClick={() => {
                  setOrderFilter('');
                  setTab(t.id as typeof tab);
                }}

              >
                <Icon className="h-3.5 w-3.5" />
                {t.label}
              </button>
            );
          })}
        </div>
      </div>

      {msg && <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-3 text-xs text-emerald-800">{msg}</div>}
      {err && <div className="rounded-xl bg-rose-50 border border-rose-200 p-3 text-xs text-bm-sale">{err}</div>}

      {tab === 'reports' && reports && (
        <div className="space-y-4">
          <div className="portal-stats">
            <div className="bm-card p-4">
              <p className="text-xs text-bm-text-muted">GMV tổng (không hủy)</p>
              <p className="text-xl font-bold text-bm-text mt-1">{formatVND(reports.gmv)}</p>
            </div>
            <div className="bm-card p-4">
              <p className="text-xs text-bm-text-muted">Phí nền tảng 5% (đã giao)</p>
              <p className="text-xl font-bold text-bm-primary mt-1">{formatVND(reports.platform_fee_total)}</p>
            </div>
            <div className="bm-card p-4">
              <p className="text-xs text-bm-text-muted">Đã hoàn khách</p>
              <p className="text-xl font-bold text-bm-sale mt-1">{formatVND(reports.refund_total)}</p>
            </div>
            <div className="bm-card p-4">
              <p className="text-xs text-bm-text-muted">Đã trả gian hàng</p>
              <p className="text-xl font-bold text-emerald-700 mt-1">{formatVND(reports.payout_total)}</p>
            </div>
          </div>
          <DeliveryChart role="admin" />
          <h2 className="pt-5 text-lg font-semibold">Cần xử lý</h2>
          <div className="work-queue">
            {([
              ['Gian hàng chờ duyệt', reports.pending_shops, 'moderation'],
              ['Sản phẩm chờ duyệt', reports.pending_products, 'moderation'],
              ['Thanh toán chờ đối soát', reports.unknown_payments, 'orders'],
              ['Yêu cầu trả hàng', reports.open_returns, 'returns'],
            ] as const).map(([label, count, destination]) => (
              <button key={label} onClick={() => {
                setOrderFilter(destination === 'orders' ? 'unknown' : '');
                setTab(destination);
              }}>
                {label}<strong>{count}</strong><ChevronRight size={18} />
              </button>
            ))}
          </div>
        </div>
      )}

      {tab === 'moderation' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div className="bm-card p-4 space-y-3">
            <h2 className="text-sm font-bold text-bm-text">Gian hàng ({shops.length})</h2>
            {shops.map((s) => (
              <div key={s.id} className="p-3 rounded-xl border border-bm-border flex items-center justify-between gap-2 text-xs">
                <div>
                  <p className="font-bold text-bm-text">{s.name}</p>
                  <p className="text-bm-text-muted">{s.city} • Trạng thái: <strong>{s.status}</strong></p>
                </div>
                {s.status !== 'approved' && (
                  <button
                    type="button"
                    disabled={runAction.isPending} onClick={() => runAction.mutate({ url: `/api/v1/admin/shops/${s.id}/moderate`, body: { action: 'approve' } })}
                    className="px-3 py-1.5 rounded-lg font-semibold bm-btn-primary cursor-pointer"
                  >
                    Duyệt shop
                  </button>
                )}
              </div>
            ))}
          </div>

          <div className="bm-card p-4 space-y-3">
            <h2 className="text-sm font-bold text-bm-text">Sản phẩm chờ duyệt ({products.length})</h2>
            {products.length === 0 ? (
              <p className="text-xs text-bm-text-muted">Không có sản phẩm nào đang chờ duyệt.</p>
            ) : (
              products.map((p) => (
                <div key={p.id} className="p-3 rounded-xl border border-bm-border flex items-center justify-between gap-2 text-xs">
                  <div>
                    <p className="font-bold text-bm-text">{p.name}</p>
                    <p className="text-bm-text-muted">{p.shop_name} • {formatVND(p.min_price)}</p>
                  </div>
                  <div className="flex gap-1.5">
                    <button
                      type="button"
                      disabled={runAction.isPending} onClick={() => runAction.mutate({ url: `/api/v1/admin/products/${p.id}/moderate`, body: { action: 'approve' } })}
                      className="px-3 py-1.5 rounded-lg font-semibold bm-btn-primary cursor-pointer"
                    >
                      Duyệt
                    </button>
                    <button
                      type="button"
                      disabled={runAction.isPending} onClick={() => runAction.mutate({ url: `/api/v1/admin/products/${p.id}/moderate`, body: { action: 'reject', reason: 'Thiếu thông tin sản phẩm' } })}
                      className="px-3 py-1.5 rounded-lg font-semibold border border-rose-200 text-bm-sale cursor-pointer"
                    >
                      Từ chối
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      )}

      {tab === 'orders' && (
        <PortalOrders role="admin" initialStatus={orderFilter}>
          {(o) => {
            const st = ORDER_STATUS_LABELS[o.order_status] || { label: o.order_status, cls: 'bg-slate-100' };
            const pt = PAYMENT_STATUS_LABELS[o.payment_status] || { label: o.payment_status, cls: 'bg-slate-100' };
            return (
              <div key={o.id} className="bm-card p-4 space-y-2.5 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <span className="font-bold text-sm text-bm-primary">{o.order_code}</span>
                    <span className="ml-2 text-bm-text-muted">{o.shop_name} • Khách: {o.customer_name}</span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <span className={`px-2 py-0.5 rounded-full border font-semibold ${st.cls}`}>{st.label}</span>
                    <span className={`px-2 py-0.5 rounded-full border font-semibold ${pt.cls}`}>{o.payment_method.toUpperCase()}: {pt.label}</span>
                    <span className="font-bold text-bm-text ml-1">{formatVND(o.total_amount)}</span>
                  </div>
                </div>
                <div className="flex flex-wrap gap-2">
                  {o.payment_status === 'unknown' && (
                    <>
                      <button
                        type="button"
                        disabled={runAction.isPending} onClick={() => runAction.mutate({ url: `/api/v1/admin/orders/${o.id}/reconcile-payment`, body: { outcome: 'paid', note: 'Đã xác nhận tiền vào hệ thống' } })}
                        className="px-3 py-1.5 rounded-lg font-semibold bg-emerald-600 text-white cursor-pointer"
                      >
                        Đã nhận tiền
                      </button>
                      <button
                        type="button"
                        disabled={runAction.isPending} onClick={() => runAction.mutate({ url: `/api/v1/admin/orders/${o.id}/reconcile-payment`, body: { outcome: 'failed', note: 'Giao dịch không thành công' } })}
                        className="px-3 py-1.5 rounded-lg font-semibold bg-bm-sale text-white cursor-pointer"
                      >
                        Thanh toán thất bại
                      </button>
                    </>
                  )}
                  {o.shipment_status === 'in_transit' && (
                    <>
                      <button
                        type="button"
                        disabled={runAction.isPending} onClick={() => runAction.mutate({ url: `/api/v1/admin/orders/${o.id}/simulate-shipment`, body: { outcome: 'delivered', note: 'Giao hàng thành công' } })}
                        className="px-3 py-1.5 rounded-lg font-semibold bm-btn-primary cursor-pointer"
                      >
                        {import.meta.env.DEV ? 'Mô phỏng' : 'Xác nhận'}: Giao thành công
                      </button>
                      <button
                        type="button"
                        disabled={runAction.isPending} onClick={() => runAction.mutate({ url: `/api/v1/admin/orders/${o.id}/simulate-shipment`, body: { outcome: 'delivery_failed', note: 'Không liên lạc được người nhận' } })}
                        className="px-3 py-1.5 rounded-lg font-semibold border border-rose-200 text-bm-sale cursor-pointer"
                      >
                        {import.meta.env.DEV ? 'Mô phỏng' : 'Xác nhận'}: Giao thất bại
                      </button>
                    </>
                  )}
                  {o.payment_method === 'cod' && o.shipment_status === 'delivered' && o.payment_status === 'unpaid' && (
                    <button
                      type="button"
                      disabled={runAction.isPending} onClick={() => runAction.mutate({ url: `/api/v1/admin/orders/${o.id}/collect-cod` })}
                      className="px-3 py-1.5 rounded-lg font-semibold bg-emerald-600 text-white cursor-pointer"
                    >
                      Xác nhận thu COD
                    </button>
                  )}
                  {o.order_status === 'delivered' && o.settlement_status !== 'settled' && o.payout_blocker && (
                    <span className="text-bm-text-muted">{o.payout_blocker}</span>
                  )}
                  {!o.payout_blocker && (
                    <button
                      type="button"
                      disabled={runAction.isPending} onClick={() => runAction.mutate({ url: `/api/v1/admin/orders/${o.id}/payout`, body: { note: 'Quyết toán đơn hợp lệ' } })}
                      className="px-3 py-1.5 rounded-lg font-semibold border border-bm-primary text-bm-primary hover:bg-bm-bg-soft cursor-pointer"
                    >
                      Quyết toán (Payout)
                    </button>
                  )}
                </div>
              </div>
            );
          }}
        </PortalOrders>
      )}

      {tab === 'returns' && (
        <div className="space-y-3">
          {returns.length === 0 ? (
            <div className="bm-card p-6 text-center text-sm text-bm-text-muted">Chưa có yêu cầu trả hàng nào.</div>
          ) : (
            returns.map((r) => (
              <div key={r.id} className="bm-card p-4 space-y-2 text-xs">
                <div className="flex justify-between">
                  <strong className="text-sm text-bm-text">Return #{r.id} • Đơn {r.order_code} ({r.shop_name})</strong>
                  <span className="px-2 py-0.5 rounded-full bg-orange-50 text-orange-800 font-semibold">{r.status}</span>
                </div>
                <p><strong>Lý do:</strong> {r.reason}</p>
                <div className="flex flex-wrap gap-2">
                  {r.evidence_images.filter((url: string) => url.startsWith('/api/v1/evidence/')).map((url: string, i: number) => (
                    <a key={url} href={url} target="_blank" rel="noreferrer">
                      <img src={url} alt={`Ảnh minh chứng ${i + 1}`} className="size-20 rounded-lg object-cover" />
                    </a>
                  ))}
                </div>
                {r.seller_response && <p><strong>Phản hồi Seller:</strong> {r.seller_response}</p>}
                {!['refunded', 'rejected'].includes(r.status) && (
                  <div className="flex flex-wrap gap-2 pt-1">
                    <button
                      type="button"
                      disabled={runAction.isPending} onClick={() => runAction.mutate({ url: `/api/v1/admin/returns/${r.id}/resolve`, body: { action: 'approve_refund', item_condition: 'good', inspection_note: 'Hàng còn nguyên vẹn, nhập lại tồn và hoàn tiền' } })}
                      className="px-3 py-1.5 rounded-lg font-semibold bg-emerald-600 text-white cursor-pointer"
                    >
                      Ghi nhận đã hoàn tiền & Nhập tồn (Hàng tốt)
                    </button>
                    <button
                      type="button"
                      disabled={runAction.isPending} onClick={() => runAction.mutate({ url: `/api/v1/admin/returns/${r.id}/resolve`, body: { action: 'approve_refund', item_condition: 'damaged', inspection_note: 'Hàng lỗi không tái bán, hoàn tiền không nhập tồn' } })}
                      className="px-3 py-1.5 rounded-lg font-semibold bg-amber-600 text-white cursor-pointer"
                    >
                      Ghi nhận đã hoàn tiền (Hàng hư, không nhập tồn)
                    </button>
                    <button
                      type="button"
                      disabled={runAction.isPending} onClick={() => runAction.mutate({ url: `/api/v1/admin/returns/${r.id}/resolve`, body: { action: 'reject', inspection_note: 'Không đủ điều kiện trả hàng' } })}
                      className="px-3 py-1.5 rounded-lg font-semibold border border-rose-200 text-bm-sale cursor-pointer"
                    >
                      Từ chối
                    </button>
                  </div>
                )}
              </div>
            ))
          )}
        </div>
      )}

      {tab === 'settlements' && (
        <div className="bm-card p-4 overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="text-left text-bm-text-muted border-b border-bm-border">
                <th className="py-2">Đơn hàng</th>
                <th>Gian hàng</th>
                <th>Doanh thu</th>
                <th>Phí 5%</th>
                <th>Thực nhận (Payout)</th>
                <th>Ngày quyết toán</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#edf0f4]">
              {settlements.map((s) => (
                <tr key={s.id}>
                  <td className="py-2.5 font-semibold text-bm-primary">{s.order_code}</td>
                  <td>{s.shop_name}</td>
                  <td>{formatVND(s.gross_amount)}</td>
                  <td className="text-bm-sale">-{formatVND(s.platform_fee)}</td>
                  <td className="font-bold text-emerald-700">{formatVND(s.net_payout_amount)}</td>
                  <td className="text-bm-text-muted">{formatVnDateTime(s.settled_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {tab === 'support' && (
        <div className="space-y-3">
          {tickets.map((t) => (
            <div key={t.id} className="bm-card p-4 space-y-2 text-xs">
              <div className="flex justify-between">
                <strong className="text-sm text-bm-text">#{t.id} — {t.subject} ({t.user_name})</strong>
                <span className="px-2 py-0.5 rounded-full bg-bm-bg-soft text-bm-primary font-semibold">{t.status}</span>
              </div>
              <p className="text-bm-text-muted">{t.message}</p>
              {t.status !== 'resolved' && (
                <button
                  type="button"
                  disabled={runAction.isPending} onClick={() => runAction.mutate({ url: `/api/v1/admin/tickets/${t.id}/resolve`, body: { status: 'resolved', admin_reply: 'Băng Market đã tiếp nhận và xử lý xong yêu cầu của bạn.' } })}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg font-semibold bm-btn-primary cursor-pointer"
                >
                  <CheckCircle2 className="h-3.5 w-3.5" /> Đánh dấu đã xử lý
                </button>
              )}
            </div>
          ))}
        </div>
      )}

      {tab === 'audit' && (
        <div className="bm-card p-4 overflow-x-auto">
          <table className="w-full text-xs">
            <thead>
              <tr className="text-left text-bm-text-muted border-b border-bm-border">
                <th className="py-2">Thời gian</th>
                <th>Vai trò</th>
                <th>Hành động</th>
                <th>Đối tượng</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#edf0f4]">
              {auditLogs.map((l) => (
                <tr key={l.id}>
                  <td className="py-2 text-bm-text-muted">{formatVnDateTime(l.created_at)}</td>
                  <td className="uppercase font-semibold">{l.actor_role}</td>
                  <td className="font-mono text-bm-primary">{l.action}</td>
                  <td>{l.entity_type} #{l.entity_id}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
