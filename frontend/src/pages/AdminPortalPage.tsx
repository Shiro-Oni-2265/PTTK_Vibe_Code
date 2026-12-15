import { ShopReview, ProductReview } from '@/components/AdminReview';
import { OrderLookup, OrderDetail, PayoutInfo } from '@/components/AdminOrder';
import { ReturnReview, TicketReview } from '@/components/SupportCases';
import { Component, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { BarChart3, ChevronRight, ClipboardList, FileText, HelpCircle, RotateCcw, ShieldCheck, Store, Wallet } from 'lucide-react';
import { apiRequest, ApiError } from '@/lib/api';
import { formatVND, formatVnDateTime, ORDER_STATUS_LABELS, PAYMENT_STATUS_LABELS } from '@/lib/format';
import type { Order, ProductDetail, ReturnRequest, Shop, SupportTicket } from '@/types/api';
import { LoadingState } from '@/components/StateViews';

type Settlement = {
  id: number; order_code: string; shop_name: string; gross_amount: number;
  platform_fee: number; net_payout_amount: number; settled_at: string;
};
type AuditLog = {
  id: number; actor_role: string; actor_id: number | null; action: string;
  entity_type: string; entity_id: number; created_at: string; detail: Record<string, unknown>;
};

function useAdminPortalPage() {
  const qc = useQueryClient();
  const [tab, setTab] = useState<'reports' | 'moderation' | 'orders' | 'returns' | 'settlements' | 'support' | 'audit'>('reports');
  const [initialPayment, setInitialPayment] = useState('');
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const reportsQuery = useQuery({
    queryKey: ['admin', 'reports'],
    queryFn: () => apiRequest<Record<string, number>>('/api/v1/admin/reports'),
  });

  const shopsQuery = useQuery({
    queryKey: ['admin', 'shops'],
    queryFn: () => apiRequest<Shop[]>('/api/v1/admin/shops'),
    enabled: tab === 'moderation',
  });

  const productsQuery = useQuery({
    queryKey: ['admin', 'products'],
    queryFn: () => apiRequest<ProductDetail[]>('/api/v1/admin/products?status=pending'),
    enabled: tab === 'moderation',
  });

  const { data: orders = [], isLoading: loadingOrders, isError: orderError } = useQuery({
    queryKey: ['admin', 'orders'],
    queryFn: () => apiRequest<Order[]>('/api/v1/admin/orders'),
    enabled: ['orders', 'returns', 'support'].includes(tab),
  });

  const returnsQuery = useQuery({
    queryKey: ['admin', 'returns'],
    queryFn: () => apiRequest<ReturnRequest[]>('/api/v1/admin/returns'),
    enabled: tab === 'returns',
  });

  const settlementsQuery = useQuery({
    queryKey: ['admin', 'settlements'],
    queryFn: () => apiRequest<Settlement[]>('/api/v1/admin/settlements'),
    enabled: tab === 'settlements',
  });

  const ticketsQuery = useQuery({
    queryKey: ['admin', 'tickets'],
    queryFn: () => apiRequest<SupportTicket[]>('/api/v1/admin/tickets'),
    enabled: tab === 'support',
  });

  const auditLogsQuery = useQuery({
    queryKey: ['admin', 'audit'],
    queryFn: () => apiRequest<AuditLog[]>('/api/v1/admin/audit-logs?limit=80'),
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
    onMutate: () => { setMsg(null); setErr(null); },
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ['admin'] });
      setMsg('Thao tác quản trị thành công.');
      setErr(null);
    },
    onError: (e) => setErr(e.message === 'cancelled' ? null : e instanceof ApiError ? e.message : 'Thao tác thất bại.'),
  });

  const sections = {
    reports: [reportsQuery], moderation: [shopsQuery, productsQuery], orders: [],
    returns: [returnsQuery], settlements: [settlementsQuery], support: [ticketsQuery], audit: [auditLogsQuery],
  }[tab];
  const sectionLoading = sections.some(query => query.isLoading);
  const sectionError = sections.find(query => query.isError);
  if (reportsQuery.isLoading) return <div className="bm-container px-4 py-6"><LoadingState /></div>;
  return {
    viewProps: {
      tab, setTab, initialPayment, setInitialPayment, loadingOrders, orderError, msg, err, runAction, orders,
      sectionLoading, sectionError, reports: reportsQuery.data, shops: shopsQuery.data ?? [],
      products: productsQuery.data ?? [], returns: returnsQuery.data ?? [], settlements: settlementsQuery.data ?? [],
      tickets: ticketsQuery.data ?? [], auditLogs: auditLogsQuery.data ?? [],
    },
  };
}

