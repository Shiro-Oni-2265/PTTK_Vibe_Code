import { Component } from 'react';
import { catalogImage } from '@/lib/catalogImage';
import { useEffect, useRef, useState } from 'react';
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertCircle, Check, Minus, Plus, ShieldCheck, ShoppingCart, Star, Store, Truck } from 'lucide-react';
import { apiRequest, ApiError } from '@/lib/api';
import { useAuth } from '@/hooks/useAuth';
import { discountPercent, formatVND, formatVnDateTime, PRODUCT_TYPE_LABELS } from '@/lib/format';
import type { ProductDetail, ProductVariant } from '@/types/api';
import { ErrorState, LoadingState } from '@/components/StateViews';

function useProductDetailPage() {
  const { slug = '' } = useParams();
  const { user } = useAuth();
  const navigate = useNavigate();
  const qc = useQueryClient();

  const { data: product, isLoading, isError, refetch } = useQuery({
    queryKey: ['product', slug],
    queryFn: () => apiRequest<ProductDetail>(`/api/v1/products/${encodeURIComponent(slug)}`),
  });

  const [activeImg, setActiveImg] = useState(0);
  const [selectedVariantId, setSelectedVariantId] = useState<number | null>(null);
  const [qty, setQty] = useState(1);
  const [feedback, setFeedback] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  const location = useLocation();
  const pending = location.state?.addToCart as { variant_id: number; quantity: number } | undefined;
  const resumed = useRef(false);

  const isRestrictedRole = Boolean(user && user.role !== 'customer');

  const activeVariant: ProductVariant | undefined =
    product?.variants.find((v) => v.id === selectedVariantId) ||
    product?.variants.find((v) => v.is_active && v.stock_available > 0) ||
    product?.variants[0];

  const addCartMut = useMutation({
    mutationFn: (payload: { variant_id: number; quantity: number }) =>
      apiRequest('/api/v1/cart/items', { method: 'POST', body: JSON.stringify(payload) }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['cart'] });
      setFeedback({ type: 'ok', text: 'Đã thêm sản phẩm vào giỏ hàng.' });
    },
    onError: (err) => {
      setFeedback({ type: 'err', text: err instanceof ApiError ? err.message : 'Không thể thêm vào giỏ.' });
    },
  });

  useEffect(() => {
    setActiveImg(0);
    setSelectedVariantId(null);
    setQty(1);
    setFeedback(null);
  }, [slug]);

  const { mutate } = addCartMut;
  useEffect(() => {
    if (!pending || !product || !user || user.role !== 'customer' || resumed.current) return;
    resumed.current = true;
    navigate(location.pathname, { replace: true, state: null });
    const variant = product.variants.find((v) => v.id === pending.variant_id);
    if (!variant?.is_active || variant.stock_available < pending.quantity) {
      setFeedback({ type: 'err', text: 'Sản phẩm không còn đủ hàng. Vui lòng chọn lại.' });
      return;
    }
    setSelectedVariantId(variant.id);
    setQty(pending.quantity);
    mutate(pending);
  }, [pending, product, user, navigate, location.pathname, mutate]);

  const handleAddToCart = (buyNow: boolean) => {
    setFeedback(null);
    if (isRestrictedRole) {
      setFeedback({ type: 'err', text: 'Chỉ tài khoản Khách hàng mới thực hiện giao dịch mua.' });
      return;
    }
    if (!activeVariant?.is_active || activeVariant.stock_available < qty || !Number.isInteger(qty) || qty < 1 || qty > 99) {
      setFeedback({ type: 'err', text: 'Vui lòng kiểm tra lại số lượng và phân loại sản phẩm.' });
      return;
    }
    const payload = { variant_id: activeVariant.id, quantity: qty };
    if (buyNow) {
      navigate(`/thanh-toan?buy=${activeVariant.id}:${qty}`);
    } else if (!user) {
      navigate(`/dang-nhap?next=${encodeURIComponent(location.pathname)}`, { state: { addToCart: payload } });
    } else {
      mutate(payload);
    }
  };

  if (isLoading) return <div className="bm-container px-4 py-6"><LoadingState text="Đang tải chi tiết sản phẩm..." /></div>;
  if (isError || !product) return <div className="bm-container px-4 py-6"><ErrorState message="Không tìm thấy sản phẩm." onRetry={() => refetch()} /></div>;

  const disc = activeVariant ? discountPercent(activeVariant.price, activeVariant.original_price) : null;
  const maxQty = Math.min(99, Math.max(1, activeVariant?.stock_available ?? 1));
  const outOfStock = !activeVariant?.is_active || activeVariant.stock_available <= 0;
  return {
    viewProps: {
      user,
      isRestrictedRole,
      product,
      activeImg,
      setActiveImg,
      activeVariant,
      disc,
      outOfStock,
      setSelectedVariantId,
      setQty,
      setFeedback,
      qty,
      maxQty,
      feedback,
      addCartMut,
      handleAddToCart,
    },
  };
}

