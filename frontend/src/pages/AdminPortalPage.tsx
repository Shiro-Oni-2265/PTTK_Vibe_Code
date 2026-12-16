import { ShopReview, ProductReview } from '@/components/AdminReview';
import { OrderLookup, OrderDetail, PayoutInfo } from '@/components/AdminOrder';
import { RefundReview, ReturnReview, TicketReview, ticketStatuses } from '@/components/SupportCases';
import { Component, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  BarChart3, ChevronRight, ClipboardList, FileText, HelpCircle, RefreshCw, RotateCcw, ShieldCheck, Store, Wallet,
} from 'lucide-react';
import { apiRequest, ApiError } from '@/lib/api';
import { formatVND, formatVnDateTime, IS_LOCAL_DEMO, matchesVnDateRange, ORDER_STATUS_LABELS, PAYMENT_STATUS_LABELS } from '@/lib/format';
import type { Order, ProductDetail, RefundRecord, ReturnRequest, Shop, SupportTicket } from '@/types/api';
import { LoadingState } from '@/components/StateViews';

type Settlement = {
  id: number; order_id: number; order_code: string; shop_name: string; gross_amount: number;
  platform_fee: number; net_payout_amount: number; settled_at: string; note?: string | null;
};
type AuditLog = {
  id: number; actor_role: string; actor_id: number | null; action: string;
  entity_type: string; entity_id: string | number; created_at: string; detail: Record<string, unknown>;
};

const adminTabIds = ['reports', 'moderation', 'orders', 'returns', 'refunds', 'settlements', 'support', 'audit'] as const;
type AdminTab = typeof adminTabIds[number];
const adminTabSet = new Set<string>(adminTabIds);

function buildQS(entries: Record<string, string | number | undefined | null>): string {
  const sp = new URLSearchParams();
  for (const [k, v] of Object.entries(entries)) {
    if (v !== undefined && v !== null && String(v).trim() !== '') {
      sp.set(k, String(v).trim());
    }
  }
  const s = sp.toString();
  return s ? `?${s}` : '';
}

