import { Component } from 'react';
import { useEffect, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { ChevronRight, Filter, MapPin, Store } from 'lucide-react';
import { apiRequest } from '@/lib/api';
import { PRODUCT_TYPE_LABELS } from '@/lib/format';
import type { Category, PaginatedProducts, Shop } from '@/types/api';
import { CategorySidebar } from '@/components/CategoryNav';
import { ProductCard } from '@/components/ProductCard';
import { EmptyState, ErrorState, LoadingState } from '@/components/StateViews';

const SPEC_FILTER_KEYS = [
  { param: 'spec_size', label: 'Kích cỡ / Cỡ giày', placeholder: 'VD: M, L, 41' },
  { param: 'spec_ram', label: 'RAM', placeholder: 'VD: 16GB' },
  { param: 'spec_storage', label: 'Dung lượng', placeholder: 'VD: 512GB' },
  { param: 'spec_os', label: 'Hệ điều hành', placeholder: 'VD: Android, iOS' },
  { param: 'spec_connection_type', label: 'Kết nối', placeholder: 'VD: Bluetooth' },
  { param: 'spec_author', label: 'Tác giả', placeholder: 'Tên tác giả' },
  { param: 'spec_isbn', label: 'Mã ISBN', placeholder: '10 hoặc 13 số' },
] as const;

class Pagination extends Component<{
  results: PaginatedProducts;
  onPageChange: (page: number) => void;
}> {
  render() {
    const { results: { page, total_pages }, onPageChange } = this.props;
    if (total_pages <= 1 && page <= 1) return null;
    const go = (index: number) => {
      onPageChange(index);
      window.scrollTo(0, 0);
    };
    return (
      <nav aria-label="Phân trang" className="flex justify-center items-center gap-4 py-4 text-sm">
        <button
          type="button"
          className="bm-btn-primary rounded-lg px-3 py-2 disabled:opacity-40"
          disabled={page <= 1}
          onClick={() => go(Math.max(1, Math.min(page - 1, total_pages)))}
        >
          Trang trước
        </button>
        <span className="tabular-nums">Trang {page} / {Math.max(1, total_pages)}</span>
        <button
          type="button"
          className="bm-btn-primary rounded-lg px-3 py-2 disabled:opacity-40"
          disabled={page >= total_pages}
          onClick={() => go(page + 1)}
        >
          Trang sau
        </button>
      </nav>
    );
  }
}

function useCategoryPage() {
  const { slug = '' } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const sort = searchParams.get('sort') || 'relevant';
  const productType = searchParams.get('product_type') || '';
  const page = Math.max(1, parseInt(searchParams.get('page') ?? '', 10) || 1);
  const specValues: Record<string, string> = {};
  for (const f of SPEC_FILTER_KEYS) {
    const val = searchParams.get(f.param) || '';
    if (val) specValues[f.param] = val;
  }

  const [showSpecs, setShowSpecs] = useState(Object.keys(specValues).length > 0);
  const [specDraft, setSpecDraft] = useState<Record<string, string>>(specValues);

  useEffect(() => {
    const nextDraft: Record<string, string> = {};
    for (const f of SPEC_FILTER_KEYS) {
      const val = searchParams.get(f.param) || '';
      if (val) nextDraft[f.param] = val;
    }
    setSpecDraft(nextDraft);
    if (Object.keys(nextDraft).length > 0) setShowSpecs(true);
  }, [searchParams]);

  const updateParams = (patch: Record<string, string | null>) => {
    const next = new URLSearchParams(searchParams);
    Object.entries(patch).forEach(([k, v]) => {
      if (!v) next.delete(k);
      else next.set(k, v);
    });
    if (!('page' in patch)) next.delete('page');
    setSearchParams(next);
  };

  const { data: categories = [] } = useQuery({
    queryKey: ['categories'],
    queryFn: () => apiRequest<Category[]>('/api/v1/categories'),
  });

  const currentCat = categories.find((c) => c.slug === slug);
  const parentCat = currentCat?.parent_id ? categories.find((c) => c.id === currentCat.parent_id) : undefined;
  const childCats = currentCat ? categories.filter((c) => c.parent_id === currentCat.id) : [];

  const serializedSpecs = JSON.stringify(specValues);
  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['products', 'category', slug, sort, page, productType, serializedSpecs],
    queryFn: () => {
      const sp = new URLSearchParams();
      sp.set('category', slug);
      sp.set('sort', sort);
      sp.set('page', String(page));
      sp.set('page_size', '16');
      if (productType) sp.set('product_type', productType);
      Object.entries(specValues).forEach(([k, v]) => {
        if (v) sp.set(k, v);
      });
      return apiRequest<PaginatedProducts>(`/api/v1/products?${sp.toString()}`);
    },
  });

  const applySpecFilters = () => {
    const patch: Record<string, string | null> = {};
    for (const f of SPEC_FILTER_KEYS) {
      patch[f.param] = specDraft[f.param]?.trim() || null;
    }
    updateParams(patch);
  };

  const clearAllFilters = () => {
    setSpecDraft({});
    setSearchParams(sort !== 'relevant' ? { sort } : {});
  };

  return {
    viewProps: {
      categories,
      slug,
      currentCat,
      parentCat,
      childCats,
      sort,
      productType,
      specValues,
      specDraft,
      setSpecDraft,
      showSpecs,
      setShowSpecs,
      updateParams,
      applySpecFilters,
      clearAllFilters,
      isLoading,
      isError,
      refetch,
      data,
    },
  };
}

