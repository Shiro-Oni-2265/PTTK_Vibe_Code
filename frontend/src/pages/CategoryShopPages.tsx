import { Component } from 'react';
import { useParams, useSearchParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { MapPin, Store } from 'lucide-react';
import { apiRequest } from '@/lib/api';
import type { Category, PaginatedProducts, Shop } from '@/types/api';
import { CategorySidebar } from '@/components/CategoryNav';
import { ProductCard } from '@/components/ProductCard';
import { EmptyState, ErrorState, LoadingState } from '@/components/StateViews';

class Pagination extends Component<{
  results: PaginatedProducts;
  sort: string;
  setSearchParams: ReturnType<typeof useSearchParams>[1];
}> {
  render() {
    const { results: { page, total_pages }, sort, setSearchParams } = this.props;
    if (total_pages <= 1 && page <= 1) return null;
    const go = (index: number) => {
      setSearchParams({ sort, page: String(index) });
      window.scrollTo(0, 0);
    };
    return (
      <nav aria-label="Phân trang" className="flex justify-center items-center gap-4 py-4 text-sm">
        <button className="bm-btn-primary rounded-lg px-3 py-2 disabled:opacity-40"
          disabled={page <= 1} onClick={() => go(Math.max(1, Math.min(page - 1, total_pages)))}>Trang trước</button>
        <span>Trang {page} / {Math.max(1, total_pages)}</span>
        <button className="bm-btn-primary rounded-lg px-3 py-2 disabled:opacity-40"
          disabled={page >= total_pages} onClick={() => go(page + 1)}>Trang sau</button>
      </nav>
    );
  }
}

function useCategoryPage() {
  const { slug = '' } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const sort = searchParams.get('sort') || 'relevant';
  const page = Math.max(1, parseInt(searchParams.get('page') ?? '', 10) || 1);

  const { data: categories = [] } = useQuery({
    queryKey: ['categories'],
    queryFn: () => apiRequest<Category[]>('/api/v1/categories'),
  });

  const currentCat = categories.find((c) => c.slug === slug);

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['products', 'category', slug, sort, page],
    queryFn: () =>
      apiRequest<PaginatedProducts>(
        `/api/v1/products?category=${encodeURIComponent(slug)}&sort=${encodeURIComponent(sort)}&page=${page}&page_size=16`
      ),
  });
  return {
    viewProps: {
      currentCat, sort, setSearchParams, isLoading, isError, refetch,
      data,
    },
  };
}

type CategoryPageProps = Extract<ReturnType<typeof useCategoryPage>, { viewProps: object }>["viewProps"];

export class CategoryPage extends Component<CategoryPageProps> {
  render() {
    const { currentCat, sort, setSearchParams, isLoading, isError, refetch, data } = this.props;
    return (
      <div className="bm-container px-3 sm:px-4 py-4">
        <div className="flex gap-4 items-start">

          <div className="flex-1 min-w-0 space-y-4">
            <div className="py-4 flex flex-wrap items-center justify-between gap-3">
              <div>
                <h1 className="text-2xl font-semibold text-bm-text">{currentCat?.name || 'Danh mục sản phẩm'}</h1>
                {currentCat?.description && (
                  <p className="text-xs text-bm-text-muted mt-0.5">{currentCat.description}</p>
                )}
              </div>
              <select
                value={sort}
                onChange={(e) => setSearchParams({ sort: e.target.value })}
                className="rounded-lg border border-bm-border px-3 py-1.5 text-xs bg-white"
              >
                <option value="relevant">Liên quan</option>
                <option value="newest">Mới nhất</option>
                <option value="price_asc">Giá tăng dần</option>
                <option value="price_desc">Giá giảm dần</option>
              </select>
            </div>

            {isLoading ? (
              <LoadingState />
            ) : isError ? (
              <ErrorState onRetry={() => refetch()} />
            ) : !data || data.items.length === 0 ? (
              <EmptyState title="Chưa có sản phẩm trong danh mục này" />
            ) : (
              <div className="grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-4 gap-3">
                {data.items.map((p) => (
                  <ProductCard key={p.id} product={p} />
                ))}
              </div>
            )}
            {data && <Pagination results={data} sort={sort} setSearchParams={setSearchParams} />}
          </div>
        </div>
      </div>
    );
  }
}

