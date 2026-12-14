import { useParams, useSearchParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { MapPin, Store } from 'lucide-react';
import { apiRequest } from '@/lib/api';
import type { Category, PaginatedProducts, Shop } from '@/types/api';
import { CatalogPagination, pageNumber } from '@/components/CatalogPagination';
import { ProductCard } from '@/components/ProductCard';
import { EmptyState, ErrorState, LoadingState } from '@/components/StateViews';

export function CategoryPage() {
  const { slug = '' } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const sort = searchParams.get('sort') || 'relevant';
  const page = pageNumber(searchParams);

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
            <select aria-label="Sắp xếp sản phẩm"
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
          {data && <CatalogPagination page={page} total={data.total_pages} />}
        </div>
      </div>
    </div>
  );
}

export function ShopPage() {
  const { slug = '' } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const sort = searchParams.get('sort') || 'relevant';

  const page = pageNumber(searchParams);
  const { data: shop, isLoading: loadingShop, isError: errShop } = useQuery({
    queryKey: ['shop', slug],
    queryFn: () => apiRequest<Shop>(`/api/v1/shops/${encodeURIComponent(slug)}`),
  });

  const { data: products, isLoading: loadingProd, isError: productError, refetch: retryProducts } = useQuery({
    queryKey: ['products', 'shop', slug, sort, page],
    queryFn: () =>
      apiRequest<PaginatedProducts>(`/api/v1/products?shop=${encodeURIComponent(slug)}&sort=${encodeURIComponent(sort)}&page=${page}&page_size=20`),
    enabled: !!shop,
  });

  if (loadingShop) return <div className="bm-container px-4 py-6"><LoadingState /></div>;
  if (errShop || !shop) return <div className="bm-container px-4 py-6"><ErrorState message="Không tìm thấy gian hàng này." /></div>;

  return (
    <div className="bm-container px-3 sm:px-4 py-4 space-y-4">
      <div className="bm-card p-5 flex flex-col sm:flex-row sm:items-center gap-4">
        <img
          src={shop.logo_url || '/static/catalog/banners/hero-side-1.jpg'}
          alt={shop.name}
          className="w-16 h-16 rounded-2xl object-cover border border-bm-border"
        />
        <div className="flex-1">
          <div className="flex flex-wrap items-center gap-2">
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
        <select aria-label="Sắp xếp sản phẩm"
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
      ) : productError ? (
        <ErrorState onRetry={() => retryProducts()} />
      ) : !products || products.items.length === 0 ? (
        <EmptyState title="Gian hàng chưa có sản phẩm nào đang mở bán" />
      ) : (
        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 xl:grid-cols-5 gap-3">
          {products.items.map((p) => (
            <ProductCard key={p.id} product={p} />
          ))}
        </div>
      )}
      {products && <CatalogPagination page={page} total={products.total_pages} />}
    </div>
  );
}