type ProductDetailPageProps = Extract<ReturnType<typeof useProductDetailPage>, { viewProps: object }>['viewProps'];

export class ProductDetailPage extends Component<ProductDetailPageProps> {
  render() {
    const {
      user,
      isRestrictedRole,
      product,
      activeImg,
      setActiveImg,
      activeVariant,
      disc,
      outOfStock,
      setSelectedVariantId,
      setQty,
      setFeedback,
      qty,
      maxQty,
      feedback,
      addCartMut,
      handleAddToCart,
    } = this.props;

    const productTypeLabel = PRODUCT_TYPE_LABELS[product.product_type || 'general'] || product.product_type || 'Sản phẩm phổ thông';
    const activeAttrs = activeVariant ? Object.entries(activeVariant.attributes || {}).filter(([, val]) => String(val).trim()) : [];
    const specEntries = Object.entries(product.specs || {});

    return (
      <div className="bm-container px-3 sm:px-4 py-4 pb-24 lg:pb-10 space-y-4">
        {/* Breadcrumb */}
        <nav className="text-xs text-bm-text-muted flex items-center gap-1.5 flex-wrap">
          <Link to="/" className="hover:text-bm-primary">Trang chủ</Link>
          <span>/</span>
          <Link to={`/danh-muc/${product.category_slug}`} className="hover:text-bm-primary">{product.category_name}</Link>
          <span>/</span>
          <span className="text-bm-text font-medium line-clamp-1">{product.name}</span>
        </nav>

        {/* Main Product Card */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 lg:gap-12 py-3">
          {/* Gallery */}
          <div className="lg:col-span-5 space-y-3">
            <div className="aspect-square rounded-xl overflow-hidden bg-bm-bg border border-bm-border">
              <img
                src={catalogImage(product.images[activeImg]?.url || product.thumbnail_url || '')}
                alt={product.images[activeImg]?.alt_text || product.name}
                className="w-full h-full object-cover"
              />
            </div>
            {product.images.length > 1 && (
              <div className="flex gap-2 overflow-x-auto pb-1">
                {product.images.map((img, idx) => (
                  <button
                    key={img.id}
                    type="button"
                    onClick={() => setActiveImg(idx)}
                    className={`w-16 h-16 rounded-lg overflow-hidden border-2 shrink-0 cursor-pointer ${
                      activeImg === idx ? 'border-bm-primary' : 'border-bm-border'
                    }`}
                  >
                    <img src={catalogImage(img.url)} alt={img.alt_text} className="w-full h-full object-cover" />
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Info & Purchase */}
          <div className="lg:col-span-7 flex flex-col gap-5 lg:py-3">
            <div>
              <div className="flex flex-wrap items-center gap-2 text-xs text-bm-text-muted mb-1.5">
                <span className="px-2 py-0.5 rounded-full bg-bm-bg-soft text-bm-primary font-semibold text-[11px]">
                  {productTypeLabel}
                </span>
                <span>Thương hiệu: <strong className="text-bm-primary">{product.brand}</strong></span>
                <span>•</span>
                <span>SKU: <strong className="text-bm-text tabular-nums">{activeVariant?.sku}</strong></span>
              </div>
              <h1 className="text-2xl sm:text-3xl font-semibold tracking-tight text-bm-text leading-snug">{product.name}</h1>
              <div className="mt-2 flex flex-wrap items-center gap-3 text-xs text-bm-text-muted">
                {product.review_count > 0 ? (
                  <span className="inline-flex items-center gap-1">
                    <Star className="h-4 w-4 fill-amber-400 text-amber-400" />
                    <strong className="text-bm-text tabular-nums">{product.rating_avg.toFixed(1)}</strong>
                    <span className="tabular-nums">({product.review_count} đánh giá đã mua)</span>
                  </span>
                ) : (
                  <span>Chưa có đánh giá</span>
                )}
                <span>•</span>
                <Link to={`/gian-hang/${product.shop_slug}`} className="inline-flex items-center gap-1 text-bm-primary hover:underline font-medium">
                  <Store className="h-3.5 w-3.5" />
                  {product.shop_name}
                </Link>
              </div>
            </div>

            {/* Price Box */}
            <div className="border-y border-bm-border py-4">
              <div className="flex items-baseline gap-3 flex-wrap">
                <span className={`text-2xl sm:text-3xl font-semibold tabular-nums ${disc ? 'text-bm-sale' : 'text-bm-text'}`}>
                  {formatVND(activeVariant?.price)}
                </span>
                {activeVariant?.original_price && activeVariant.original_price > activeVariant.price && (
                  <>
                    <span className="text-sm text-bm-text-muted line-through tabular-nums">
                      {formatVND(activeVariant.original_price)}
                    </span>
                    <span className="px-2 py-0.5 rounded bg-bm-sale text-white text-xs font-semibold tabular-nums">
                      -{disc}%
                    </span>
                  </>
                )}
              </div>
              <p className="text-xs text-bm-text-muted mt-1.5">
                {outOfStock ? (
                  <span className="font-semibold text-bm-sale">Hết hàng phân loại này</span>
                ) : (
                  <span className="font-semibold text-emerald-700 tabular-nums">Còn {activeVariant?.stock_available} sản phẩm</span>
                )}
              </p>
            </div>

            {/* Variants / Interactive SKU selector */}
            <div className="space-y-2.5">
              <p className="text-xs font-semibold text-bm-text">Chọn phân loại (SKU)</p>
              <div className="flex flex-wrap gap-2">
                {product.variants.map((v) => {
                  const selected = v.id === activeVariant?.id;
                  const soldOut = v.stock_available <= 0 || !v.is_active;
                  return (
                    <button
                      key={v.id}
                      type="button"
                      aria-pressed={selected}
                      onClick={() => {
                        setSelectedVariantId(v.id);
                        setQty(1);
                        setFeedback(null);
                      }}
                      className={`px-3.5 py-2 rounded-lg text-left border transition-colors cursor-pointer ${
                        selected
                          ? 'border-bm-primary bg-bm-bg-soft text-bm-primary'
                          : soldOut
                          ? 'border-bm-border bg-slate-50 text-bm-text-muted opacity-70'
                          : 'border-bm-border bg-white hover:border-bm-primary'
                      }`}
                    >
                      <span className={`block text-sm ${selected ? 'font-semibold' : 'font-medium'} ${soldOut ? 'line-through' : ''}`}>
                        {v.name}
                      </span>
                      <span className="block text-[11px] text-bm-text-muted tabular-nums">
                        {formatVND(v.price)} · {soldOut ? 'Hết hàng' : `Còn ${v.stock_available}`}
                      </span>
                    </button>
                  );
                })}
              </div>
              {activeVariant && (
                <div className="rounded-lg bg-bm-bg border border-bm-border px-3.5 py-2.5 text-xs flex flex-wrap items-center gap-x-4 gap-y-1">
                  <span className="text-bm-text-muted">SKU đang chọn: <strong className="text-bm-text tabular-nums">{activeVariant.sku}</strong></span>
                  <span className="text-bm-text-muted">Tồn kho: <strong className="text-bm-text tabular-nums">{activeVariant.stock_available}</strong></span>
                  {activeAttrs.map(([k, val]) => (
                    <span key={k} className="text-bm-text-muted">
                      {k}: <strong className="text-bm-text">{String(val)}</strong>
                    </span>
                  ))}
                </div>
              )}
            </div>

            {isRestrictedRole ? (
              <div role="note" className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900 space-y-2">
                <div className="flex items-start gap-2 font-semibold text-sm">
                  <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
                  <span>Chỉ tài khoản Khách hàng mới thực hiện giao dịch mua</span>
                </div>
                <p className="text-amber-800">
                  Bạn đang đăng nhập bằng vai trò {user?.role === 'admin' ? 'Quản trị viên' : 'Người bán'}. Để đặt mua sản phẩm, vui lòng đăng nhập bằng tài khoản Khách hàng.
                </p>
                <div className="flex flex-wrap gap-2 pt-1">
                  <Link
                    to={user?.role === 'admin' ? '/quan-tri' : '/kenh-nguoi-ban'}
                    className="px-3.5 py-1.5 rounded-lg bg-white border border-amber-300 font-semibold text-amber-950 hover:bg-amber-100"
                  >
                    {user?.role === 'admin' ? 'Về trang Quản trị' : 'Về Kênh Người Bán'}
                  </Link>
                </div>
              </div>
            ) : (
              <>
                {/* Quantity */}
                <div className="flex items-center gap-4">
                  <span className="text-xs font-semibold text-bm-text">Số lượng</span>
                  <div className="inline-flex items-center border border-bm-border rounded-lg bg-white">
                    <button
                      type="button"
                      aria-label="Giảm số lượng"
                      onClick={() => setQty((q) => Math.max(1, q - 1))}
                      disabled={qty <= 1 || outOfStock}
                      className="p-2 hover:bg-bm-bg disabled:opacity-40 cursor-pointer"
                    >
                      <Minus className="h-4 w-4" />
                    </button>
                    <input
                      type="number"
                      min={1}
                      max={maxQty}
                      value={qty}
                      onChange={(e) => setQty(Math.min(maxQty, Math.max(1, Number(e.target.value) || 1)))}
                      className="w-12 text-center text-sm font-semibold focus:outline-none tabular-nums"
                    />
                    <button
                      type="button"
                      aria-label="Tăng số lượng"
                      onClick={() => setQty((q) => Math.min(maxQty, q + 1))}
                      disabled={qty >= maxQty || outOfStock}
                      className="p-2 hover:bg-bm-bg disabled:opacity-40 cursor-pointer"
                    >
                      <Plus className="h-4 w-4" />
                    </button>
                  </div>
                </div>

                {feedback && (
                  <div
                    className={`rounded-lg px-3.5 py-2.5 text-xs font-medium flex items-center gap-2 ${
                      feedback.type === 'ok'
                        ? 'bg-emerald-50 text-emerald-800 border border-emerald-200'
                        : 'bg-rose-50 text-bm-sale border border-rose-200'
                    }`}
                  >
                    {feedback.type === 'ok' && <Check className="h-4 w-4" />}
                    <span>{feedback.text}</span>
                  </div>
                )}

                {/* Desktop Action Buttons */}
                <div className="hidden sm:flex items-center gap-3 pt-1">
                  <button
                    type="button"
                    disabled={outOfStock || addCartMut.isPending}
                    onClick={() => handleAddToCart(false)}
                    className="flex-1 inline-flex items-center justify-center gap-2 px-5 py-3 rounded-xl border-2 border-bm-primary text-bm-primary font-semibold text-sm hover:bg-bm-bg-soft disabled:opacity-50 cursor-pointer"
                  >
                    <ShoppingCart className="h-4 w-4" />
                    Thêm vào giỏ
                  </button>
                  <button
                    type="button"
                    disabled={outOfStock || addCartMut.isPending}
                    onClick={() => handleAddToCart(true)}
                    className="flex-1 px-5 py-3 rounded-xl font-semibold text-sm bm-btn-primary disabled:opacity-50 cursor-pointer"
                  >
                    Mua ngay
                  </button>
                </div>
              </>
            )}

            {/* Shop & Guarantees */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 pt-3 border-t border-[#edf0f4] text-xs text-bm-text-muted">
              <div className="flex items-center gap-2">
                <Truck className="h-4 w-4 text-bm-primary shrink-0" />
                <span>Giao từ {product.shop_city} • Cùng tỉnh 20.000₫, liên tỉnh 35.000₫ (VIP giảm 20.000₫)</span>
              </div>
              <div className="flex items-center gap-2">
                <ShieldCheck className="h-4 w-4 text-bm-primary shrink-0" />
                <span>Trả hàng toàn bộ hoặc từng phần trong 7 ngày sau giao</span>
              </div>
            </div>
          </div>
        </div>

        {/* Description & Technical Specs */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <div className="lg:col-span-7 bm-card p-5 space-y-3">
            <h2 className="text-base font-bold text-bm-text">Mô tả sản phẩm</h2>
            <p className="text-sm text-bm-text font-medium">{product.short_description}</p>
            <p className="text-sm text-bm-text-muted leading-relaxed whitespace-pre-line">{product.description}</p>
          </div>
          <div className="lg:col-span-5 bm-card p-5">
            <div className="flex items-center justify-between gap-2 mb-3">
              <h2 className="text-base font-bold text-bm-text">Thông số kỹ thuật</h2>
              <span className="text-[11px] text-bm-text-muted">{productTypeLabel}</span>
            </div>
            {specEntries.length === 0 ? (
              <p className="text-xs text-bm-text-muted">Chưa có thông số bổ sung cho sản phẩm này.</p>
            ) : (
              <dl className="divide-y divide-[#edf0f4] text-sm">
                {specEntries.map(([k, v]) => (
                  <div key={k} className="py-2 grid grid-cols-5 gap-2">
                    <dt className="col-span-2 text-bm-text-muted text-xs">{k}</dt>
                    <dd className="col-span-3 text-bm-text font-medium text-xs break-words">{String(v)}</dd>
                  </div>
                ))}
              </dl>
            )}
          </div>
        </div>

        {/* Reviews */}
        <div className="bm-card p-5">
          <h2 className="text-base font-bold text-bm-text mb-3">
            Đánh giá từ người mua ({product.reviews.length})
          </h2>
          {product.reviews.length === 0 ? (
            <p className="text-sm text-bm-text-muted">Chưa có đánh giá nào. Chỉ khách đã nhận hàng mới có thể gửi đánh giá.</p>
          ) : (
            <div className="divide-y divide-[#edf0f4]">
              {product.reviews.map((rev) => (
                <div key={rev.id} className="py-3.5">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="font-semibold text-sm text-bm-text">{rev.customer_name}</span>
                      {rev.variant_name && (
                        <span className="text-xs px-2 py-0.5 rounded bg-bm-bg text-bm-text-muted">
                          Phân loại: {rev.variant_name}
                        </span>
                      )}
                    </div>
                    <span className="text-xs text-bm-text-muted">
                      {formatVnDateTime(rev.created_at)}
                      {rev.updated_at ? ` (Đã chỉnh sửa ${formatVnDateTime(rev.updated_at)})` : ''}
                    </span>
                  </div>
                  <div className="flex items-center gap-0.5 mt-1">
                    {[1, 2, 3, 4, 5].map((n) => (
                      <Star
                        key={n}
                        className={`h-3.5 w-3.5 ${n <= rev.rating ? 'fill-amber-400 text-amber-400' : 'text-slate-200'}`}
                      />
                    ))}
                  </div>
                  {rev.comment && <p className="text-sm text-bm-text mt-1.5">{rev.comment}</p>}
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Mobile Sticky Purchase Bar */}
        {!isRestrictedRole && (
          <div className="sm:hidden fixed bottom-15 inset-x-0 z-30 bg-white border-t border-bm-border px-3 py-2 flex items-center gap-2 shadow-lg">
            <div className="min-w-0 pr-1">
              <p className="text-[11px] text-bm-text-muted truncate">{activeVariant?.name}</p>
              <p className="text-sm font-bold text-bm-sale tabular-nums">{formatVND(activeVariant?.price)}</p>
            </div>
            <button
              type="button"
              disabled={outOfStock || addCartMut.isPending}
              onClick={() => handleAddToCart(false)}
              className="px-3 py-2 rounded-lg border border-bm-primary text-bm-primary text-xs font-semibold disabled:opacity-50"
            >
              Thêm giỏ
            </button>
            <button
              type="button"
              disabled={outOfStock || addCartMut.isPending}
              onClick={() => handleAddToCart(true)}
              className="flex-1 py-2 rounded-lg text-xs font-semibold bm-btn-primary disabled:opacity-50"
            >
              Mua ngay
            </button>
          </div>
        )}
      </div>
    );
  }
}

export function ProductDetailRoute() {
  const state = useProductDetailPage();
  if (!state || !('viewProps' in state)) return state;
  return <ProductDetailPage {...state.viewProps} />;
}
