import { Component } from 'react';
import { useEffect, useState } from 'react';
import { useLocation, useSearchParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { Filter, X } from 'lucide-react';
import { apiRequest } from '@/lib/api';
import type {
  AICapabilities,
  Category,
  SearchExecuteResponse,
  SearchIntent,
  SearchInterpretResponse,
  Shop,
} from '@/types/api';
import { ProductCard } from '@/components/ProductCard';
import { EmptyState, ErrorState, LoadingState } from '@/components/StateViews';

function useSearchPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const location = useLocation();
  const state = location.state as { aiInterpret?: SearchInterpretResponse; rawQuery?: string } | null;

  const q = searchParams.get('q') || '';
  const category = searchParams.get('category') || '';
  const shop = searchParams.get('shop') || '';
  const minPriceStr = searchParams.get('min_price') || '';
  const maxPriceStr = searchParams.get('max_price') || '';
  const inStockOnly = searchParams.get('in_stock') === '1';
  const sort = searchParams.get('sort') || 'relevant';
  const page = Math.max(1, Number(searchParams.get('page') || '1'));

  const aiIntent = state?.aiInterpret?.intent ?? null;
  const [showFilters, setShowFilters] = useState(false);
  const [minInput, setMinInput] = useState(minPriceStr);
  const [maxInput, setMaxInput] = useState(maxPriceStr);

  useEffect(() => {
    setMinInput(minPriceStr);
    setMaxInput(maxPriceStr);
  }, [minPriceStr, maxPriceStr]);

  const { data: categories = [] } = useQuery({
    queryKey: ['categories'],
    queryFn: () => apiRequest<Category[]>('/api/v1/categories'),
  });

  const { data: shops = [] } = useQuery({
    queryKey: ['shops'],
    queryFn: () => apiRequest<Shop[]>('/api/v1/shops'),
  });

  const { data: caps } = useQuery({
    queryKey: ['search', 'capabilities'],
    queryFn: () => apiRequest<AICapabilities>('/api/v1/search/capabilities'),
    staleTime: 60_000,
  });

  const updateParam = (patch: Record<string, string | null>, intent: SearchIntent | null = aiIntent) => {
    const next = new URLSearchParams(searchParams);
    Object.entries(patch).forEach(([k, v]) => {
      if (v === null || v === '') next.delete(k);
      else next.set(k, v);
    });
    if (!('page' in patch)) next.delete('page');
    setSearchParams(next, { state: intent ? { ...state, aiInterpret: { ...state?.aiInterpret, intent } } : null });
  };

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ['search', 'exec', q, category, shop, minPriceStr, maxPriceStr, inStockOnly, sort, page, aiIntent],
    queryFn: async () => {
      if (aiIntent) {
        return apiRequest<SearchExecuteResponse>('/api/v1/search', {
          method: 'POST',
          body: JSON.stringify({
            intent: aiIntent,
            category_slug: category || null,
            shop_slug: shop || null,
            min_price: minPriceStr ? Number(minPriceStr) : null,
            max_price: maxPriceStr ? Number(maxPriceStr) : null,
            in_stock_only: inStockOnly,
            sort,
            page,
            page_size: 20,
          }),
        });
      }
      const sp = new URLSearchParams();
      if (q) sp.set('q', q);
      if (category) sp.set('category', category);
      if (shop) sp.set('shop', shop);
      if (minPriceStr) sp.set('min_price', minPriceStr);
      if (maxPriceStr) sp.set('max_price', maxPriceStr);
      if (inStockOnly) sp.set('in_stock_only', 'true');
      sp.set('sort', sort);
      sp.set('page', String(page));
      sp.set('page_size', '20');
      return apiRequest<SearchExecuteResponse>(`/api/v1/search?${sp.toString()}`);
    },
  });

  const removeChip = (key: string) => {
    if (key === 'query') {
      updateParam({ q: null }, aiIntent && { ...aiIntent, normalized_query: '' });
    } else if (key === 'category_slug') {
      updateParam({ category: null }, aiIntent && { ...aiIntent, category_slug: null });
    } else if (key === 'min_price') {
      updateParam({ min_price: null }, aiIntent && { ...aiIntent, min_price: null });
    } else if (key === 'max_price') {
      updateParam({ max_price: null }, aiIntent && { ...aiIntent, max_price: null });
    } else if (key.startsWith('attr:') && aiIntent) {
      const attrKey = key.slice(5);
      const nextAttrs = { ...aiIntent.attributes };
      delete nextAttrs[attrKey];
      updateParam({}, { ...aiIntent, attributes: nextAttrs });
    } else if (key.startsWith('exclude:') && aiIntent) {
      const term = key.slice(8);
      updateParam({}, { ...aiIntent, exclude_terms: aiIntent.exclude_terms.filter((t) => t !== term) });
    }
  };

  const applyPriceFilter = () => {
    updateParam({
      min_price: minInput.trim() ? minInput.trim() : null,
      max_price: maxInput.trim() ? maxInput.trim() : null,
    });
  };
  return {
    viewProps: {
      showFilters, setShowFilters, category, shop, minPriceStr, maxPriceStr,
      inStockOnly, setSearchParams, q, updateParam, categories,
      shops, minInput, setMinInput, maxInput, setMaxInput, applyPriceFilter,
      caps, data, removeChip, sort, isLoading, isError, refetch, page,
    },
  };
}