function useAdminPortalPage() {
  const qc = useQueryClient();
  const [params, setParams] = useSearchParams();
  const rawTab = params.get('tab') || 'reports';
  const tab: AdminTab = adminTabSet.has(rawTab) ? (rawTab as AdminTab) : 'reports';
  const query = params.get('q') || '';
  const statusFilter = params.get('status') || '';
  const paymentFilter = params.get('payment') || '';
  const dateFrom = params.get('from') || '';
  const dateTo = params.get('to') || '';
  const focusId = params.get('id') || '';
  const auditEntity = params.get('entity_type') || '';
  const auditEntityId = params.get('entity_id') || '';

  const [eligibleOnly, setEligibleOnly] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const updateParams = (patch: Record<string, string>) => {
    const next = new URLSearchParams(params);
    for (const [k, v] of Object.entries(patch)) {
      if (v) next.set(k, v);
      else next.delete(k);
    }
    setParams(next, { replace: true });
  };

  const setAuditEntity = (v: string) => updateParams({ entity_type: v });
  const setAuditEntityId = (v: string) => updateParams({ entity_id: v });
  const openEntityAudit = (entityType: string, entityId: string | number) => {
    setEligibleOnly(false);
    updateParams({
      tab: 'audit',
      entity_type: entityType,
      entity_id: String(entityId),
      q: '',
      status: '',
      payment: '',
      id: '',
    });
  };

  const setTab = (nextTab: AdminTab) => {
    setEligibleOnly(false);
    updateParams({ tab: nextTab === 'reports' ? '' : nextTab, status: '', payment: '', id: '', entity_type: '', entity_id: '' });
  };

  const jumpTo = (nextTab: AdminTab, filters: { status?: string; payment?: string; q?: string } = {}) => {
    setEligibleOnly(false);
    updateParams({
      tab: nextTab === 'reports' ? '' : nextTab,
      status: filters.status ?? '',
      payment: filters.payment ?? '',
      q: filters.q ?? '',
      id: '',
      entity_type: '',
      entity_id: '',
    });
  };

  const resetFilters = () => {
    setEligibleOnly(false);
    updateParams({ q: '', status: '', payment: '', from: '', to: '', id: '', entity_type: '', entity_id: '' });
  };

  const reportsQuery = useQuery({
    queryKey: ['admin', 'reports'],
    queryFn: () => apiRequest<Record<string, number>>('/api/v1/admin/reports'),
  });

  const shopsQuery = useQuery({
    queryKey: ['admin', 'shops', statusFilter, query],
    queryFn: () => apiRequest<Shop[]>('/api/v1/admin/shops' + buildQS({ status: statusFilter, q: query })),
    enabled: tab === 'moderation',
    placeholderData: keepPreviousData,
  });

  const productsQuery = useQuery({
    queryKey: ['admin', 'products', statusFilter, query],
    queryFn: () => apiRequest<ProductDetail[]>('/api/v1/admin/products' + buildQS({ status: statusFilter || 'pending', q: query })),
    enabled: tab === 'moderation',
    placeholderData: keepPreviousData,
  });

  const ordersQuery = useQuery({
    queryKey: ['admin', 'orders', statusFilter, paymentFilter, query, dateFrom, dateTo],
    queryFn: () => apiRequest<Order[]>('/api/v1/admin/orders' + buildQS({
      order_status: statusFilter,
      payment_status: paymentFilter,
      q: query,
      date_from: dateFrom,
      date_to: dateTo,
    })),
    enabled: tab === 'orders',
    placeholderData: keepPreviousData,
  });

  const ordersLookupQuery = useQuery({
    queryKey: ['admin', 'orders-lookup'],
    queryFn: () => apiRequest<Order[]>('/api/v1/admin/orders'),
    enabled: ['returns', 'support'].includes(tab),
  });

  const returnsQuery = useQuery({
    queryKey: ['admin', 'returns', statusFilter, query],
    queryFn: () => apiRequest<ReturnRequest[]>('/api/v1/admin/returns' + buildQS({ status: statusFilter, q: query })),
    enabled: tab === 'returns',
    placeholderData: keepPreviousData,
  });

  const refundsQuery = useQuery({
    queryKey: ['admin', 'refunds', statusFilter, query],
    queryFn: () => apiRequest<RefundRecord[]>('/api/v1/admin/refunds' + buildQS({ status: statusFilter, q: query })),
    enabled: tab === 'refunds',
    placeholderData: keepPreviousData,
  });

  const settlementsQuery = useQuery({
    queryKey: ['admin', 'settlements', query],
    queryFn: () => apiRequest<Settlement[]>('/api/v1/admin/settlements' + buildQS({ q: query })),
    enabled: tab === 'settlements',
    placeholderData: keepPreviousData,
  });

  const ticketsQuery = useQuery({
    queryKey: ['admin', 'tickets', statusFilter, query],
    queryFn: () => apiRequest<SupportTicket[]>('/api/v1/admin/tickets' + buildQS({ status: statusFilter, q: query })),
    enabled: tab === 'support',
    placeholderData: keepPreviousData,
  });

  const auditLogsQuery = useQuery({
    queryKey: ['admin', 'audit', query, auditEntity, auditEntityId],
    queryFn: () => apiRequest<AuditLog[]>('/api/v1/admin/audit-logs' + buildQS({
      limit: 100,
      q: query,
      entity_type: auditEntity,
      entity_id: auditEntityId,
    })),
    enabled: tab === 'audit',
    placeholderData: keepPreviousData,
  });

  const runAction = useMutation({
    mutationFn: async ({ url, body }: { url: string; body?: Record<string, unknown>; onDone?: () => void }) => {
      const transfer = url.endsWith('/payout') || body?.action === 'approve_refund' || url.includes('/refunds/');
      if (!IS_LOCAL_DEMO && transfer && !window.confirm(
        'Hệ thống chỉ ghi nhận giao dịch. Bạn đã chuyển tiền và kiểm tra chứng từ chưa?'
      )) throw new Error('cancelled');
      return apiRequest(url, { method: 'POST', body: body ? JSON.stringify(body) : undefined });
    },
    onMutate: () => { setMsg(null); setErr(null); },
    onSuccess: async (_, vars) => {
      await Promise.all([
        'admin', 'seller', 'orders', 'order', 'checkout-group', 'products', 'product', 'search', 'shop-vouchers', 'shops', 'shop', 'support', 'auth',
      ].map(key => qc.invalidateQueries({ queryKey: [key] })));
      vars.onDone?.();
      setMsg('Thao tác quản trị thành công.');
      setErr(null);
    },
    onError: (e) => setErr(e.message === 'cancelled' ? null : e instanceof ApiError ? e.message : 'Thao tác thất bại.'),
  });

  const sections = {
    reports: [reportsQuery],
    moderation: [shopsQuery, productsQuery],
    orders: [],
    returns: [returnsQuery],
    refunds: [refundsQuery],
    settlements: [settlementsQuery],
    support: [ticketsQuery],
    audit: [auditLogsQuery],
  }[tab];

  const sectionLoading = sections.some(q => q.isLoading && q.data === undefined);
  const sectionError = sections.find(q => q.isError);
  if (reportsQuery.isLoading) return <div className="bm-container px-4 py-6"><LoadingState /></div>;

  return {
    viewProps: {
      tab, setTab, jumpTo, query, statusFilter, paymentFilter, dateFrom, dateTo, focusId,
      eligibleOnly, setEligibleOnly, auditEntity, setAuditEntity, auditEntityId, setAuditEntityId, openEntityAudit, updateParams, resetFilters,
      loadingOrders: ordersQuery.isLoading && ordersQuery.data === undefined,
      fetchingOrders: ordersQuery.isFetching,
      orderError: ordersQuery.isError,
      loadingLookup: ordersLookupQuery.isLoading,
      lookupError: ordersLookupQuery.isError,
      msg, err, runAction,
      orders: ordersQuery.data ?? [],
      lookupOrders: ordersLookupQuery.data ?? [],
      sectionLoading, sectionError,
      reports: reportsQuery.data,
      shops: shopsQuery.data ?? [],
      products: productsQuery.data ?? [],
      returns: returnsQuery.data ?? [],
      refunds: refundsQuery.data ?? [],
      settlements: settlementsQuery.data ?? [],
      tickets: ticketsQuery.data ?? [],
      auditLogs: auditLogsQuery.data ?? [],
    },
  };
}

