import { Component, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Box, ClipboardList, LayoutDashboard, RotateCcw, Store } from 'lucide-react';
import { apiRequest } from '@/lib/api';
import { formatVND } from '@/lib/format';
import type { Category, Order, ProductDetail, ReturnRequest, Shop } from '@/types/api';
import { LoadingState } from '@/components/StateViews';
import { SellerCatalog, ShopProfile } from './SellerCatalog';
import { SellerOrders, SellerReturns } from './SellerOrders';

const tabs = [
  { id: 'overview', label: 'Tổng quan', icon: LayoutDashboard },
  { id: 'products', label: 'Sản phẩm và tồn kho', icon: Box },
  { id: 'orders', label: 'Đơn hàng', icon: ClipboardList },
  { id: 'returns', label: 'Trả hàng', icon: RotateCcw },
] as const;

interface Overview {
  approved_products: number;
  total_products: number;
  pending_orders: number;
  delivered_revenue: number;
  settled_payout: number;
}

interface Change {
  path: string;
  method?: 'POST' | 'PUT' | 'DELETE';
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
  const [tab, setTab] = useState<typeof tabs[number]['id']>('overview');
  const shop = useSellerData<Shop>('shop');
  const overview = useSellerData<Overview>('overview', tab === 'overview');
  const products = useSellerData<ProductDetail[]>('products', tab === 'products');
  const categories = useQuery({
    queryKey: ['categories'],
    queryFn: () => apiRequest<Category[]>('/api/v1/categories'),
    enabled: tab === 'products',
  });
  const orders = useSellerData<Order[]>('orders', tab === 'orders' || tab === 'returns');
  const returns = useSellerData<ReturnRequest[]>('returns', tab === 'returns');
  const queries = [shop, overview, products, categories, orders, returns].filter(q => q.isEnabled);
  const change = useMutation({
    mutationFn: ({ path, method = 'POST', body }: Change) =>
      apiRequest('/api/v1/' + path, { method, body: JSON.stringify(body) }),
    onSuccess: async (_, change) => {
      await Promise.all(['seller', 'shop', 'shops', 'product', 'products', 'cart'].map(key =>
        qc.invalidateQueries({ queryKey: [key] })
      ));
      change.done?.();
    },
  });
  return {
    tab, setTab, change, loading: queries.some(q => q.isLoading),
    error: queries.find(q => q.error)?.error,
    shop: shop.data, overview: overview.data,
    products: products.data ?? [], categories: categories.data ?? [],
    orders: orders.data ?? [], returns: returns.data ?? [],
  };
}

export type SellerProps = ReturnType<typeof useSellerPortalPage>;
const statuses: Record<string, string> = {
  approved: 'Đã duyệt', pending: 'Chờ duyệt', rejected: 'Bị từ chối', inactive: 'Đã ẩn',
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
            {shop && <p className="text-xs mt-1">Trạng thái gian hàng: <strong>{statuses[shop.status] ?? shop.status}</strong></p>}
          </div>
          <div className="portal-tabs">
            {tabs.map(({ id, label, icon: Icon }) => (
              <button key={id} disabled={change.isPending} aria-pressed={id === tab}
                onClick={() => { change.reset(); setTab(id); }}>
                <Icon className="size-4" />{label}
              </button>
            ))}
          </div>
        </div>
        {change.isSuccess && <p role="status" className="rounded-xl bg-emerald-50 p-3 text-sm text-emerald-800">{change.variables.message}</p>}
        {(error || change.error) && <p role="alert" className="sticky top-24 z-10 rounded-xl bg-rose-50 p-3 text-sm text-bm-sale">{(error ?? change.error)?.message}</p>}
        {loading ? <LoadingState /> : !error && (
          <fieldset disabled={change.isPending} className="min-w-0 space-y-4 text-sm disabled:opacity-70">
            {tab === 'overview' && overview && shop && <>
              <div className="portal-stats">
                {[
                  ['Sản phẩm đã duyệt', overview.approved_products + ' / ' + overview.total_products],
                  ['Đơn chờ xử lý', overview.pending_orders],
                  ['Doanh thu đã giao', formatVND(overview.delivered_revenue)],
                  ['Tiền đã quyết toán', formatVND(overview.settled_payout)],
                ].map(([label, value]) => (
                  <div key={label} className="bm-card p-4">
                    <p className="text-xs text-bm-text-muted">{label}</p>
                    <p className="text-xl font-bold mt-1">{value}</p>
                  </div>
                ))}
              </div>
              <ShopProfile key={shop.id} shop={shop} change={change} />
            </>}
            {tab === 'products' && <SellerCatalog {...this.props} statuses={statuses} />}
            {tab === 'orders' && <SellerOrders {...this.props} />}
            {tab === 'returns' && <SellerReturns {...this.props} />}
          </fieldset>
        )}
      </div>
    );
  }
}

export function SellerPortalRoute() {
  return <SellerPortalPage {...useSellerPortalPage()} />;
}