type SearchPageProps = Extract<ReturnType<typeof useSearchPage>, { viewProps: object }>["viewProps"];

export class SearchPage extends Component<SearchPageProps> {
  render() {
    const {
      showFilters, setShowFilters, category, shop, minPriceStr, maxPriceStr,
      inStockOnly, setSearchParams, q, updateParam, categories,
      shops, minInput, setMinInput, maxInput, setMaxInput, applyPriceFilter,
      caps, data, removeChip, sort, isLoading, isError, refetch, page,
    } = this.props;
    return (
      <div className="bm-container px-3 sm:px-4 py-4">
        <div className="flex flex-col lg:flex-row gap-4 items-start py-2">
          {/* Filters Sidebar */}
          <button className="lg:hidden flex items-center gap-2 py-2 text-sm font-medium"
            aria-expanded={showFilters} aria-controls="filters" onClick={() => setShowFilters(!showFilters)}>
            <Filter size={16} />{showFilters ? 'Đóng bộ lọc' : 'Lọc sản phẩm'}
          </button>
          <aside id="filters" className={`${showFilters ? '' : 'hidden'} lg:block w-full lg:w-[248px] shrink-0 space-y-5 lg:pr-5`}>
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold text-bm-text flex items-center gap-1.5">
                <Filter className="h-4 w-4 text-bm-primary" />
                Bộ lọc tìm kiếm
              </h2>
              {(category || shop || minPriceStr || maxPriceStr || inStockOnly) && (
                <button
                  type="button"
                  onClick={() => {
                    setSearchParams(q ? { q } : {});
                  }}
                  className="text-xs text-bm-primary hover:underline cursor-pointer"
                >
                  Xóa lọc
                </button>
              )}
            </div>

            <div>
              <label className="block text-xs font-semibold text-bm-text mb-1.5">Danh mục</label>
              <select
                value={category}
                onChange={(e) => updateParam({ category: e.target.value || null })}
                className="w-full rounded-lg border border-bm-border px-2.5 py-2 text-xs bg-white"
              >
                <option value="">Tất cả danh mục</option>
                {categories.map((c) => (
                  <option key={c.id} value={c.slug}>{c.name}</option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-bm-text mb-1.5">Gian hàng</label>
              <select
                value={shop}
                onChange={(e) => updateParam({ shop: e.target.value || null })}
                className="w-full rounded-lg border border-bm-border px-2.5 py-2 text-xs bg-white"
              >
                <option value="">Tất cả gian hàng</option>
                {shops.map((s) => (
                  <option key={s.id} value={s.slug}>{s.name}</option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-bm-text mb-1.5">Khoảng giá (VND)</label>
              <div className="flex items-center gap-2">
                <input
                  type="number"
                  min={0}
                  placeholder="Từ"
                  value={minInput}
                  onChange={(e) => setMinInput(e.target.value)}
                  className="w-full rounded-lg border border-bm-border px-2.5 py-1.5 text-xs"
                />
                <span className="text-bm-text-muted">-</span>
                <input
                  type="number"
                  min={0}
                  placeholder="Đến"
                  value={maxInput}
                  onChange={(e) => setMaxInput(e.target.value)}
                  className="w-full rounded-lg border border-bm-border px-2.5 py-1.5 text-xs"
                />
              </div>
              <button
                type="button"
                onClick={applyPriceFilter}
                className="mt-2 w-full py-1.5 rounded-lg text-xs font-semibold bm-btn-primary cursor-pointer"
              >
                Áp dụng khoảng giá
              </button>
            </div>

            <label className="flex items-center gap-2 text-xs text-bm-text cursor-pointer">
              <input
                type="checkbox"
                checked={inStockOnly}
                onChange={(e) => updateParam({ in_stock: e.target.checked ? '1' : null })}
                className="rounded border-bm-border"
              />
              Chỉ hiện sản phẩm còn hàng
            </label>

            {caps && (
              <div className="pt-3 border-t border-[#edf0f4] text-[11px] text-bm-text-muted">
                <p className="font-semibold text-bm-text mb-0.5">Tìm kiếm nâng cao</p>
                <p>{caps.vision_ai_ready ? 'Bạn có thể tìm sản phẩm bằng ảnh.' : 'Tìm bằng ảnh hiện chưa khả dụng. Bạn vẫn có thể nhập từ khóa.'}</p>
              </div>
            )}
          </aside>

          {/* Results */}
          <div className="w-full lg:flex-1 min-w-0 space-y-4">
            {/* AI Understanding Chips */}
            {data && (data.chips.length > 0 || data.applied_intent.fallback_notice || data.applied_intent.image_description) && (
              <div className="rounded-lg p-4 bg-bm-bg">
                <div className="flex items-center gap-1.5 text-xs font-bold text-bm-primary mb-2">
                  <span>Tiêu chí tìm kiếm</span>
                  <span className="ml-auto text-[11px] font-normal text-bm-text-muted">
                    {data.retrieval_mode === 'hybrid_rrf' ? 'Tìm theo ngữ nghĩa' : 'Tìm theo từ khóa'}
                  </span>
                </div>
                {data.applied_intent.image_description && (
                  <p className="text-xs text-bm-text mb-2">
                    <span className="font-semibold">Mô tả từ ảnh:</span> {data.applied_intent.image_description}
                  </p>
                )}
                <div className="flex flex-wrap gap-1.5">
                  {data.chips.map((chip) => (
                    <span
                      key={chip.key}
                      className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-white border border-[#c0d0ee] text-xs font-medium text-bm-text"
                    >
                      {chip.label}
                      <button
                        type="button"
                        onClick={() => removeChip(chip.key)}
                        aria-label={`Bỏ ${chip.label}`}
                        className="text-bm-text-muted hover:text-bm-sale cursor-pointer"
                      >
                        <X className="h-3 w-3" />
                      </button>
                    </span>
                  ))}
                </div>
                {data.applied_intent.fallback_notice && (
                  <p className="text-[11px] text-amber-800 mt-2">{data.applied_intent.fallback_notice}</p>
                )}
                {data.applied_intent.clarification_needed && (
                  <p className="text-[11px] text-bm-primary mt-1.5">
                    Gợi ý làm rõ: {data.applied_intent.clarification_needed}
                  </p>
                )}
              </div>
            )}

            {/* Sort Header */}
            <div className="py-2 flex flex-wrap items-center justify-between gap-2">
              <p className="text-sm text-bm-text">
                Tìm thấy <span className="font-bold text-bm-primary">{data?.total ?? 0}</span> sản phẩm
                {q ? <> cho từ khóa <span className="font-semibold">“{q}”</span></> : null}
              </p>
              <div className="flex flex-wrap items-center gap-1.5 text-xs">
                <span className="hidden sm:inline text-bm-text-muted">Sắp xếp:</span>
                {[
                  { id: 'relevant', label: 'Liên quan' },
                  { id: 'newest', label: 'Mới nhất' },
                  { id: 'price_asc', label: 'Giá tăng dần' },
                  { id: 'price_desc', label: 'Giá giảm dần' },
                ].map((opt) => (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => updateParam({ sort: opt.id })}
                    className={`px-2 py-2 rounded-md font-medium cursor-pointer ${
                      sort === opt.id
                        ? 'bg-bm-primary text-white'
                        : 'bg-bm-bg text-bm-text hover:bg-bm-bg-soft'
                    }`}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            </div>

            {isLoading ? (
              <LoadingState text="Đang tìm kiếm sản phẩm..." />
            ) : isError ? (
              <ErrorState onRetry={() => refetch()} />
            ) : !data || data.items.length === 0 ? (
              <EmptyState
                title="Không tìm thấy sản phẩm phù hợp"
                description="Băng Market giữ nguyên giới hạn giá và bộ lọc của bạn. Hãy thử nới rộng khoảng giá hoặc bỏ bớt bộ lọc."
              />
            ) : (
              <>
                <div className="grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-4 gap-3">
                  {data.items.map((p) => (
                    <ProductCard key={p.id} product={p} />
                  ))}
                </div>
                {data.total_pages > 1 && (
                  <div className="pt-3 flex items-center justify-center gap-2">
                    <button
                      type="button"
                      disabled={page <= 1}
                      onClick={() => updateParam({ page: String(page - 1) })}
                      className="px-3.5 py-1.5 rounded-lg text-xs font-medium border border-bm-border bg-white disabled:opacity-40 cursor-pointer"
                    >
                      Trang trước
                    </button>
                    <span className="text-xs text-bm-text-muted">
                      Trang {data.page} / {data.total_pages}
                    </span>
                    <button
                      type="button"
                      disabled={page >= data.total_pages}
                      onClick={() => updateParam({ page: String(page + 1) })}
                      className="px-3.5 py-1.5 rounded-lg text-xs font-medium border border-bm-border bg-white disabled:opacity-40 cursor-pointer"
                    >
                      Trang sau
                    </button>
                  </div>
                )}
              </>
            )}
          </div>
        </div>
      </div>
    );
  }
}

export function SearchRoute() {
  const state = useSearchPage();
  if (!state || !("viewProps" in state)) return state;
  return <SearchPage {...state.viewProps} />;
}