export function CategoryRoute() {
  const state = useCategoryPage();
  if (!state || !("viewProps" in state)) return state;
  return <CategoryPage {...state.viewProps} />;
}

function useShopPage() {
  const { slug = '' } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const sort = searchParams.get('sort') || 'relevant';
  const page = Math.max(1, parseInt(searchParams.get('page') ?? '', 10) || 1);

  const { data: shop, isLoading: loadingShop, isError: errShop } = useQuery({
    queryKey: ['shop', slug],
    queryFn: () => apiRequest<Shop>(`/api/v1/shops/${encodeURIComponent(slug)}`),
  });

  const { data: products, isLoading: loadingProd, isError: errProducts, refetch } = useQuery({
    queryKey: ['products', 'shop', slug, sort, page],
    queryFn: () =>
      apiRequest<PaginatedProducts>(`/api/v1/products?shop=${encodeURIComponent(slug)}&sort=${encodeURIComponent(sort)}&page=${page}&page_size=20`),
    enabled: !!shop,
  });

  if (loadingShop) return <div className="bm-container px-4 py-6"><LoadingState /></div>;
  if (errShop || !shop) return <div className="bm-container px-4 py-6"><ErrorState message="Không tìm thấy gian hàng này." /></div>;
  return {
    viewProps: {
      shop, sort, setSearchParams, loadingProd, errProducts, refetch, products,
    },
  };
}

type ShopPageProps = Extract<ReturnType<typeof useShopPage>, { viewProps: object }>["viewProps"];

export class ShopPage extends Component<ShopPageProps> {
  render() {
    const { shop, sort, setSearchParams, loadingProd, errProducts, refetch, products } = this.props;
    return (
      <div className="bm-container px-3 sm:px-4 py-4 space-y-4">
        <div className="bm-card p-5 flex flex-col sm:flex-row sm:items-center gap-4">
          <img
            src={shop.logo_url || '/static/catalog/banners/hero-side-1.jpg'}
            alt={shop.name}
            className="w-16 h-16 rounded-2xl object-cover border border-bm-border"
          />
          <div className="flex-1">
            <div className="flex items-center gap-2">
              <h1 className="text-xl font-bold text-bm-text">{shop.name}</h1>
              <span className="px-2 py-0.5 rounded-full text-[11px] font-semibold bg-bm-bg-soft text-bm-primary">
                Gian hàng đã duyệt
              </span>
            </div>
            {shop.description && <p className="text-sm text-bm-text-muted mt-1">{shop.description}</p>}
            <div className="flex items-center gap-4 mt-2 text-xs text-bm-text-muted">
              <span className="inline-flex items-center gap-1"><MapPin className="h-3.5 w-3.5 text-bm-primary" />{shop.city}</span>
              <span className="inline-flex items-center gap-1"><Store className="h-3.5 w-3.5 text-bm-primary" />{shop.product_count} sản phẩm</span>
            </div>
          </div>
          <select
            value={sort}
            onChange={(e) => setSearchParams({ sort: e.target.value })}
            className="rounded-lg border border-bm-border px-3 py-2 text-xs bg-white self-start sm:self-center"
          >
            <option value="relevant">Liên quan</option>
            <option value="newest">Mới nhất</option>
            <option value="price_asc">Giá tăng dần</option>
            <option value="price_desc">Giá giảm dần</option>
          </select>
        </div>

        {loadingProd ? (
          <LoadingState />
        ) : errProducts ? (
          <ErrorState onRetry={() => refetch()} />
        ) : !products || products.items.length === 0 ? (
          <EmptyState title="Gian hàng chưa có sản phẩm nào đang mở bán" />
        ) : (
          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 xl:grid-cols-5 gap-3">
            {products.items.map((p) => (
              <ProductCard key={p.id} product={p} />
            ))}
          </div>
        )}
        {products && <Pagination results={products} sort={sort} setSearchParams={setSearchParams} />}
      </div>
    );
  }
}

export function ShopRoute() {
  const state = useShopPage();
  if (!state || !("viewProps" in state)) return state;
  return <ShopPage {...state.viewProps} />;
}