type AdminPortalPageProps = Extract<ReturnType<typeof useAdminPortalPage>, { viewProps: object }>["viewProps"];

export class AdminPortalPage extends Component<AdminPortalPageProps> {
  render() {
    const {
      tab, setTab, jumpTo, query, statusFilter, paymentFilter, dateFrom, dateTo, focusId,
      eligibleOnly, setEligibleOnly, auditEntity, setAuditEntity, auditEntityId, setAuditEntityId, openEntityAudit, updateParams, resetFilters,
      loadingOrders, fetchingOrders, orderError, loadingLookup, lookupError,
      msg, err, reports, shops, runAction, products, orders, lookupOrders,
      returns, refunds, settlements, tickets, auditLogs, sectionLoading, sectionError,
    } = this.props;
    const actions = { busy: runAction.isPending, submit: runAction.mutate, onViewAudit: openEntityAudit };
    const byId = new Map(lookupOrders.map(order => [order.id, order]));

    const filteredSettlements = settlements.filter(s => matchesVnDateRange(s.settled_at, dateFrom, dateTo));
    const filteredAudit = auditLogs.filter(l => matchesVnDateRange(l.created_at, dateFrom, dateTo));
    const filteredReturns = returns.filter(r => matchesVnDateRange(r.created_at, dateFrom, dateTo));
    const filteredRefunds = refunds.filter(rf => matchesVnDateRange(rf.created_at, dateFrom, dateTo));
    const filteredTickets = tickets.filter(t => matchesVnDateRange(t.created_at, dateFrom, dateTo));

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
              { id: 'orders', label: IS_LOCAL_DEMO ? 'Đơn & Mô phỏng' : 'Đơn & giao hàng', icon: ClipboardList },
              { id: 'returns', label: 'Trả hàng', icon: RotateCcw },
              { id: 'refunds', label: 'Hoàn tiền', icon: RefreshCw },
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
                  onClick={() => setTab(t.id as AdminTab)}
                >
                  <Icon className="h-3.5 w-3.5" />
                  {t.label}
                </button>
              );
            })}
          </div>
        </div>

        {sectionLoading && <LoadingState />}
        {sectionError && (
          <div role="alert" className="text-sm text-bm-sale">
            Không tải được dữ liệu. <button type="button" className="underline" onClick={() => sectionError.refetch()}>Thử lại</button>
          </div>
        )}
        {msg && <div role="status" className="rounded-xl bg-emerald-50 border border-emerald-200 p-3 text-xs text-emerald-800">{msg}</div>}
        {err && <div role="alert" className="rounded-xl bg-rose-50 border border-rose-200 p-3 text-xs text-bm-sale">{err}</div>}

        {tab === 'reports' && reports && (
          <div className="space-y-4">
            <div className="portal-stats">
              <div className="bm-card p-4">
                <p className="text-xs text-bm-text-muted">GMV tổng (không hủy)</p>
                <p className="text-xl font-bold text-bm-text mt-1 tabular-nums">{formatVND(reports.gmv)}</p>
              </div>
              <div className="bm-card p-4">
                <p className="text-xs text-bm-text-muted">Doanh thu ròng (đã thu − hoàn hàng)</p>
                <p className="text-xl font-bold text-bm-text mt-1 tabular-nums">{formatVND(reports.net_revenue ?? reports.delivered_gmv)}</p>
              </div>
              <div className="bm-card p-4">
                <p className="text-xs text-bm-text-muted">Phí nền tảng 5% (dự kiến / đã quyết toán)</p>
                <p className="text-xl font-bold text-bm-primary mt-1 tabular-nums">
                  {formatVND(reports.estimated_platform_fee ?? reports.platform_fee_total)}
                  <span className="block text-xs font-medium text-bm-text-muted">
                    Đã quyết toán: {formatVND(reports.settled_platform_fee ?? 0)}
                  </span>
                </p>
              </div>
              <div className="bm-card p-4">
                <p className="text-xs text-bm-text-muted">Đã hoàn khách / Đã trả gian hàng</p>
                <p className="text-xl font-bold text-bm-sale mt-1 tabular-nums">
                  {formatVND(reports.refund_total)}
                  <span className="block text-xs font-semibold text-emerald-700">
                    Payout đã chi: {formatVND(reports.payout_total)}
                  </span>
                </p>
              </div>
            </div>
            <div className="bm-card p-4 grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs tabular-nums">
              <div>
                <span className="text-bm-text-muted block">Doanh thu hàng đã thu</span>
                <strong className="text-bm-text">{formatVND(reports.collected_revenue ?? reports.delivered_gmv)}</strong>
              </div>
              <div>
                <span className="text-bm-text-muted block">Hoàn tiền hàng / Hoàn phí ship</span>
                <strong className="text-bm-sale">
                  {formatVND(reports.merchandise_refund_total ?? 0)} / {formatVND(reports.shipping_refund_total ?? 0)}
                </strong>
              </div>
              <div>
                <span className="text-bm-text-muted block">Phí vận chuyển đã thu</span>
                <strong className="text-bm-text">{formatVND(reports.collected_shipping_total ?? 0)}</strong>
              </div>
              <div>
                <span className="text-bm-text-muted block">Tổng shop được nhận (dự kiến)</span>
                <strong className="text-emerald-700">{formatVND(reports.expected_seller_net ?? 0)}</strong>
              </div>
            </div>
            <div className="bm-card p-4 space-y-2">
              <h2 className="text-sm font-bold text-bm-text">Hiệu suất xử lý của Quản trị viên hiện tại</h2>
              <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5 text-xs tabular-nums">
                <div className="rounded-lg bg-bm-bg border border-bm-border p-2.5">
                  <span className="text-bm-text-muted block">Gian hàng đã duyệt</span>
                  <strong className="text-base text-bm-primary">{reports.approved_shop_count ?? 0}</strong>
                </div>
                <div className="rounded-lg bg-bm-bg border border-bm-border p-2.5">
                  <span className="text-bm-text-muted block">Sản phẩm đã duyệt</span>
                  <strong className="text-base text-bm-primary">{reports.approved_product_count ?? 0}</strong>
                </div>
                <div className="rounded-lg bg-bm-bg border border-bm-border p-2.5">
                  <span className="text-bm-text-muted block">Phiếu hỗ trợ đã đóng</span>
                  <strong className="text-base text-emerald-700">{reports.resolved_ticket_count ?? 0}</strong>
                </div>
                <div className="rounded-lg bg-bm-bg border border-bm-border p-2.5">
                  <span className="text-bm-text-muted block">Khoản hoàn đã xử lý</span>
                  <strong className="text-base text-bm-sale">{reports.processed_refund_count ?? 0}</strong>
                </div>
                <div className="rounded-lg bg-bm-bg border border-bm-border p-2.5">
                  <span className="text-bm-text-muted block">Giao dịch quyết toán</span>
                  <strong className="text-base text-emerald-700">{reports.settlement_count ?? 0}</strong>
                </div>
              </div>
            </div>
            <h2 className="pt-5 text-lg font-semibold">Cần xử lý</h2>
            <div className="work-queue">
              <button type="button" onClick={() => jumpTo('moderation', { status: 'pending' })}>
                Gian hàng chờ duyệt<strong className="tabular-nums">{reports.pending_shops}</strong><ChevronRight size={18} />
              </button>
              <button type="button" onClick={() => jumpTo('moderation', { status: 'pending' })}>
                Sản phẩm chờ duyệt<strong className="tabular-nums">{reports.pending_products}</strong><ChevronRight size={18} />
              </button>
              <button type="button" onClick={() => jumpTo('orders', { payment: 'unknown' })}>
                Thanh toán chờ đối soát<strong className="tabular-nums">{reports.unknown_payments}</strong><ChevronRight size={18} />
              </button>
              <button type="button" onClick={() => jumpTo('returns', {})}>
                Yêu cầu trả hàng<strong className="tabular-nums">{reports.open_returns}</strong><ChevronRight size={18} />
              </button>
              <button type="button" onClick={() => jumpTo('refunds', { status: 'failed' })}>
                Hoàn tiền lỗi / chờ xử lý<strong className="tabular-nums">{reports.failed_refunds ?? 0}</strong><ChevronRight size={18} />
              </button>
            </div>
          </div>
        )}

        {tab === 'moderation' && (
          <div className="space-y-4">
            <div className="bm-card p-3 flex flex-wrap gap-3 text-sm items-center">
              <input
                type="search"
                value={query}
                onChange={e => updateParams({ q: e.target.value })}
                placeholder="Tìm gian hàng hoặc sản phẩm"
                aria-label="Tìm kiểm duyệt"
                className="border border-bm-border rounded-lg p-2 flex-1 min-w-[200px] bg-white"
              />
              <select
                aria-label="Trạng thái kiểm duyệt"
                value={statusFilter}
                onChange={e => updateParams({ status: e.target.value })}
                className="border border-bm-border rounded-lg p-2 bg-white"
              >
                <option value="">Tất cả gian hàng / SP chờ duyệt</option>
                <option value="pending">Chờ duyệt</option>
                <option value="approved">Đã duyệt</option>
                <option value="rejected">Đã từ chối</option>
                <option value="suspended">Tạm ngưng (Shop)</option>
                <option value="hidden">Đang tạm ẩn (SP)</option>
              </select>
              {(query || statusFilter || focusId) && (
                <button type="button" className="text-xs font-semibold text-bm-primary hover:underline" onClick={resetFilters}>
                  Xóa bộ lọc
                </button>
              )}
            </div>
            {!sectionLoading && !sectionError && (
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                <div className="bm-card p-4 space-y-3 min-w-0">
                  <h2 className="text-sm font-bold text-bm-text">Gian hàng ({shops.length})</h2>
                  {!shops.length ? (
                    <p className="text-xs text-bm-text-muted">Không có gian hàng phù hợp.</p>
                  ) : (
                    [...shops]
                      .sort((a, b) => Number(b.status === 'pending') - Number(a.status === 'pending'))
                      .map(s => <ShopReview key={s.id + s.status} shop={s} highlighted={focusId === String(s.id)} {...actions} />)
                  )}
                </div>
                <div className="bm-card p-4 space-y-3 min-w-0">
                  <h2 className="text-sm font-bold text-bm-text">
                    Sản phẩm {statusFilter === 'pending' || !statusFilter ? 'chờ duyệt' : ''} ({products.length})
                  </h2>
                  {products.length === 0 ? (
                    <p className="text-xs text-bm-text-muted">Không có sản phẩm nào phù hợp.</p>
                  ) : (
                    products.map(p => <ProductReview key={p.id + p.status} product={p} highlighted={focusId === String(p.id)} {...actions} />)
                  )}
                </div>
              </div>
            )}
          </div>
        )}

        {['returns', 'support'].includes(tab) && (
          loadingLookup ? <LoadingState /> : lookupError && <p role="alert" className="text-xs text-bm-sale">Không tải được danh sách đơn đối chiếu.</p>
        )}

        {tab === 'orders' && (
          orderError ? (
            <p role="alert" className="text-xs text-bm-sale">Không tải được danh sách đơn hàng.</p>
          ) : (
            <OrderLookup
              orders={orders}
              query={query}
              onQueryChange={v => updateParams({ q: v })}
              status={statusFilter}
              onStatusChange={v => updateParams({ status: v })}
              payment={paymentFilter}
              onPaymentChange={v => updateParams({ payment: v })}
              dateFrom={dateFrom}
              onDateFromChange={v => updateParams({ from: v })}
              dateTo={dateTo}
              onDateToChange={v => updateParams({ to: v })}
              eligible={eligibleOnly}
              onEligibleChange={setEligibleOnly}
              onReset={resetFilters}
              isFetching={fetchingOrders || loadingOrders}
            >
              {(o) => {
                const st = ORDER_STATUS_LABELS[o.order_status] || { label: o.order_status, cls: 'bg-slate-100' };
                const pt = PAYMENT_STATUS_LABELS[o.payment_status] || { label: o.payment_status, cls: 'bg-slate-100' };
                return (
                  <div
                    key={o.id}
                    className={`bm-card p-4 space-y-2.5 text-xs ${focusId === String(o.id) ? 'border-bm-primary ring-2 ring-bm-primary/20' : ''}`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <span className="font-bold text-sm text-bm-primary">{o.order_code}</span>
                        <span className="ml-2 text-bm-text-muted">{o.shop_name} • Khách: {o.customer_name}</span>
                      </div>
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className={`px-2 py-0.5 rounded-full border font-semibold ${st.cls}`}>{st.label}</span>
                        <span className={`px-2 py-0.5 rounded-full border font-semibold ${pt.cls}`}>{o.payment_method.toUpperCase()}: {pt.label}</span>
                        <span className="font-bold text-bm-text ml-1 tabular-nums">{formatVND(o.total_amount)}</span>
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
                            {IS_LOCAL_DEMO ? 'Mô phỏng' : 'Xác nhận'}: Giao thành công
                          </button>
                          <button
                            type="button"
                            onClick={() => runAction.mutate({ url: `/api/v1/admin/orders/${o.id}/simulate-shipment`, body: { outcome: 'delivery_failed', note: 'Không liên lạc được người nhận' } })}
                            className="px-3 py-1.5 rounded-lg font-semibold border border-rose-200 text-bm-sale cursor-pointer"
                          >
                            {IS_LOCAL_DEMO ? 'Mô phỏng' : 'Xác nhận'}: Giao thất bại
                          </button>
                        </>
                      )}
                      {o.shipment_status === 'delivery_failed' && (
                        <>
                          <button
                            type="button"
                            onClick={() => runAction.mutate({ url: `/api/v1/admin/orders/${o.id}/simulate-shipment`, body: { outcome: 'redeliver', note: 'Sắp xếp giao lại cho khách' } })}
                            className="px-3 py-1.5 rounded-lg font-semibold bm-btn-primary cursor-pointer"
                          >
                            {IS_LOCAL_DEMO ? 'Mô phỏng' : 'Xác nhận'}: Giao lại
                          </button>
                          <button
                            type="button"
                            onClick={() => runAction.mutate({ url: `/api/v1/admin/orders/${o.id}/simulate-shipment`, body: { outcome: 'return_to_sender', note: 'Chuyển hoàn kiện hàng về shop' } })}
                            className="px-3 py-1.5 rounded-lg font-semibold border border-rose-200 text-bm-sale cursor-pointer"
                          >
                            Chuyển hoàn về shop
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
                      <button
                        type="button"
                        onClick={() => openEntityAudit('order', o.id)}
                        className="px-3 py-1.5 rounded-lg font-semibold border border-bm-border bg-white text-bm-text hover:bg-bm-bg-soft cursor-pointer"
                      >
                        Xem nhật ký đơn #{o.id}
                      </button>
                    </fieldset>
                  </div>
                );
              }}
            </OrderLookup>
          )
        )}

        {tab === 'returns' && (
          <div className="space-y-3">
            <div className="bm-card p-3 flex flex-wrap gap-3 text-sm items-center">
              <input
                type="search"
                value={query}
                onChange={e => updateParams({ q: e.target.value })}
                placeholder="Mã đơn, vận đơn gửi trả, lý do"
                aria-label="Tìm yêu cầu trả hàng"
                className="border border-bm-border rounded-lg p-2 flex-1 min-w-[200px] bg-white"
              />
              <select
                aria-label="Trạng thái trả hàng"
                value={statusFilter}
                onChange={e => updateParams({ status: e.target.value })}
                className="border border-bm-border rounded-lg p-2 bg-white"
              >
                <option value="">Tất cả trạng thái</option>
                <option value="requested">Chờ xét duyệt</option>
                <option value="seller_responded">Shop đã phản hồi</option>
                <option value="authorized">Chờ khách gửi hàng</option>
                <option value="shipped">Chờ shop nhận hàng</option>
                <option value="received">Đã nhận hàng trả</option>
                <option value="approved">Đã duyệt (chờ hoàn tiền)</option>
                <option value="refunded">Đã hoàn tiền</option>
                <option value="rejected">Đã từ chối</option>
              </select>
              <input type="date" aria-label="Từ ngày" value={dateFrom} onChange={e => updateParams({ from: e.target.value })} className="border border-bm-border rounded-lg p-2 bg-white" />
              <input type="date" aria-label="Đến ngày" value={dateTo} onChange={e => updateParams({ to: e.target.value })} className="border border-bm-border rounded-lg p-2 bg-white" />
              {(query || statusFilter || dateFrom || dateTo || focusId) && (
                <button type="button" className="text-xs font-semibold text-bm-primary hover:underline" onClick={resetFilters}>Xóa bộ lọc</button>
              )}
            </div>
            {!sectionLoading && !sectionError && (
              <>
                {!filteredReturns.length && <p className="text-xs text-bm-text-muted">Chưa có yêu cầu trả hàng nào.</p>}
                {filteredReturns.map(r => (
                  <ReturnReview
                    key={r.id + r.status + (r.refunded_at ?? '')}
                    request={r}
                    order={byId.get(r.order_id)}
                    highlighted={focusId === String(r.id)}
                    {...actions}
                  />
                ))}
              </>
            )}
          </div>
        )}

        {tab === 'refunds' && (
          <div className="space-y-3">
            <div className="bm-card p-3 flex flex-wrap gap-3 text-sm items-center">
              <input
                type="search"
                value={query}
                onChange={e => updateParams({ q: e.target.value })}
                placeholder="Mã đơn hàng hoặc lý do hoàn tiền"
                aria-label="Tìm khoản hoàn tiền"
                className="border border-bm-border rounded-lg p-2 flex-1 min-w-[200px] bg-white"
              />
              <select
                aria-label="Trạng thái hoàn tiền"
                value={statusFilter}
                onChange={e => updateParams({ status: e.target.value })}
                className="border border-bm-border rounded-lg p-2 bg-white"
              >
                <option value="">Tất cả trạng thái</option>
                <option value="failed">Thất bại</option>
                <option value="pending">Đang chờ</option>
                <option value="succeeded">Thành công</option>
              </select>
              <input type="date" aria-label="Từ ngày" value={dateFrom} onChange={e => updateParams({ from: e.target.value })} className="border border-bm-border rounded-lg p-2 bg-white" />
              <input type="date" aria-label="Đến ngày" value={dateTo} onChange={e => updateParams({ to: e.target.value })} className="border border-bm-border rounded-lg p-2 bg-white" />
              {(query || statusFilter || dateFrom || dateTo || focusId) && (
                <button type="button" className="text-xs font-semibold text-bm-primary hover:underline" onClick={resetFilters}>Xóa bộ lọc</button>
              )}
            </div>
            {!sectionLoading && !sectionError && (
              <>
                {!filteredRefunds.length && <p className="text-xs text-bm-text-muted">Chưa có khoản hoàn tiền nào phù hợp.</p>}
                {filteredRefunds.map(rf => (
                  <RefundReview
                    key={rf.id + rf.status + rf.attempt_count}
                    refund={rf}
                    highlighted={focusId === String(rf.id)}
                    {...actions}
                  />
                ))}
              </>
            )}
          </div>
        )}

        {tab === 'settlements' && (
          <div className="space-y-3">
            <div className="bm-card p-3 flex flex-wrap gap-3 text-sm items-center">
              <input
                type="search"
                value={query}
                onChange={e => updateParams({ q: e.target.value })}
                placeholder="Tìm theo mã đơn hàng"
                aria-label="Tìm quyết toán"
                className="border border-bm-border rounded-lg p-2 flex-1 min-w-[200px] bg-white"
              />
              <input type="date" aria-label="Từ ngày" value={dateFrom} onChange={e => updateParams({ from: e.target.value })} className="border border-bm-border rounded-lg p-2 bg-white" />
              <input type="date" aria-label="Đến ngày" value={dateTo} onChange={e => updateParams({ to: e.target.value })} className="border border-bm-border rounded-lg p-2 bg-white" />
              {(query || dateFrom || dateTo || focusId) && (
                <button type="button" className="text-xs font-semibold text-bm-primary hover:underline" onClick={resetFilters}>Xóa bộ lọc</button>
              )}
            </div>
            {!sectionLoading && !sectionError && (
              <div className="bm-card p-4 overflow-x-auto">
                <table className="w-full text-xs tabular-nums">
                  <thead>
                    <tr className="text-left text-bm-text-muted border-b border-bm-border">
                      <th className="py-2">Đơn hàng</th>
                      <th>Gian hàng</th>
                      <th>Doanh thu hàng ròng</th>
                      <th>Phí 5%</th>
                      <th>Thực nhận (Payout)</th>
                      <th>Ngày quyết toán</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#edf0f4]">
                    {filteredSettlements.map((s) => (
                      <tr key={s.id} className={focusId === String(s.id) ? 'bg-bm-bg-soft' : ''}>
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
                {!filteredSettlements.length && <p className="text-xs text-bm-text-muted py-3">Không có bản ghi quyết toán phù hợp.</p>}
              </div>
            )}
          </div>
        )}

        {tab === 'support' && (
          <div className="space-y-3">
            <div className="bm-card p-3 flex flex-wrap gap-3 text-sm items-center">
              <input
                type="search"
                value={query}
                onChange={e => updateParams({ q: e.target.value })}
                placeholder="Tiêu đề hoặc nội dung phiếu hỗ trợ"
                aria-label="Tìm phiếu hỗ trợ"
                className="border border-bm-border rounded-lg p-2 flex-1 min-w-[200px] bg-white"
              />
              <select
                aria-label="Trạng thái hỗ trợ"
                value={statusFilter}
                onChange={e => updateParams({ status: e.target.value })}
                className="border border-bm-border rounded-lg p-2 bg-white"
              >
                <option value="">Tất cả trạng thái</option>
                {Object.entries(ticketStatuses).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
              </select>
              <input type="date" aria-label="Từ ngày" value={dateFrom} onChange={e => updateParams({ from: e.target.value })} className="border border-bm-border rounded-lg p-2 bg-white" />
              <input type="date" aria-label="Đến ngày" value={dateTo} onChange={e => updateParams({ to: e.target.value })} className="border border-bm-border rounded-lg p-2 bg-white" />
              {(query || statusFilter || dateFrom || dateTo || focusId) && (
                <button type="button" className="text-xs font-semibold text-bm-primary hover:underline" onClick={resetFilters}>Xóa bộ lọc</button>
              )}
            </div>
            {!sectionLoading && !sectionError && (
              <>
                {!filteredTickets.length && <p className="text-xs text-bm-text-muted">Chưa có phiếu hỗ trợ nào.</p>}
                {filteredTickets.map(t => (
                  <TicketReview
                    key={t.id + t.updated_at}
                    ticket={t}
                    order={t.order_id ? byId.get(t.order_id) : undefined}
                    highlighted={focusId === String(t.id)}
                    {...actions}
                  />
                ))}
              </>
            )}
          </div>
        )}

        {tab === 'audit' && (
          <div className="space-y-3">
            <div className="bm-card p-3 flex flex-wrap gap-3 text-sm items-center">
              <input
                type="search"
                value={query}
                onChange={e => updateParams({ q: e.target.value })}
                placeholder="Hành động, ID đối tượng hoặc chi tiết"
                aria-label="Tìm nhật ký"
                className="border border-bm-border rounded-lg p-2 flex-1 min-w-[200px] bg-white"
              />
              <select
                aria-label="Loại đối tượng"
                value={auditEntity}
                onChange={e => setAuditEntity(e.target.value)}
                className="border border-bm-border rounded-lg p-2 bg-white"
              >
                <option value="">Tất cả đối tượng</option>
                <option value="order">Đơn hàng</option>
                <option value="return_request">Trả hàng</option>
                <option value="refund">Hoàn tiền</option>
                <option value="settlement">Quyết toán</option>
                <option value="product">Sản phẩm</option>
                <option value="shop">Gian hàng</option>
                <option value="voucher">Voucher</option>
                <option value="support_ticket">Hỗ trợ</option>
              </select>
              <input
                type="text"
                aria-label="ID đối tượng"
                value={auditEntityId}
                onChange={e => setAuditEntityId(e.target.value)}
                placeholder="Mã ID chính xác (VD: 123)"
                className="border border-bm-border rounded-lg p-2 w-44 bg-white"
              />
              <input type="date" aria-label="Từ ngày" value={dateFrom} onChange={e => updateParams({ from: e.target.value })} className="border border-bm-border rounded-lg p-2 bg-white" />
              <input type="date" aria-label="Đến ngày" value={dateTo} onChange={e => updateParams({ to: e.target.value })} className="border border-bm-border rounded-lg p-2 bg-white" />
              {(query || auditEntity || auditEntityId || dateFrom || dateTo || focusId) && (
                <button type="button" className="text-xs font-semibold text-bm-primary hover:underline" onClick={resetFilters}>Xóa bộ lọc</button>
              )}
            </div>
            {!sectionLoading && !sectionError && (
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
                    {filteredAudit.map((l) => (
                      <tr key={l.id} className={focusId === String(l.id) ? 'bg-bm-bg-soft' : ''}>
                        <td className="py-2 text-bm-text-muted">{formatVnDateTime(l.created_at)}</td>
                        <td className="uppercase font-semibold">{l.actor_role} {l.actor_id && `#${l.actor_id}`}</td>
                        <td className="font-mono text-bm-primary">{l.action}</td>
                        <td>{l.entity_type} #{l.entity_id}
                          {Object.keys(l.detail).length > 0 && (
                            <details>
                              <summary className="cursor-pointer text-bm-primary">Chi tiết</summary>
                              <pre className="whitespace-pre-wrap break-all max-w-sm">{JSON.stringify(l.detail, null, 2)}</pre>
                            </details>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {!filteredAudit.length && <p className="text-xs text-bm-text-muted py-3">Không có nhật ký phù hợp.</p>}
              </div>
            )}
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
