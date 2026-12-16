import { Component } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Box, ChevronRight, ClipboardList, LayoutDashboard, RotateCcw, Store, Tag, Wallet } from 'lucide-react';
import { apiRequest } from '@/lib/api';
import { formatVND } from '@/lib/format';
import type { Category, Order, ProductDetail, ProductTypeSchema, ReturnRequest, Shop, Voucher } from '@/types/api';
import { LoadingState } from '@/components/StateViews';
import { SellerCatalog, SellerVouchers, ShopProfile } from './SellerCatalog';
import { SellerOrders, SellerReturns, SellerSettlements } from './SellerOrders';

const tabs = [
  { id: 'overview', label: 'Tổng quan', icon: LayoutDashboard },
  { id: 'products', label: 'Sản phẩm và tồn kho', icon: Box },
  { id: 'orders', label: 'Đơn hàng', icon: ClipboardList },
  { id: 'returns', label: 'Trả hàng', icon: RotateCcw },
  { id: 'vouchers', label: 'Voucher', icon: Tag },
  { id: 'settlements', label: 'Quyết toán / Đối soát', icon: Wallet },
] as const;

type SellerTabId = typeof tabs[number]['id'];
const tabIds = new Set<string>(tabs.map(t => t.id));

interface Overview {
  approved_products: number;
  active_listing_count?: number;
  total_products: number;
  pending_orders: number;
  pending_order_count?: number;
  open_returns?: number;
  failed_refunds?: number;
  gross_gmv?: number;
  collected_revenue?: number;
  delivered_revenue: number;
  net_revenue?: number;
  refund_total?: number;
  merchandise_refund_total?: number;
  shipping_refund_total?: number;
  collected_shipping_total?: number;
  estimated_platform_fee?: number;
  settled_platform_fee?: number;
  expected_seller_net?: number;
  settled_payout: number;
}

export interface SellerSettlementStatement {
  shop_id: number;
  shop_name: string;
  settled_total: number;
  platform_fee_total: number;
  pending_estimated_total: number;
  settlements: Array<{
    id: number;
    order_id: number;
    order_code: string;
    gross_amount: number;
    platform_fee: number;
    net_payout_amount: number;
    note: string | null;
    settled_at: string;
  }>;
  pending_orders: Array<{
    order_id: number;
    order_code: string;
    order_status: string;
    payment_status: string;
    delivered_at: string | null;
    payout_available_at: string | null;
    payout_eligible: boolean;
    block_reason: string | null;
    subtotal: number;
    voucher_discount: number;
    net_merchandise_amount: number;
    estimated_platform_fee: number;
    estimated_net_payout: number;
  }>;
}

interface Change {
  path: string;
  method?: 'POST' | 'PUT' | 'PATCH' | 'DELETE';
  body?: object;
  message: string;
  done?: () => void;
}

function useSellerData<T>(key: string, enabled = true) {
  return useQuery({
    queryKey: ['seller', key],
    queryFn: () => apiRequest<T>('/api/v1/seller/' + key),
    enabled,
  });
}

function useSellerPortalPage() {
  const qc = useQueryClient();
  const [params, setParams] = useSearchParams();
  const rawTab = params.get('tab') || 'overview';
  const tab: SellerTabId = tabIds.has(rawTab) ? (rawTab as SellerTabId) : 'overview';
  const query = params.get('q') || '';
  const statusFilter = params.get('status') || '';
  const dateFrom = params.get('from') || '';
  const dateTo = params.get('to') || '';
  const focusId = params.get('id') || '';

  const updateParams = (patch: Record<string, string>) => {
    const next = new URLSearchParams(params);
    for (const [k, v] of Object.entries(patch)) {
      if (v) next.set(k, v);
      else next.delete(k);
    }
    setParams(next, { replace: true });
  };

  const setTab = (nextTab: SellerTabId) => {
    updateParams({ tab: nextTab === 'overview' ? '' : nextTab, status: '', id: '' });
  };
  const setQuery = (v: string) => updateParams({ q: v });
  const setStatusFilter = (v: string) => updateParams({ status: v });
  const setDateFrom = (v: string) => updateParams({ from: v });
  const setDateTo = (v: string) => updateParams({ to: v });
  const clearFilters = () => updateParams({ q: '', status: '', from: '', to: '', id: '' });

  const shop = useSellerData<Shop>('shop');
  const overview = useSellerData<Overview>('overview', tab === 'overview');
  const products = useSellerData<ProductDetail[]>('products', tab === 'products');
  const categories = useQuery({
    queryKey: ['categories'],
    queryFn: () => apiRequest<Category[]>('/api/v1/categories'),
    enabled: tab === 'products',
  });
  const productTypes = useQuery({
    queryKey: ['product-types'],
    queryFn: () => apiRequest<Record<string, ProductTypeSchema>>('/api/v1/product-types'),
    enabled: tab === 'products',
  });
  const orders = useSellerData<Order[]>('orders', tab === 'orders' || tab === 'returns');
  const returns = useSellerData<ReturnRequest[]>('returns', tab === 'returns');
  const vouchers = useSellerData<Voucher[]>('vouchers', tab === 'vouchers');
  const settlements = useSellerData<SellerSettlementStatement>('settlements', tab === 'settlements');

  const queries = [shop, overview, products, categories, productTypes, orders, returns, vouchers, settlements].filter(q => q.isEnabled);
  const change = useMutation({
    mutationFn: ({ path, method = 'POST', body }: Change) =>
      apiRequest('/api/v1/' + path, { method, body: body !== undefined ? JSON.stringify(body) : undefined }),
    onSuccess: async (_, ch) => {
      await Promise.all([
        'seller', 'admin', 'shop', 'shops', 'product', 'products', 'search', 'shop-vouchers', 'cart', 'orders', 'order', 'checkout-group', 'auth',
      ].map(key => qc.invalidateQueries({ queryKey: [key] })));
      ch.done?.();
    },
  });

  return {
    tab, setTab, query, setQuery, statusFilter, setStatusFilter,
    dateFrom, setDateFrom, dateTo, setDateTo, focusId, clearFilters,
    change, loading: queries.some(q => q.isLoading),
    error: queries.find(q => q.error)?.error,
    shop: shop.data, overview: overview.data,
    products: products.data ?? [], categories: categories.data ?? [],
    productTypes: productTypes.data ?? {},
    orders: orders.data ?? [], returns: returns.data ?? [],
    vouchers: vouchers.data ?? [], settlements: settlements.data,
  };
}