type CategoryPageProps = Extract<ReturnType<typeof useCategoryPage>, { viewProps: object }>['viewProps'];

export class CategoryPage extends Component<CategoryPageProps> {
  render() {
    const {
      categories,
      slug,
      currentCat,
      parentCat,
      childCats,
      sort,
      productType,
      specValues,
      specDraft,
      setSpecDraft,
      showSpecs,
      setShowSpecs,
      updateParams,
      applySpecFilters,
      clearAllFilters,
      isLoading,
      isError,
      refetch,
      data,
    } = this.props;

    const hasActiveFilters = Boolean(productType || Object.keys(specValues).length > 0);

    return (
      <div className="bm-container px-3 sm:px-4 py-4">
        <div className="flex gap-5 items-start">
          <CategorySidebar categories={categories} activeSlug={slug} />

          <div className="flex-1 min-w-0 space-y-4">
            {/* Breadcrumb */}
            <nav aria-label="Đường dẫn danh mục" className="text-xs text-bm-text-muted flex items-center gap-1.5 flex-wrap">
              <Link to="/" className="hover:text-bm-primary">Trang chủ</Link>
              <ChevronRight className="h-3.5 w-3.5" />
              <Link to="/tim-kiem" className="hover:text-bm-primary">Tất cả sản phẩm</Link>
              {parentCat && (
                <>
                  <ChevronRight className="h-3.5 w-3.5" />
                  <Link to={`/danh-muc/${parentCat.slug}`} className="hover:text-bm-primary">
                    {parentCat.name}
                  </Link>
                </>
              )}
              {currentCat && (
                <>
                  <ChevronRight className="h-3.5 w-3.5" />
                  <span className="text-bm-text font-medium">{currentCat.name}</span>
                </>
              )}
            </nav>

            <div className="py-2 flex flex-wrap items-center justify-between gap-3">
              <div className="min-w-0">
                <h1 className="text-2xl font-semibold text-bm-text">{currentCat?.name || 'Danh mục sản phẩm'}</h1>
                {currentCat?.description && (
                  <p className="text-xs text-bm-text-muted mt-1">{currentCat.description}</p>
                )}
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <select
                  aria-label="Loại sản phẩm"
                  value={productType}
                  onChange={(e) => updateParams({ product_type: e.target.value || null })}
                  className="rounded-lg border border-bm-border px-3 py-2 text-xs bg-white"
                >
                  <option value="">Tất cả loại sản phẩm</option>
                  {Object.entries(PRODUCT_TYPE_LABELS).map(([k, label]) => (
                    <option key={k} value={k}>{label}</option>
                  ))}
                </select>
                <button
                  type="button"
                  onClick={() => setShowSpecs(!showSpecs)}
                  aria-expanded={showSpecs}
                  className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-2 text-xs font-medium cursor-pointer ${
                    hasActiveFilters ? 'border-bm-primary bg-bm-bg-soft text-bm-primary' : 'border-bm-border bg-white text-bm-text'
                  }`}
                >
                  <Filter className="h-3.5 w-3.5" />
                  Thông số
                </button>
                <select
                  aria-label="Sắp xếp"
                  value={sort}
                  onChange={(e) => updateParams({ sort: e.target.value })}
                  className="rounded-lg border border-bm-border px-3 py-2 text-xs bg-white"
                >
                  <option value="relevant">Liên quan</option>
                  <option value="newest">Mới nhất</option>
                  <option value="price_asc">Giá tăng dần</option>
                  <option value="price_desc">Giá giảm dần</option>
                </select>
              </div>
            </div>

            {childCats.length > 0 && (
              <div className="flex flex-wrap gap-2">
                {childCats.map((ch) => (
                  <Link
                    key={ch.id}
                    to={`/danh-muc/${ch.slug}`}
                    className="px-3 py-1.5 rounded-full border border-bm-border bg-bm-bg text-xs font-medium text-bm-text hover:border-bm-primary hover:text-bm-primary"
                  >
                    {ch.name}
                  </Link>
                ))}
              </div>
            )}

            {showSpecs && (
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  applySpecFilters();
                }}
                className="bm-card p-4 space-y-3 bg-bm-bg/50"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-bm-text">Lọc theo thuộc tính & thông số cùng SKU</span>
                  {hasActiveFilters && (
                    <button type="button" onClick={clearAllFilters} className="text-xs text-bm-primary hover:underline">
                      Xóa bộ lọc
                    </button>
                  )}
                </div>
                <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-2.5">
                  {SPEC_FILTER_KEYS.map((f) => (
                    <label key={f.param} className="block text-[11px] text-bm-text-muted">
                      <span className="font-medium text-bm-text block mb-1">{f.label}</span>
                      <input
                        type="text"
                        value={specDraft[f.param] ?? ''}
                        placeholder={f.placeholder}
                        onChange={(e) => setSpecDraft({ ...specDraft, [f.param]: e.target.value })}
                        className="w-full rounded-lg border border-bm-border bg-white px-2.5 py-1.5 text-xs text-bm-text"
                      />
                    </label>
                  ))}
                </div>
                <div className="flex justify-end gap-2">
                  <button type="submit" className="px-4 py-1.5 rounded-lg text-xs font-semibold bm-btn-primary">
                    Áp dụng thông số
                  </button>
                </div>
              </form>
            )}

            {isLoading ? (
              <LoadingState />
            ) : isError ? (
              <ErrorState onRetry={() => refetch()} />
            ) : !data || data.items.length === 0 ? (
              <EmptyState title="Chưa có sản phẩm phù hợp trong danh mục này" />
            ) : (
              <div className="grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-4 gap-3">
                {data.items.map((p) => (
                  <ProductCard key={p.id} product={p} />
                ))}
              </div>
            )}
            {data && (
              <Pagination
                results={data}
                onPageChange={(nextPage) => updateParams({ page: String(nextPage) })}
              />
            )}
          </div>
        </div>
      </div>
    );
  }
}

export function CategoryRoute() {
  const state = useCategoryPage();
  if (!state || !('viewProps' in state)) return state;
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

type ShopPageProps = Extract<ReturnType<typeof useShopPage>, { viewProps: object }>['viewProps'];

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
          <div className="flex-1 min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-xl font-bold text-bm-text">{shop.name}</h1>
              <span className="px-2 py-0.5 rounded-full text-[11px] font-semibold bg-bm-bg-soft text-bm-primary">
                Gian hàng đã duyệt
              </span>
            </div>
            {shop.description && <p className="text-sm text-bm-text-muted mt-1">{shop.description}</p>}
            <div className="flex items-center gap-4 mt-2 text-xs text-bm-text-muted">
              <span className="inline-flex items-center gap-1"><MapPin className="h-3.5 w-3.5 text-bm-primary" />{shop.city}</span>
              <span className="inline-flex items-center gap-1 tabular-nums"><Store className="h-3.5 w-3.5 text-bm-primary" />{shop.product_count} sản phẩm</span>
            </div>
          </div>
          <select
            aria-label="Sắp xếp"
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
        {products && (
          <Pagination
            results={products}
            onPageChange={(nextPage) => setSearchParams({ sort, page: String(nextPage) })}
          />
        )}
      </div>
    );
  }
}

export function ShopRoute() {
  const state = useShopPage();
  if (!state || !('viewProps' in state)) return state;
  return <ShopPage {...state.viewProps} />;
}