type AdminPortalPageProps = Extract<ReturnType<typeof useAdminPortalPage>, { viewProps: object }>["viewProps"];

export class AdminPortalPage extends Component<AdminPortalPageProps> {
  render() {
    const {
      tab, setTab, initialPayment, setInitialPayment, loadingOrders, orderError, msg, err, reports, shops, runAction, products, orders,
      returns, settlements, tickets, auditLogs, sectionLoading, sectionError,
    } = this.props;
    const actions = { busy: runAction.isPending, submit: runAction.mutate };
    const byId = new Map(orders.map(order => [order.id, order]));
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
                  onClick={() => { setInitialPayment(''); setTab(t.id as typeof tab); }}

                >
                  <Icon className="h-3.5 w-3.5" />
                  {t.label}
                </button>
              );
            })}
          </div>
        </div>

        {sectionLoading && <LoadingState />}
        {sectionError && <div role="alert" className="text-sm text-bm-sale">
          Không tải được dữ liệu. <button className="underline" onClick={() => sectionError.refetch()}>Thử lại</button>
        </div>}
        {msg && <div role="status" className="rounded-xl bg-emerald-50 border border-emerald-200 p-3 text-xs text-emerald-800">{msg}</div>}
        {err && <div role="alert" className="rounded-xl bg-rose-50 border border-rose-200 p-3 text-xs text-bm-sale">{err}</div>}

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
            <h2 className="pt-5 text-lg font-semibold">Cần xử lý</h2>
            <div className="work-queue">
              {([
                ['Gian hàng chờ duyệt', reports.pending_shops, 'moderation'],
                ['Sản phẩm chờ duyệt', reports.pending_products, 'moderation'],
                ['Thanh toán chờ đối soát', reports.unknown_payments, 'orders'],
                ['Yêu cầu trả hàng', reports.open_returns, 'returns'],
              ] as const).map(([label, count, destination]) => (
                <button key={label} onClick={() => { setInitialPayment(destination === 'orders' ? 'unknown' : ''); setTab(destination); }}>
                  {label}<strong>{count}</strong><ChevronRight size={18} />
                </button>
              ))}
            </div>
          </div>
        )}

        {tab === 'moderation' && !sectionLoading && !sectionError && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="bm-card p-4 space-y-3 min-w-0">
              <h2 className="text-sm font-bold text-bm-text">Gian hàng ({shops.length})</h2>
              {[...shops].sort((a, b) => Number(b.status === 'pending') - Number(a.status === 'pending')).map(s => <ShopReview key={s.id + s.status} shop={s} {...actions} />)}
            </div>
            <div className="bm-card p-4 space-y-3 min-w-0">
              <h2 className="text-sm font-bold text-bm-text">Sản phẩm chờ duyệt ({products.length})</h2>
              {products.length === 0 ? (
                <p className="text-xs text-bm-text-muted">Không có sản phẩm nào đang chờ duyệt.</p>
              ) : (
                products.map(p => <ProductReview key={p.id} product={p} {...actions} />)
              )}
            </div>
          </div>
        )}

        {['orders', 'returns', 'support'].includes(tab) && (
          loadingOrders ? <LoadingState /> : orderError && <p role="alert">Không tải được danh sách đơn hàng.</p>
        )}
        {tab === 'orders' && !loadingOrders && !orderError && (
          <OrderLookup orders={orders} initialPayment={initialPayment}>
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
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className={`px-2 py-0.5 rounded-full border font-semibold ${st.cls}`}>{st.label}</span>
                      <span className={`px-2 py-0.5 rounded-full border font-semibold ${pt.cls}`}>{o.payment_method.toUpperCase()}: {pt.label}</span>
                      <span className="font-bold text-bm-text ml-1">{formatVND(o.total_amount)}</span>
                    </div>
                  </div>
                  <OrderDetail order={o} />
                  <PayoutInfo order={o} />
                  <fieldset disabled={actions.busy} className="flex flex-wrap gap-2">
                    {o.payment_status === 'unknown' && (
                      <>
                        <button
                          type="button"
                          onClick={() => runAction.mutate({ url: `/api/v1/admin/orders/${o.id}/reconcile-payment`, body: { outcome: 'paid', note: 'Đã xác nhận tiền vào hệ thống' } })}
                          className="px-3 py-1.5 rounded-lg font-semibold bg-emerald-600 text-white cursor-pointer"
                        >
                          {o.order_status === 'cancelled' ? 'Xác nhận tiền đến muộn và tự động hoàn tiền cho đơn đã hủy' : 'Đối soát: Paid'}
                        </button>
                        <button
                          type="button"
                          onClick={() => runAction.mutate({ url: `/api/v1/admin/orders/${o.id}/reconcile-payment`, body: { outcome: 'failed', note: 'Giao dịch không thành công' } })}
                          className="px-3 py-1.5 rounded-lg font-semibold bg-bm-sale text-white cursor-pointer"
                        >
                          Đối soát: Failed
                        </button>
                      </>
                    )}
                    {o.shipment_status === 'in_transit' && (
                      <>
                        <button
                          type="button"
                          onClick={() => runAction.mutate({ url: `/api/v1/admin/orders/${o.id}/simulate-shipment`, body: { outcome: 'delivered', note: 'Giao hàng thành công' } })}
                          className="px-3 py-1.5 rounded-lg font-semibold bm-btn-primary cursor-pointer"
                        >
                          {import.meta.env.DEV ? 'Mô phỏng' : 'Xác nhận'}: Giao thành công
                        </button>
                        <button
                          type="button"
                          onClick={() => runAction.mutate({ url: `/api/v1/admin/orders/${o.id}/simulate-shipment`, body: { outcome: 'delivery_failed', note: 'Không liên lạc được người nhận' } })}
                          className="px-3 py-1.5 rounded-lg font-semibold border border-rose-200 text-bm-sale cursor-pointer"
                        >
                          {import.meta.env.DEV ? 'Mô phỏng' : 'Xác nhận'}: Giao thất bại
                        </button>
                      </>
                    )}
                    {o.payment_method === 'cod' && o.shipment_status === 'delivered' && o.payment_status === 'unpaid' && (
                      <button
                        type="button"
                        onClick={() => runAction.mutate({ url: `/api/v1/admin/orders/${o.id}/collect-cod` })}
                        className="px-3 py-1.5 rounded-lg font-semibold bg-emerald-600 text-white cursor-pointer"
                      >
                        Xác nhận thu COD
                      </button>
                    )}
                    {o.payout_eligible && (
                      <button
                        type="button"
                        onClick={() => runAction.mutate({ url: `/api/v1/admin/orders/${o.id}/payout`, body: { note: 'Quyết toán đơn hợp lệ' } })}
                        className="px-3 py-1.5 rounded-lg font-semibold border border-bm-primary text-bm-primary hover:bg-bm-bg-soft cursor-pointer"
                      >
                        Quyết toán (Payout)
                      </button>
                    )}
                  </fieldset>
                </div>
              );
            }}
          </OrderLookup>
        )}

        {tab === 'returns' && !sectionLoading && !sectionError && (
          <div className="space-y-3">
            {!returns.length && <p>Chưa có yêu cầu trả hàng nào.</p>}
            {returns.map(r => (
              <ReturnReview key={r.id + r.status} request={r} order={byId.get(r.order_id)} {...actions} />
            ))}
          </div>
        )}

        {tab === 'settlements' && !sectionLoading && !sectionError && (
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

        {tab === 'support' && !sectionLoading && !sectionError && (
          <div className="space-y-3">
            {!tickets.length && <p>Chưa có phiếu hỗ trợ nào.</p>}
            {tickets.map(t => (
              <TicketReview key={t.id + t.updated_at} ticket={t} order={t.order_id ? byId.get(t.order_id) : undefined} {...actions} />
            ))}
          </div>
        )}

        {tab === 'audit' && !sectionLoading && !sectionError && (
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
                    <td className="uppercase font-semibold">{l.actor_role} {l.actor_id && `#${l.actor_id}`}</td>
                    <td className="font-mono text-bm-primary">{l.action}</td>
                    <td>{l.entity_type} #{l.entity_id}
                      {Object.keys(l.detail).length > 0 && <details>
                        <summary className="cursor-pointer text-bm-primary">Chi tiết</summary>
                        <pre className="whitespace-pre-wrap break-all max-w-sm">{JSON.stringify(l.detail, null, 2)}</pre>
                      </details>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    );
  }
}

export function AdminPortalRoute() {
  const state = useAdminPortalPage();
  if (!state || !("viewProps" in state)) return state;
  return <AdminPortalPage {...state.viewProps} />;
}