export type SellerProps = ReturnType<typeof useSellerPortalPage>;
const statuses: Record<string, string> = {
  approved: 'Đã duyệt',
  pending: 'Chờ duyệt',
  rejected: 'Bị từ chối',
  hidden: 'Đang tạm ẩn',
  inactive: 'Ngừng bán',
  suspended: 'Tạm ngưng',
};

export class SellerPortalPage extends Component<SellerProps> {
  render() {
    const { shop, tab, setTab, change, overview, loading, error } = this.props;
    return (
      <div className="bm-container px-3 sm:px-4 py-5 space-y-4">
        <div className="portal-heading">
          <div>
            <h1 className="text-xl font-bold flex items-center gap-2">
              <Store className="size-5 text-bm-primary" />{shop?.name || 'Kênh người bán'}
            </h1>
            {shop && (
              <p className="text-xs mt-1 text-bm-text-muted">
                Trạng thái gian hàng: <strong className="text-bm-text">{statuses[shop.status] ?? shop.status}</strong>
                {shop.suspended_reason && <span className="text-bm-sale ml-2">({shop.suspended_reason})</span>}
              </p>
            )}
          </div>
          <div className="portal-tabs">
            {tabs.map(({ id, label, icon: Icon }) => (
              <button key={id} type="button" disabled={change.isPending} aria-pressed={id === tab}
                onClick={() => { change.reset(); setTab(id); }}>
                <Icon className="size-4" />{label}
              </button>
            ))}
          </div>
        </div>
        {change.isSuccess && <p role="status" className="rounded-xl bg-emerald-50 border border-emerald-200 p-3 text-sm text-emerald-800">{change.variables.message}</p>}
        {(error || change.error) && <p role="alert" className="sticky top-24 z-10 rounded-xl bg-rose-50 border border-rose-200 p-3 text-sm text-bm-sale">{(error ?? change.error)?.message}</p>}
        {loading ? <LoadingState /> : !error && (
          <fieldset disabled={change.isPending} className="min-w-0 space-y-4 text-sm disabled:opacity-70">
            {tab === 'overview' && overview && shop && (
              <>
                <div className="portal-stats">
                  {[
                    ['Sản phẩm đang mở bán', (overview.active_listing_count ?? overview.approved_products) + ' / ' + overview.total_products],
                    ['Đơn chờ xử lý', overview.pending_order_count ?? overview.pending_orders],
                    ['Doanh thu ròng (sau hoàn)', formatVND(overview.net_revenue ?? overview.delivered_revenue)],
                    ['Tiền đã quyết toán', formatVND(overview.settled_payout)],
                  ].map(([label, value]) => (
                    <div key={String(label)} className="bm-card p-4">
                      <p className="text-xs text-bm-text-muted">{label}</p>
                      <p className="text-xl font-bold mt-1 tabular-nums">{value}</p>
                    </div>
                  ))}
                </div>
                <div className="bm-card p-4 grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs tabular-nums">
                  <div>
                    <span className="text-bm-text-muted block">GMV gốc (không hủy)</span>
                    <strong className="text-bm-text">{formatVND(overview.gross_gmv ?? overview.delivered_revenue)}</strong>
                  </div>
                  <div>
                    <span className="text-bm-text-muted block">Doanh thu đã thu</span>
                    <strong className="text-bm-text">{formatVND(overview.collected_revenue ?? overview.delivered_revenue)}</strong>
                  </div>
                  <div>
                    <span className="text-bm-text-muted block">Đã hoàn thành công</span>
                    <strong className="text-bm-sale">{formatVND(overview.refund_total ?? 0)}</strong>
                  </div>
                  <div>
                    <span className="text-bm-text-muted block">Phí sàn dự kiến (5%) / Thực nhận</span>
                    <strong className="text-emerald-700">
                      {formatVND(overview.estimated_platform_fee ?? 0)} / {formatVND(overview.expected_seller_net ?? 0)}
                    </strong>
                  </div>
                </div>
                <div className="work-queue">
                  <button type="button" onClick={() => setTab('orders')}>
                    Đơn hàng chờ xác nhận / đóng gói<strong>{overview.pending_orders}</strong><ChevronRight size={18} />
                  </button>
                  <button type="button" onClick={() => setTab('returns')}>
                    Yêu cầu trả hàng đang mở<strong>{overview.open_returns ?? 0}</strong><ChevronRight size={18} />
                  </button>
                </div>
                <ShopProfile key={shop.id} shop={shop} change={change} />
              </>
            )}
            {tab === 'products' && <SellerCatalog {...this.props} statuses={statuses} />}
            {tab === 'orders' && <SellerOrders {...this.props} />}
            {tab === 'returns' && <SellerReturns {...this.props} />}
            {tab === 'vouchers' && <SellerVouchers {...this.props} />}
            {tab === 'settlements' && <SellerSettlements {...this.props} />}
          </fieldset>
        )}
      </div>
    );
  }
}

export function SellerPortalRoute() {
  return <SellerPortalPage {...useSellerPortalPage()} />;
}
