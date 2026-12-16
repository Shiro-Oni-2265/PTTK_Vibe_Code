import { Component } from 'react';
import { catalogImage } from '@/lib/catalogImage';
import { useEffect, useMemo, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { useMutation, useQueries, useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertTriangle, CheckCircle2, Minus, Plus, RefreshCw, ShoppingCart, Store, Tag, Trash2, Truck } from 'lucide-react';
import { apiRequest, ApiError } from '@/lib/api';
import { formatVND, formatVnDateTime, IS_LOCAL_DEMO, ORDER_STATUS_LABELS, PAYMENT_STATUS_LABELS } from '@/lib/format';
import type { Address, Cart, CheckoutGroup, CheckoutQuote, Order, Voucher } from '@/types/api';
import { AddressEditor, useAddressEditor } from './AccountPages';
import { EmptyState, ErrorState, LoadingState } from '@/components/StateViews';

function useCartPage() {
  const qc = useQueryClient();
  const navigate = useNavigate();
  const [err, setErr] = useState<string | null>(null);

  const { data: cart, isLoading, isError, refetch } = useQuery({
    queryKey: ['cart'],
    queryFn: () => apiRequest<Cart>('/api/v1/cart'),
  });

  const updateMut = useMutation({
    mutationFn: ({ id, body }: { id: number; body: Record<string, unknown> }) =>
      apiRequest<Cart>(`/api/v1/cart/items/${id}`, { method: 'PATCH', body: JSON.stringify(body) }),
    onSuccess: (next) => {
      qc.setQueryData(['cart'], next);
      setErr(null);
    },
    onError: (e) => setErr(e instanceof ApiError ? e.message : 'Lỗi cập nhật giỏ hàng.'),
  });

  const selectShopMut = useMutation({
    mutationFn: ({ shopId, selected }: { shopId: number; selected: boolean }) =>
      apiRequest<Cart>(`/api/v1/cart/shops/${shopId}/select`, {
        method: 'POST',
        body: JSON.stringify({ selected }),
      }),
    onSuccess: (next) => {
      qc.setQueryData(['cart'], next);
      setErr(null);
    },
    onError: (e) => setErr(e instanceof ApiError ? e.message : 'Lỗi cập nhật chọn gian hàng.'),
  });

  const confirmPriceMut = useMutation({
    mutationFn: () => apiRequest<Cart>('/api/v1/cart/confirm-prices', { method: 'POST' }),
    onSuccess: (next) => {
      qc.setQueryData(['cart'], next);
      setErr(null);
    },
    onError: (e) => setErr(e instanceof ApiError ? e.message : 'Lỗi xác nhận giá.'),
  });

  const removeMut = useMutation({
    mutationFn: (id: number) => apiRequest<Cart>(`/api/v1/cart/items/${id}`, { method: 'DELETE' }),
    onSuccess: (next) => {
      qc.setQueryData(['cart'], next);
      setErr(null);
    },
    onError: (e) => setErr(e instanceof ApiError ? e.message : 'Lỗi xóa sản phẩm khỏi giỏ hàng.'),
  });

  if (isError) return <ErrorState onRetry={() => refetch()} />;
  if (isLoading) return <div className="bm-container px-4 py-6"><LoadingState text="Đang tải giỏ hàng..." /></div>;

  if (!cart || cart.groups.length === 0) {
    return (
      <div className="bm-container px-4 py-10">
        <EmptyState
          title="Giỏ hàng của bạn đang trống"
          description="Khám phá các sản phẩm tại Băng Market hoặc thử tìm kiếm nhanh bằng giọng nói, hình ảnh."
          action={<Link to="/" className="px-5 py-2.5 rounded-xl text-sm font-semibold bm-btn-primary">Tiếp tục mua sắm</Link>}
        />
      </div>
    );
  }
  return {
    viewProps: {
      cart,
      confirmPriceMut,
      err,
      updateMut,
      selectShopMut,
      removeMut,
      navigate,
    },
  };
}

type CartPageProps = Extract<ReturnType<typeof useCartPage>, { viewProps: object }>['viewProps'];

export class CartPage extends Component<CartPageProps> {
  render() {
    const { cart, confirmPriceMut, err, updateMut, selectShopMut, removeMut, navigate } = this.props;
    const busy = updateMut.isPending || selectShopMut.isPending || removeMut.isPending || confirmPriceMut.isPending;

    return (
      <div className="bm-container px-3 sm:px-4 py-5 space-y-4">
        <h1 className="text-2xl font-semibold tracking-tight text-bm-text flex items-center gap-2">
          <ShoppingCart className="h-5 w-5 text-bm-primary" />
          Giỏ hàng ({cart.total_items} sản phẩm)
        </h1>

        {cart.has_price_changes && (
          <div className="rounded-xl bg-amber-50 border border-amber-200 p-3.5 flex flex-wrap items-center justify-between gap-2 text-xs text-amber-900">
            <span className="flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 shrink-0" />
              Một số sản phẩm trong giỏ đã thay đổi giá kể từ lúc bạn thêm vào. Vui lòng xác nhận giá mới.
            </span>
            <button
              type="button"
              disabled={confirmPriceMut.isPending}
              onClick={() => confirmPriceMut.mutate()}
              className="px-3 py-1.5 rounded-lg bg-amber-600 text-white font-semibold cursor-pointer disabled:opacity-60"
            >
              Xác nhận giá hiện tại
            </button>
          </div>
        )}

        {cart.has_unavailable_selected && (
          <div className="rounded-xl bg-rose-50 border border-rose-200 p-3.5 flex items-center gap-2 text-xs text-bm-sale">
            <AlertTriangle className="h-4 w-4 shrink-0" />
            <span>Có sản phẩm đã chọn hiện hết hàng hoặc ngừng bán. Vui lòng bỏ chọn hoặc xóa để tiếp tục đặt hàng.</span>
          </div>
        )}

        {err && <div className="rounded-xl bg-rose-50 border border-rose-200 p-3 text-xs text-bm-sale">{err}</div>}

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          <div className="lg:col-span-8 space-y-3">
            {cart.groups.map((g) => {
              const allSelected = g.items.length > 0 && g.items.every((i) => i.selected);
              return (
                <div key={g.shop_id} className="bm-card overflow-hidden">
                  <div className="px-4 py-3 bg-[#FBFDFF] border-b border-bm-border flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2.5 min-w-0">
                      <input
                        type="checkbox"
                        aria-label={`Chọn tất cả sản phẩm của ${g.shop_name}`}
                        checked={allSelected}
                        disabled={busy}
                        onChange={(e) => selectShopMut.mutate({ shopId: g.shop_id, selected: e.target.checked })}
                        className="h-4 w-4 rounded border-bm-border cursor-pointer"
                      />
                      <Link to={`/gian-hang/${g.shop_slug}`} className="inline-flex items-center gap-2 text-sm font-bold text-bm-text hover:text-bm-primary truncate">
                        <Store className="h-4 w-4 text-bm-primary shrink-0" />
                        <span className="truncate">{g.shop_name}</span>
                      </Link>
                    </div>
                    <div className="flex items-center gap-3 text-xs text-bm-text-muted">
                      <span>{g.shop_city}</span>
                      {g.selected_subtotal > 0 && (
                        <span className="font-semibold text-bm-text tabular-nums">
                          Tạm tính: {formatVND(g.selected_subtotal)}
                        </span>
                      )}
                    </div>
                  </div>
                  <div className="divide-y divide-[#edf0f4]">
                    {g.items.map((it) => (
                      <div key={it.id} className={`p-4 flex gap-3 items-start ${!it.is_available ? 'bg-slate-50/70' : ''}`}>
                        <input
                          type="checkbox"
                          aria-label={`Chọn ${it.product_name}`}
                          checked={it.selected}
                          disabled={busy}
                          onChange={(e) => updateMut.mutate({ id: it.id, body: { selected: e.target.checked } })}
                          className="mt-2 h-4 w-4 rounded border-bm-border cursor-pointer"
                        />
                        <img
                          src={catalogImage(it.image_url || '')}
                          alt={it.product_name}
                          className="w-18 h-18 rounded-lg object-cover border border-bm-border shrink-0"
                        />
                        <div className="flex-1 min-w-0">
                          <Link to={`/san-pham/${it.product_slug}`} className="text-sm font-semibold text-bm-text hover:text-bm-primary line-clamp-2">
                            {it.product_name}
                          </Link>
                          <p className="text-xs text-bm-text-muted mt-0.5">Phân loại: {it.variant_name} • SKU: {it.sku}</p>
                          <div className="mt-1.5 flex flex-wrap items-baseline gap-2">
                            <span className="text-sm font-bold text-bm-text tabular-nums">{formatVND(it.current_price)}</span>
                            {it.price_changed && (
                              <span className="text-xs text-amber-700 font-medium tabular-nums">
                                (Giá cũ: {formatVND(it.added_price)})
                              </span>
                            )}
                          </div>
                          {!it.is_available && (
                            <p className="text-xs text-bm-sale font-medium mt-1">{it.unavailable_reason}</p>
                          )}
                          <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2">
                            <div className="inline-flex items-center border border-bm-border rounded-lg bg-white">
                              <button
                                type="button"
                                aria-label="Giảm số lượng"
                                disabled={it.quantity <= 1 || busy}
                                onClick={() => updateMut.mutate({ id: it.id, body: { quantity: it.quantity - 1 } })}
                                className="p-1.5 hover:bg-bm-bg disabled:opacity-40 cursor-pointer"
                              >
                                <Minus className="h-3.5 w-3.5" />
                              </button>
                              <span className="px-3 text-xs font-semibold tabular-nums">{it.quantity}</span>
                              <button
                                type="button"
                                aria-label="Tăng số lượng"
                                disabled={it.quantity >= it.stock_available || busy}
                                onClick={() => updateMut.mutate({ id: it.id, body: { quantity: it.quantity + 1 } })}
                                className="p-1.5 hover:bg-bm-bg disabled:opacity-40 cursor-pointer"
                              >
                                <Plus className="h-3.5 w-3.5" />
                              </button>
                            </div>
                            <button
                              type="button"
                              disabled={busy}
                              onClick={() => removeMut.mutate(it.id)}
                              className="text-xs text-bm-text-muted hover:text-bm-sale inline-flex items-center gap-1 cursor-pointer"
                            >
                              <Trash2 className="h-3.5 w-3.5" /> Xóa
                            </button>
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              );
            })}
          </div>

          <div className="lg:col-span-4 bm-card p-5 space-y-4 lg:sticky lg:top-[96px]">
            <h2 className="text-base font-bold text-bm-text">Tóm tắt thanh toán</h2>
            <div className="space-y-2 text-sm">
              <div className="flex justify-between text-bm-text-muted">
                <span>Sản phẩm đã chọn</span>
                <span className="font-medium text-bm-text tabular-nums">{cart.selected_count}</span>
              </div>
              <div className="flex justify-between text-bm-text-muted text-xs">
                <span>Phí vận chuyển & Voucher</span>
                <span>Tính ở bước thanh toán</span>
              </div>
              <div className="pt-2 border-t border-[#edf0f4] flex justify-between items-baseline">
                <span className="font-semibold text-bm-text">Tạm tính</span>
                <span className="text-2xl font-semibold tracking-tight text-bm-sale tabular-nums">{formatVND(cart.selected_subtotal)}</span>
              </div>
            </div>
            <button
              type="button"
              disabled={cart.selected_count === 0 || cart.has_unavailable_selected || busy}
              onClick={() => navigate('/thanh-toan')}
              className="w-full py-3 rounded-xl text-sm font-semibold bm-btn-primary disabled:opacity-50 cursor-pointer"
            >
              Tiến hành đặt hàng ({cart.selected_count})
            </button>
          </div>
        </div>
      </div>
    );
  }
}

export function CartRoute() {
  const state = useCartPage();
  if (!state || !('viewProps' in state)) return state;
  return <CartPage {...state.viewProps} />;
}

function useCheckoutPage() {
  const qc = useQueryClient();
  const navigate = useNavigate();
  const location = useLocation();
  const navState = location.state as { repurchaseWarnings?: string[] } | null;
  const repurchaseWarnings = navState?.repurchaseWarnings ?? [];

  const [addressId, setAddressId] = useState<number | null>(null);
  const [paymentMethod, setPaymentMethod] = useState<'cod' | 'online'>('cod');
  const [onlineOutcome, setOnlineOutcome] = useState<'paid' | 'failed' | 'unknown'>('paid');
  const [shopOnlineOutcomes, setShopOnlineOutcomes] = useState<Record<string, 'paid' | 'failed' | 'unknown'>>({});
  const [customPerShopOutcomes, setCustomPerShopOutcomes] = useState(false);
  const [shopVouchers, setShopVouchers] = useState<Record<string, string>>({});
  const [voucherInputs, setVoucherInputs] = useState<Record<string, string>>({});
  const [note, setNote] = useState('');
  const [confirmPrices, setConfirmPrices] = useState(false);
  const [quoteConflictMsg, setQuoteConflictMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [idemNonce, setIdemNonce] = useState(0);

  const buy = new URLSearchParams(location.search).get('buy');
  const cartKey = buy === null ? ['cart'] : ['checkout-preview', buy];
  const idempotencyKey = useMemo(
    () => `chk-${Date.now()}-${idemNonce}-${Math.random().toString(36).slice(2, 10)}`,
    [buy, idemNonce]
  );

  const { data: cart, isLoading: loadingCart, error: cartError, refetch: retryCart } = useQuery({
    queryKey: cartKey,
    queryFn: () =>
      apiRequest<Cart>(
        buy === null ? '/api/v1/cart' : '/api/v1/checkout/preview?buy=' + encodeURIComponent(buy)
      ),
    retry: false,
  });

  const { data: addresses = [], isLoading: loadingAddr, error: addressError, refetch: retryAddress } = useQuery({
    queryKey: ['addresses'],
    queryFn: () => apiRequest<Address[]>('/api/v1/addresses'),
  });

  const editor = useAddressEditor(!addresses.length, (savedId) => {
    setAddressId(savedId);
    setQuoteConflictMsg(null);
  });
  const selectedAddressId =
    addresses.find((a) => a.id === addressId)?.id ??
    addresses.find((a) => a.is_default)?.id ??
    addresses[0]?.id ??
    null;

  const selectedGroups = (cart?.groups || [])
    .map((g) => ({ ...g, items: g.items.filter((i) => i.selected) }))
    .filter((g) => g.items.length > 0);

  const voucherQueries = useQueries({
    queries: selectedGroups.map((g) => ({
      queryKey: ['shop-vouchers', g.shop_slug],
      queryFn: () => apiRequest<Voucher[]>(`/api/v1/shops/${encodeURIComponent(g.shop_slug)}/vouchers`),
      staleTime: 30_000,
    })),
  });

  const vouchersByShop: Record<number, Voucher[]> = {};
  selectedGroups.forEach((g, idx) => {
    vouchersByShop[g.shop_id] = voucherQueries[idx]?.data ?? [];
  });

  const cartSignature = selectedGroups
    .map((g) => g.items.map((i) => `${i.variant_id}:${i.quantity}:${i.current_price}`).join(','))
    .join('|');
  const vouchersJson = JSON.stringify(shopVouchers);
  const quoteKey = ['checkout-quote', buy ?? 'cart', selectedAddressId, vouchersJson, cartSignature];

  const { data: quote, isFetching: loadingQuote, error: quoteError } = useQuery({
    queryKey: quoteKey,
    queryFn: () =>
      apiRequest<CheckoutQuote>('/api/v1/checkout/quote', {
        method: 'POST',
        body: JSON.stringify({
          ...(buy === null ? {} : { buy }),
          address_id: addressId ?? selectedAddressId,
          shop_vouchers: shopVouchers,
        }),
      }),
    enabled: selectedGroups.length > 0,
    retry: false,
  });

  useEffect(() => {
    if (quote?.address_deleted && addressId !== null) {
      setAddressId(quote.address?.id ?? null);
    }
  }, [quote?.address_deleted, quote?.address?.id, addressId]);

  const applyShopVoucher = (shopId: number, code: string) => {
    const clean = code.trim().toUpperCase();
    setQuoteConflictMsg(null);
    setErr(null);
    setVoucherInputs((prev) => ({ ...prev, [String(shopId)]: clean }));
    setShopVouchers((prev) => {
      const next = { ...prev };
      if (clean) next[String(shopId)] = clean;
      else delete next[String(shopId)];
      return next;
    });
  };

  const checkoutMut = useMutation({
    mutationFn: () =>
      apiRequest<Order[]>('/api/v1/checkout', {
        method: 'POST',
        body: JSON.stringify({
          ...(buy === null ? {} : { buy }),
          expected_items: selectedGroups.flatMap((group) =>
            group.items.map(({ id, variant_id, quantity, current_price }) => ({
              id,
              variant_id,
              quantity,
              current_price,
            }))
          ),
          quote_hash: quote?.quote_hash ?? null,
          address_id: selectedAddressId,
          payment_method: paymentMethod,
          online_outcome: paymentMethod === 'online' ? onlineOutcome : null,
          shop_online_outcomes:
            paymentMethod === 'online' && selectedGroups.length > 1 && customPerShopOutcomes
              ? shopOnlineOutcomes
              : {},
          shop_vouchers: shopVouchers,
          idempotency_key: idempotencyKey,
          note: note.trim() || null,
          confirm_current_prices: confirmPrices,
        }),
      }),
    onSuccess: (orders) => {
      qc.invalidateQueries({ queryKey: cartKey });
      for (const k of ['cart', 'orders', 'checkout-quote', 'shop-vouchers', 'products', 'product', 'search', 'auth']) {
        qc.invalidateQueries({ queryKey: [k] });
      }
      const groupId = orders[0]?.checkout_group_id;
      const target = groupId ? `/xac-nhan-don?group=${encodeURIComponent(groupId)}` : '/xac-nhan-don';
      navigate(target, {
        replace: true,
        state: { ids: orders.map((o) => o.id), buy, groupId },
      });
    },
    onError: (e) => {
      if (e instanceof ApiError) {
        if (e.code === 'QUOTE_CHANGED') {
          setIdemNonce((n) => n + 1);
          const freshQuote = e.extra?.quote as CheckoutQuote | undefined;
          if (freshQuote) {
            qc.setQueryData(quoteKey, freshQuote);
          }
          qc.invalidateQueries({ queryKey: cartKey });
          qc.invalidateQueries({ queryKey: ['checkout-quote'] });
          setQuoteConflictMsg(
            'Báo giá đơn hàng vừa thay đổi (giá sản phẩm, tồn kho, voucher hoặc phí vận chuyển). Vui lòng kiểm tra báo giá mới bên dưới và bấm Đặt hàng ngay để xác nhận.'
          );
          setErr(null);
        } else if (e.code === 'CART_CHANGED') {
          setIdemNonce((n) => n + 1);
          qc.invalidateQueries({ queryKey: cartKey });
          qc.invalidateQueries({ queryKey: ['checkout-quote'] });
          setConfirmPrices(false);
          setErr(e.message);
        } else if (e.code === 'PRICE_CHANGED') {
          setIdemNonce((n) => n + 1);
          qc.invalidateQueries({ queryKey: cartKey });
          qc.invalidateQueries({ queryKey: ['checkout-quote'] });
          setConfirmPrices(true);
          setErr('Giá sản phẩm vừa cập nhật. Vui lòng kiểm tra lại và bấm Đặt hàng lần nữa để xác nhận giá mới.');
        } else if (e.code === 'ADDRESS_DELETED') {
          setIdemNonce((n) => n + 1);
          setAddressId(null);
          qc.invalidateQueries({ queryKey: ['addresses'] });
          qc.invalidateQueries({ queryKey: ['checkout-quote'] });
          setErr(e.message);
        } else {
          setErr(e.message);
        }
      } else {
        setErr('Không thể đặt hàng lúc này.');
      }
    },
  });

  if (loadingCart || loadingAddr) return <div className="bm-container px-4 py-6"><LoadingState /></div>;

  if (cartError || addressError) {
    return (
      <ErrorState
        message={cartError instanceof ApiError ? cartError.message : 'Không thể tải thông tin thanh toán.'}
        onRetry={() => (cartError ? retryCart() : retryAddress())}
      />
    );
  }

  if (selectedGroups.length === 0) {
    return (
      <div className="bm-container px-4 py-10">
        <EmptyState
          title="Chưa có sản phẩm nào được chọn để thanh toán"
          action={<Link to="/gio-hang" className="px-4 py-2 rounded-lg text-sm font-semibold bm-btn-primary">Quay lại giỏ hàng</Link>}
        />
      </div>
    );
  }
  return {
    viewProps: {
      editor,
      addresses,
      selectedAddressId,
      setAddressId,
      selectedGroups,
      vouchersByShop,
      shopVouchers,
      voucherInputs,
      setVoucherInputs,
      applyShopVoucher,
      quote,
      loadingQuote,
      quoteError,
      paymentMethod,
      setPaymentMethod,
      setOnlineOutcome,
      onlineOutcome,
      customPerShopOutcomes,
      setCustomPerShopOutcomes,
      shopOnlineOutcomes,
      setShopOnlineOutcomes,
      note,
      setNote,
      cart,
      repurchaseWarnings,
      quoteConflictMsg,
      err,
      checkoutMut,
    },
  };
}

type CheckoutPageProps = Extract<ReturnType<typeof useCheckoutPage>, { viewProps: object }>['viewProps'];

export class CheckoutPage extends Component<CheckoutPageProps> {
  render() {
    const {
      editor,
      addresses,
      selectedAddressId,
      setAddressId,
      selectedGroups,
      vouchersByShop,
      shopVouchers,
      voucherInputs,
      setVoucherInputs,
      applyShopVoucher,
      quote,
      loadingQuote,
      quoteError,
      paymentMethod,
      setPaymentMethod,
      setOnlineOutcome,
      onlineOutcome,
      customPerShopOutcomes,
      setCustomPerShopOutcomes,
      shopOnlineOutcomes,
      setShopOnlineOutcomes,
      note,
      setNote,
      cart,
      repurchaseWarnings,
      quoteConflictMsg,
      err,
      checkoutMut,
    } = this.props;

    const hasVoucherError = Boolean(quote?.shops.some((sh) => sh.voucher_error));
    const hasUnavailable = Boolean(quote?.has_unavailable_items || cart?.has_unavailable_selected);
    const totalPayable = quote ? quote.total_payable : cart?.selected_subtotal ?? 0;

    return (
      <div className="bm-container px-3 sm:px-4 py-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h1 className="text-2xl font-semibold tracking-tight text-bm-text">Thanh toán & Xác nhận đơn hàng</h1>
          {quote?.customer_tier_label && (
            <span className="px-3 py-1 rounded-full bg-bm-bg-soft text-bm-primary text-xs font-semibold">
              {quote.customer_tier_label}
            </span>
          )}
        </div>

        {repurchaseWarnings.length > 0 && (
          <div className="rounded-xl bg-amber-50 border border-amber-200 p-4 text-xs text-amber-900 space-y-1">
            <p className="font-semibold flex items-center gap-1.5">
              <AlertTriangle className="h-4 w-4 shrink-0" />
              Lưu ý khi mua lại đơn hàng
            </p>
            <ul className="list-disc pl-5 space-y-0.5">
              {repurchaseWarnings.map((w, i) => (
                <li key={i}>{w}</li>
              ))}
            </ul>
          </div>
        )}

        {quote?.address_deleted && (
          <div role="alert" className="rounded-xl bg-amber-50 border border-amber-200 p-4 text-xs text-amber-900 flex items-start gap-2">
            <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" />
            <span>Địa chỉ giao hàng bạn chọn trước đó đã bị xóa. Hệ thống đã chuyển về địa chỉ mặc định và tính lại báo giá.</span>
          </div>
        )}

        {quoteConflictMsg && (
          <div role="alert" className="rounded-xl bg-amber-50 border border-amber-300 p-4 text-xs text-amber-950 font-medium flex items-start gap-2">
            <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5 text-amber-700" />
            <span>{quoteConflictMsg}</span>
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          <div className="lg:col-span-8 space-y-4">
            {/* Address selection */}
            <div className="bm-card p-5 space-y-3">
              <div className="flex items-center justify-between gap-2">
                <h2 className="text-sm font-bold text-bm-text">1. Địa chỉ nhận hàng</h2>
                <button
                  type="button"
                  className="text-xs font-semibold text-bm-primary hover:underline cursor-pointer"
                  disabled={editor.visible || checkoutMut.isPending}
                  onClick={() => editor.open()}
                >
                  {addresses.length ? 'Thêm địa chỉ' : 'Thêm địa chỉ ngay'}
                </button>
              </div>
              {editor.visible && <AddressEditor {...editor} />}
              {addresses.length === 0 ? (
                <p className="text-xs text-bm-sale">Bạn chưa có địa chỉ giao hàng.</p>
              ) : (
                <div className="space-y-2">
                  {addresses.map((a) => (
                    <label
                      key={a.id}
                      className={`flex items-start gap-3 p-3 rounded-xl border cursor-pointer ${
                        selectedAddressId === a.id ? 'border-bm-primary bg-bm-bg-soft/40' : 'border-bm-border'
                      }`}
                    >
                      <input
                        type="radio"
                        name="address"
                        checked={selectedAddressId === a.id}
                        onChange={() => setAddressId(a.id)}
                        className="mt-1"
                      />
                      <div className="text-xs min-w-0">
                        <p className="font-bold text-bm-text">{a.recipient_name} • {a.phone}{a.is_default && ' • Mặc định'}</p>
                        <p className="text-bm-text-muted mt-0.5 break-words">{a.street_address}, {a.ward}, {a.district}, {a.province}</p>
                      </div>
                    </label>
                  ))}
                  <button
                    type="button"
                    className="text-xs font-semibold text-bm-primary hover:underline cursor-pointer"
                    disabled={editor.visible || checkoutMut.isPending}
                    onClick={() => editor.open(addresses.find((a) => a.id === selectedAddressId))}
                  >
                    Sửa địa chỉ đã chọn
                  </button>
                </div>
              )}
            </div>

            {/* Items grouped by shop with voucher & shipping quote breakdown */}
            <div className="bm-card p-5 space-y-4">
              <h2 className="text-sm font-bold text-bm-text">
                2. Sản phẩm, Voucher & Vận chuyển ({selectedGroups.length} gian hàng → tạo {selectedGroups.length} đơn riêng trong cùng giao dịch)
              </h2>
              {selectedGroups.map((g) => {
                const qShop = quote?.shops.find((s) => s.shop_id === g.shop_id);
                const shopVoucherList = vouchersByShop[g.shop_id] || [];
                const activeCode = shopVouchers[String(g.shop_id)] || '';
                const inputCode = voucherInputs[String(g.shop_id)] ?? activeCode;

                return (
                  <div key={g.shop_id} className="rounded-xl border border-bm-border overflow-hidden">
                    <div className="px-3.5 py-2.5 bg-bm-bg flex flex-wrap items-center justify-between gap-2 text-xs">
                      <span className="font-bold text-bm-text inline-flex items-center gap-1.5">
                        <Store className="h-3.5 w-3.5 text-bm-primary" />
                        {g.shop_name}
                      </span>
                      <span className="text-bm-text-muted inline-flex items-center gap-1">
                        <Truck className="h-3.5 w-3.5 text-bm-primary" />
                        Từ {g.shop_city} {qShop ? `· ${qShop.shipping_zone_label}` : ''}
                      </span>
                    </div>

                    <div className="divide-y divide-[#edf0f4]">
                      {(qShop?.items ?? g.items).map((it) => {
                        const unitPrice = 'unit_price' in it ? it.unit_price : it.current_price;
                        return (
                          <div key={it.id} className="p-3 flex items-center justify-between gap-3 text-xs">
                            <div className="min-w-0">
                              <p className="font-semibold text-bm-text truncate">{it.product_name}</p>
                              <p className="text-bm-text-muted">
                                {it.variant_name} × {it.quantity} ({formatVND(unitPrice)})
                              </p>
                              {it.price_changed && (
                                <p className="text-amber-700 font-medium">Giá đã cập nhật từ {formatVND(it.added_price)} → {formatVND(unitPrice)}</p>
                              )}
                              {!it.is_available && <p className="text-bm-sale">{it.unavailable_reason}</p>}
                            </div>
                            <span className="font-bold text-bm-text shrink-0 tabular-nums">{formatVND(it.line_total)}</span>
                          </div>
                        );
                      })}
                    </div>

                    {/* Per-shop voucher picker + manual input */}
                    <div className="p-3.5 bg-[#fafbfd] border-t border-[#edf0f4] space-y-2.5 text-xs">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="inline-flex items-center gap-1 font-semibold text-bm-text shrink-0">
                          <Tag className="h-3.5 w-3.5 text-bm-primary" />
                          Voucher shop:
                        </span>
                        <input
                          type="text"
                          aria-label={`Mã giảm giá cho ${g.shop_name}`}
                          value={inputCode}
                          onChange={(e) => setVoucherInputs((prev) => ({ ...prev, [String(g.shop_id)]: e.target.value }))}
                          placeholder="Nhập mã voucher..."
                          className="flex-1 min-w-[140px] rounded-lg border border-bm-border bg-white px-2.5 py-1.5 text-xs uppercase"
                        />
                        <button
                          type="button"
                          onClick={() => applyShopVoucher(g.shop_id, inputCode)}
                          className="px-3 py-1.5 rounded-lg border border-bm-primary text-bm-primary font-semibold hover:bg-bm-bg-soft cursor-pointer"
                        >
                          Áp dụng
                        </button>
                        {activeCode && (
                          <button
                            type="button"
                            onClick={() => applyShopVoucher(g.shop_id, '')}
                            className="px-2.5 py-1.5 rounded-lg border border-bm-border text-bm-text-muted hover:text-bm-sale cursor-pointer"
                          >
                            Bỏ mã
                          </button>
                        )}
                      </div>

                      {shopVoucherList.length > 0 && (
                        <div className="flex flex-wrap gap-1.5">
                          {shopVoucherList.map((v) => {
                            const isPicked = activeCode === v.code;
                            const discText =
                              v.discount_type === 'percent'
                                ? `-${v.discount_value}%${v.max_discount_amount ? ` (tối đa ${formatVND(v.max_discount_amount)})` : ''}`
                                : `-${formatVND(v.discount_value)}`;
                            return (
                              <button
                                key={v.id}
                                type="button"
                                onClick={() => applyShopVoucher(g.shop_id, isPicked ? '' : v.code)}
                                className={`px-2.5 py-1 rounded-lg border text-[11px] text-left cursor-pointer ${
                                  isPicked
                                    ? 'border-bm-primary bg-bm-bg-soft text-bm-primary font-semibold'
                                    : 'border-bm-border bg-white text-bm-text hover:border-bm-primary'
                                }`}
                              >
                                <span className="font-bold">{v.code}</span> · {discText}
                                {v.min_order_amount > 0 ? ` (Đơn từ ${formatVND(v.min_order_amount)})` : ''}
                              </button>
                            );
                          })}
                        </div>
                      )}

                      {qShop?.voucher_error && (
                        <p role="alert" className="text-bm-sale font-medium">{qShop.voucher_error}</p>
                      )}

                      {qShop && (
                        <div className="pt-2 border-t border-bm-border/70 grid grid-cols-1 sm:grid-cols-2 gap-1.5 text-xs">
                          <div className="flex justify-between sm:justify-start sm:gap-2 text-bm-text-muted">
                            <span>Tiền hàng:</span>
                            <span className="font-medium text-bm-text tabular-nums">{formatVND(qShop.subtotal)}</span>
                          </div>
                          <div className="flex justify-between sm:justify-end sm:gap-2 text-bm-text-muted">
                            <span>Vận chuyển ({qShop.shipping_zone_label}):</span>
                            <span className="font-medium text-bm-text tabular-nums">{formatVND(qShop.base_shipping_fee)}</span>
                          </div>
                          {qShop.voucher_discount > 0 && (
                            <div className="flex justify-between sm:justify-start sm:gap-2 text-emerald-700">
                              <span>Voucher ({qShop.voucher_code}):</span>
                              <span className="font-semibold tabular-nums">-{formatVND(qShop.voucher_discount)}</span>
                            </div>
                          )}
                          {qShop.vip_shipping_discount > 0 && (
                            <div className="flex justify-between sm:justify-end sm:gap-2 text-emerald-700">
                              <span>Ưu đãi VIP vận chuyển:</span>
                              <span className="font-semibold tabular-nums">-{formatVND(qShop.vip_shipping_discount)}</span>
                            </div>
                          )}
                          <div className="sm:col-span-2 flex justify-between items-baseline pt-1 font-semibold text-bm-text">
                            <span>Tổng đơn gian hàng này</span>
                            <span className="text-sm text-bm-primary tabular-nums">{formatVND(qShop.total_amount)}</span>
                          </div>
                        </div>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>

            {/* Payment method */}
            <div className="bm-card p-5 space-y-3">
              <h2 className="text-sm font-bold text-bm-text">3. Phương thức thanh toán</h2>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <label className={`p-3.5 rounded-xl border cursor-pointer ${paymentMethod === 'cod' ? 'border-bm-primary bg-bm-bg-soft/40' : 'border-bm-border'}`}>
                  <div className="flex items-center gap-2">
                    <input type="radio" checked={paymentMethod === 'cod'} onChange={() => setPaymentMethod('cod')} />
                    <span className="text-sm font-semibold">Thanh toán khi nhận hàng (COD)</span>
                  </div>
                  <p className="text-xs text-bm-text-muted mt-1 pl-5">Trả tiền mặt khi nhận hàng thành công.</p>
                </label>
                {IS_LOCAL_DEMO && (
                  <label className={`p-3.5 rounded-xl border cursor-pointer ${paymentMethod === 'online' ? 'border-bm-primary bg-bm-bg-soft/40' : 'border-bm-border'}`}>
                    <div className="flex items-center gap-2">
                      <input type="radio" checked={paymentMethod === 'online'} onChange={() => setPaymentMethod('online')} />
                      <span className="text-sm font-semibold">Thanh toán trực tuyến (Mô phỏng)</span>
                    </div>
                    <p className="text-xs text-bm-text-muted mt-1 pl-5">Chọn kịch bản Paid / Failed / Unknown để kiểm thử.</p>
                  </label>
                )}
              </div>

              {IS_LOCAL_DEMO && paymentMethod === 'online' && (
                <div className="rounded-xl bg-bm-bg border border-bm-border p-3.5 space-y-3">
                  <p className="text-xs font-semibold text-bm-primary">Kết quả cổng thanh toán mô phỏng:</p>
                  <div className="flex flex-wrap gap-2 text-xs">
                    {([
                      { id: 'paid', label: 'Paid (Thành công)' },
                      { id: 'failed', label: 'Failed (Thất bại — giữ đơn 15 phút để thử lại)' },
                      { id: 'unknown', label: 'Unknown (Chờ Admin đối soát)' },
                    ] as const).map((o) => (
                      <button
                        key={o.id}
                        type="button"
                        onClick={() => setOnlineOutcome(o.id)}
                        className={`px-3 py-1.5 rounded-lg border font-medium cursor-pointer ${
                          onlineOutcome === o.id ? 'bg-bm-primary text-white border-bm-primary' : 'bg-white border-bm-border'
                        }`}
                      >
                        {o.label}
                      </button>
                    ))}
                  </div>

                  {selectedGroups.length > 1 && (
                    <div className="pt-2 border-t border-bm-border space-y-2">
                      <label className="inline-flex items-center gap-2 text-xs font-medium text-bm-text cursor-pointer">
                        <input
                          type="checkbox"
                          checked={customPerShopOutcomes}
                          onChange={(e) => setCustomPerShopOutcomes(e.target.checked)}
                        />
                        Tùy chỉnh kết quả mô phỏng riêng cho từng gian hàng
                      </label>
                      {customPerShopOutcomes && (
                        <div className="space-y-2">
                          {selectedGroups.map((g) => {
                            const val = shopOnlineOutcomes[String(g.shop_id)] || onlineOutcome;
                            return (
                              <div key={g.shop_id} className="flex flex-wrap items-center justify-between gap-2 bg-white p-2.5 rounded-lg border border-bm-border text-xs">
                                <span className="font-semibold text-bm-text">{g.shop_name}</span>
                                <select
                                  aria-label={`Kết quả cho ${g.shop_name}`}
                                  value={val}
                                  onChange={(e) =>
                                    setShopOnlineOutcomes((prev) => ({
                                      ...prev,
                                      [String(g.shop_id)]: e.target.value as 'paid' | 'failed' | 'unknown',
                                    }))
                                  }
                                  className="rounded-md border border-bm-border px-2 py-1 text-xs bg-white"
                                >
                                  <option value="paid">Paid</option>
                                  <option value="failed">Failed</option>
                                  <option value="unknown">Unknown</option>
                                </select>
                              </div>
                            );
                          })}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              )}

              <div>
                <label className="block text-xs font-semibold text-bm-text mb-1">Ghi chú đơn hàng (tùy chọn)</label>
                <input
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                  placeholder="Ví dụ: Giao giờ hành chính..."
                  className="w-full rounded-lg border border-bm-border px-3 py-2 text-sm"
                />
              </div>
            </div>
          </div>

          {/* Summary */}
          <div className="lg:col-span-4 bm-card p-5 space-y-4 lg:sticky lg:top-[96px]">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-base font-bold text-bm-text">Tổng thanh toán</h2>
              {loadingQuote && <span className="text-[11px] text-bm-text-muted">Đang tính báo giá...</span>}
            </div>
            <div className="space-y-2 text-sm">
              <div className="flex justify-between text-bm-text-muted">
                <span>Tiền hàng ({cart?.selected_count} SP)</span>
                <span className="tabular-nums">{formatVND(quote ? quote.total_subtotal : cart?.selected_subtotal)}</span>
              </div>
              {quote && quote.total_voucher_discount > 0 && (
                <div className="flex justify-between text-emerald-700">
                  <span>Giảm giá voucher</span>
                  <span className="font-medium tabular-nums">-{formatVND(quote.total_voucher_discount)}</span>
                </div>
              )}
              <div className="flex justify-between text-bm-text-muted">
                <span>Phí vận chuyển ({quote?.shops.length ?? selectedGroups.length} shop)</span>
                <span className="tabular-nums">
                  {quote
                    ? formatVND(quote.total_shipping_fee + quote.total_vip_shipping_discount)
                    : '—'}
                </span>
              </div>
              {quote && quote.total_vip_shipping_discount > 0 && (
                <div className="flex justify-between text-emerald-700">
                  <span>Ưu đãi vận chuyển VIP</span>
                  <span className="font-medium tabular-nums">-{formatVND(quote.total_vip_shipping_discount)}</span>
                </div>
              )}
              <div className="pt-2 border-t border-[#edf0f4] flex justify-between items-baseline">
                <span className="font-bold">Tổng cộng</span>
                <span className="text-2xl font-semibold tracking-tight text-bm-sale tabular-nums">{formatVND(totalPayable)}</span>
              </div>
            </div>

            {quoteError && (
              <div className="rounded-lg bg-rose-50 border border-rose-200 p-3 text-xs text-bm-sale">
                {quoteError instanceof ApiError ? quoteError.message : 'Không thể tính báo giá lúc này.'}
              </div>
            )}

            {err && (
              <div className="rounded-lg bg-rose-50 border border-rose-200 p-3 text-xs text-bm-sale">{err}</div>
            )}

            <button
              type="button"
              disabled={
                !selectedAddressId ||
                editor.visible ||
                hasUnavailable ||
                hasVoucherError ||
                loadingQuote ||
                checkoutMut.isPending
              }
              onClick={() => checkoutMut.mutate()}
              className="w-full py-3 rounded-xl text-sm font-semibold bm-btn-primary disabled:opacity-50 cursor-pointer"
            >
              {checkoutMut.isPending ? 'Đang xử lý đơn hàng...' : 'Đặt hàng ngay'}
            </button>
          </div>
        </div>
      </div>
    );
  }
}

export function CheckoutRoute() {
  const state = useCheckoutPage();
  if (!state || !('viewProps' in state)) return state;
  return <CheckoutPage {...state.viewProps} />;
}

function useOrderConfirmationPage() {
  const location = useLocation();
  const qc = useQueryClient();
  const groupParam = new URLSearchParams(location.search).get('group');
  const confirmation = location.state as { ids?: number[]; buy?: string | null; groupId?: string } | null;
  const ids = confirmation?.ids ?? [];
  const effectiveGroupId = groupParam || confirmation?.groupId || null;
  const [retryOutcome, setRetryOutcome] = useState<'paid' | 'failed' | 'unknown'>('paid');
  const [retryErr, setRetryErr] = useState<string | null>(null);
  const [retryMsg, setRetryMsg] = useState<string | null>(null);

  const groupQuery = useQuery({
    queryKey: ['checkout-group', effectiveGroupId],
    queryFn: () => apiRequest<CheckoutGroup>(`/api/v1/checkout-groups/${encodeURIComponent(effectiveGroupId!)}`),
    enabled: Boolean(effectiveGroupId),
  });

  const fallbackQuery = useQuery({
    queryKey: ['orders', 'confirmation', ids],
    queryFn: async () => (await apiRequest<Order[]>('/api/v1/orders')).filter((o) => ids.includes(o.id)),
    enabled: !effectiveGroupId && ids.length > 0,
  });

  const retryPaymentMut = useMutation({
    mutationFn: (orderId: number) =>
      apiRequest<Order>(`/api/v1/orders/${orderId}/payments/retry`, {
        method: 'POST',
        body: JSON.stringify({ online_outcome: IS_LOCAL_DEMO ? retryOutcome : 'paid' }),
      }),
    onMutate: () => {
      setRetryErr(null);
      setRetryMsg(null);
    },
    onSuccess: async (updated) => {
      await Promise.all([
        qc.invalidateQueries({ queryKey: ['checkout-group'] }),
        qc.invalidateQueries({ queryKey: ['orders'] }),
        qc.invalidateQueries({ queryKey: ['order', String(updated.id)] }),
        qc.invalidateQueries({ queryKey: ['cart'] }),
        qc.invalidateQueries({ queryKey: ['products'] }),
        qc.invalidateQueries({ queryKey: ['product'] }),
        qc.invalidateQueries({ queryKey: ['shop-vouchers'] }),
        qc.invalidateQueries({ queryKey: ['auth'] }),
      ]);
      setRetryMsg(
        updated.payment_status === 'paid'
          ? `Thanh toán lại thành công cho đơn ${updated.order_code} (lần thử #${updated.payment_attempts?.length ?? 2}).`
          : updated.payment_status === 'unknown'
          ? `Đơn ${updated.order_code} đang chờ Admin đối soát.`
          : `Thanh toán lại đơn ${updated.order_code} chưa thành công. Bạn vẫn có thể thử lại trong thời hạn 15 phút.`
      );
    },
    onError: async (e) => {
      setRetryErr(e instanceof ApiError ? e.message : 'Không thể thanh toán lại đơn hàng.');
      await qc.invalidateQueries({ queryKey: ['checkout-group'] });
      await qc.invalidateQueries({ queryKey: ['orders'] });
    },
  });

  const isLoading = effectiveGroupId ? groupQuery.isLoading : fallbackQuery.isLoading;
  const isError = effectiveGroupId ? groupQuery.isError : fallbackQuery.isError;
  const group = groupQuery.data ?? null;
  const orders = group ? group.orders : fallbackQuery.data ?? [];

  if (isLoading) return <div className="bm-container px-4 py-10"><LoadingState /></div>;
  if (isError || !orders.length) {
    return (
      <div className="bm-container py-10 px-4 text-center text-sm">
        Không tìm thấy thông tin xác nhận.{' '}
        <Link className="underline text-bm-primary font-medium" to="/don-hang">
          Xem đơn hàng của bạn
        </Link>
      </div>
    );
  }

  const reconstructedBuy =
    confirmation?.buy ||
    (orders[0]?.source_type === 'direct'
      ? orders.flatMap((o) => o.items).map((i) => `${i.variant_id}:${i.quantity}`).join(',')
      : null);
  const repurchaseNewUrl = reconstructedBuy ? '/thanh-toan?buy=' + encodeURIComponent(reconstructedBuy) : '/gio-hang';

  return {
    viewProps: {
      group,
      orders,
      repurchaseNewUrl,
      retryOutcome,
      setRetryOutcome,
      retryPaymentMut,
      retryErr,
      retryMsg,
    },
  };
}

type OrderConfirmationPageProps = Extract<ReturnType<typeof useOrderConfirmationPage>, { viewProps: object }>['viewProps'];

export class OrderConfirmationPage extends Component<OrderConfirmationPageProps> {
  render() {
    const {
      group,
      orders,
      repurchaseNewUrl,
      retryOutcome,
      setRetryOutcome,
      retryPaymentMut,
      retryErr,
      retryMsg,
    } = this.props;
    // Priority: cancelled/expired -> unknown reconciliation -> failed -> partial cancelled/failed -> success (BUG-16)
    const cancelled = orders.every((o) => o.order_status === 'cancelled');
    const partialCancelled = !cancelled && orders.some((o) => o.order_status === 'cancelled');
    const unknown = !cancelled && orders.some((o) => o.payment_status === 'unknown' && o.order_status !== 'cancelled');
    const failed = !cancelled && !unknown && orders.every((o) => o.payment_status === 'failed');
    const partialFailed = !cancelled && !unknown && !failed && orders.some((o) => o.payment_status === 'failed');
    const success = !cancelled && !partialCancelled && !unknown && !failed && !partialFailed;
    const canRetryAny = orders.some((o) => Boolean(o.can_retry_payment));

    const title = cancelled
      ? 'Đơn hàng đã hủy'
      : unknown
      ? 'Đang xác minh thanh toán'
      : failed
      ? 'Thanh toán thất bại'
      : partialFailed
      ? 'Một số đơn thanh toán chưa thành công'
      : partialCancelled
      ? 'Một số đơn hàng đã hủy'
      : 'Đặt hàng thành công!';

    const message =
      group?.summary_message ||
      (cancelled
        ? 'Các đơn hàng này đã hủy hoặc hết thời hạn thanh toán. Bạn có thể tạo đơn mới nếu muốn mua lại.'
        : unknown
        ? 'Vui lòng chờ đối soát và theo dõi đơn hàng. Không thanh toán lại trong lúc chờ.'
        : failed
        ? 'Giao dịch chưa thành công. Bấm Thanh toán lại trên đơn bên dưới để thử lại trong 15 phút (giữ nguyên mã đơn).'
        : partialFailed
        ? 'Một số gian hàng chưa hoàn tất thanh toán. Bạn có thể thanh toán lại riêng cho từng đơn chưa thanh toán bên dưới.'
        : partialCancelled
        ? 'Vui lòng kiểm tra trạng thái riêng của từng gian hàng bên dưới.'
        : `Cảm ơn bạn đã mua sắm tại Băng Market. Số đơn hàng đã ghi nhận: ${orders.length}.`);

    const totalSubtotal = group?.total_subtotal ?? orders.reduce((s, o) => s + o.subtotal, 0);
    const totalVoucher = group?.total_voucher_discount ?? orders.reduce((s, o) => s + (o.voucher_discount || 0), 0);
    const totalShipping = group?.total_shipping_fee ?? orders.reduce((s, o) => s + o.shipping_fee, 0);
    const totalVipDisc = group?.total_vip_shipping_discount ?? orders.reduce((s, o) => s + (o.vip_shipping_discount || 0), 0);
    const totalPayable = group?.total_payable ?? orders.reduce((s, o) => s + o.total_amount, 0);
    const totalDue =
      group?.total_due ??
      orders
        .filter((o) => o.order_status !== 'cancelled' && !['paid', 'partially_refunded', 'refunded', 'unknown'].includes(o.payment_status))
        .reduce((s, o) => s + o.total_amount, 0);
    const awaitingReconciliation =
      group?.awaiting_reconciliation_amount ??
      orders
        .filter((o) => o.order_status !== 'cancelled' && o.payment_status === 'unknown')
        .reduce((s, o) => s + o.total_amount, 0);
    const failedOrderCodes =
      group?.failed_order_codes ??
      orders
        .filter((o) => o.order_status === 'pending_payment' && o.payment_status === 'failed')
        .map((o) => o.order_code);

    return (
      <div className="bm-container px-4 py-10 max-w-2xl">
        <div className="bm-card p-6 sm:p-8 text-center space-y-4">
          {success ? (
            <CheckCircle2 className="h-12 w-12 mx-auto text-emerald-600" />
          ) : (
            <AlertTriangle className="h-12 w-12 mx-auto text-amber-600" />
          )}
          <h1 className="text-2xl font-bold text-bm-text">{title}</h1>
          <p className="text-sm text-bm-text-muted">{message}</p>

          {retryMsg && (
            <div role="status" className="rounded-xl bg-emerald-50 border border-emerald-200 p-3 text-xs text-emerald-800 text-left">
              {retryMsg}
            </div>
          )}
          {retryErr && (
            <div role="alert" className="rounded-xl bg-rose-50 border border-rose-200 p-3 text-xs text-bm-sale text-left">
              {retryErr}
            </div>
          )}

          {canRetryAny && IS_LOCAL_DEMO && (
            <div className="rounded-xl border border-amber-200 bg-amber-50/50 p-3 text-left space-y-2">
              <p className="text-xs font-semibold text-amber-950">Kịch bản mô phỏng cho lần Thanh toán lại:</p>
              <div className="flex flex-wrap gap-2 text-xs">
                {([
                  { id: 'paid', label: 'Paid (Thành công)' },
                  { id: 'failed', label: 'Failed (Thất bại)' },
                  { id: 'unknown', label: 'Unknown (Chờ đối soát)' },
                ] as const).map((opt) => (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => setRetryOutcome(opt.id)}
                    className={`px-3 py-1.5 rounded-lg border font-medium cursor-pointer ${
                      retryOutcome === opt.id ? 'bg-bm-primary text-white border-bm-primary' : 'bg-white border-bm-border'
                    }`}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            </div>
          )}

          <div className="text-left rounded-xl border border-bm-border bg-bm-bg/50 p-4 text-xs space-y-1.5">
            <div className="flex justify-between text-bm-text-muted">
              <span>Tổng tiền hàng ({orders.length} đơn)</span>
              <span className="tabular-nums text-bm-text font-medium">{formatVND(totalSubtotal)}</span>
            </div>
            {totalVoucher > 0 && (
              <div className="flex justify-between text-emerald-700">
                <span>Tổng giảm voucher</span>
                <span className="tabular-nums font-semibold">-{formatVND(totalVoucher)}</span>
              </div>
            )}
            <div className="flex justify-between text-bm-text-muted">
              <span>Tổng phí vận chuyển</span>
              <span className="tabular-nums text-bm-text font-medium">{formatVND(totalShipping)}</span>
            </div>
            {totalVipDisc > 0 && (
              <div className="flex justify-between text-emerald-700">
                <span>Đã giảm vận chuyển VIP</span>
                <span className="tabular-nums font-semibold">-{formatVND(totalVipDisc)}</span>
              </div>
            )}
            <div className="pt-1.5 border-t border-bm-border flex justify-between font-bold text-sm text-bm-text">
              <span>Tổng giá trị đơn hàng</span>
              <span className="text-bm-text tabular-nums">{formatVND(totalPayable)}</span>
            </div>
            <div className="flex justify-between font-bold text-sm text-bm-text">
              <span>Còn phải thanh toán / thu hộ</span>
              <span className="text-bm-sale tabular-nums">{formatVND(totalDue)}</span>
            </div>
            {awaitingReconciliation > 0 && (
              <div className="flex justify-between text-amber-800 font-medium">
                <span>Khoản đang chờ đối soát</span>
                <span className="tabular-nums">{formatVND(awaitingReconciliation)}</span>
              </div>
            )}
            {failedOrderCodes.length > 0 && (
              <div className="pt-1 text-[11px] text-bm-sale font-medium">
                Số đơn cần thanh toán lại: {failedOrderCodes.length} / {orders.length} gian hàng
              </div>
            )}
          </div>

          {orders.length > 0 && (
            <div className="text-left space-y-2.5 pt-1">
              {orders.map((o) => {
                const st = ORDER_STATUS_LABELS[o.order_status] || { label: o.order_status, cls: 'bg-slate-100' };
                const pt = PAYMENT_STATUS_LABELS[o.payment_status] || { label: o.payment_status, cls: 'bg-slate-100' };
                return (
                  <div
                    key={o.id}
                    className="p-3.5 rounded-xl border border-bm-border bg-bm-bg/60 space-y-2"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
                      <Link to={`/don-hang/${o.id}`} className="font-bold text-bm-primary hover:underline">
                        {o.order_code}
                      </Link>
                      <span className="font-bold text-bm-text tabular-nums">{formatVND(o.total_amount)}</span>
                    </div>
                    <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-bm-text-muted">
                      <span>Gian hàng: {o.shop_name}</span>
                      <span className="inline-flex flex-wrap gap-1.5">
                        <span className={`px-2 py-0.5 rounded-full border text-[11px] font-medium ${st.cls}`}>{st.label}</span>
                        <span className={`px-2 py-0.5 rounded-full border text-[11px] font-medium ${pt.cls}`}>{pt.label}</span>
                      </span>
                    </div>
                    {o.can_retry_payment ? (
                      <div className="pt-1 flex flex-wrap items-center justify-between gap-2 border-t border-bm-border/70">
                        <span className="text-[11px] text-amber-900">
                          {o.payment_expires_at ? `Hạn thanh toán lại: ${formatVnDateTime(o.payment_expires_at)}` : 'Còn trong hạn 15 phút'}
                        </span>
                        <div className="flex flex-wrap items-center gap-2">
                          <button
                            type="button"
                            disabled={retryPaymentMut.isPending}
                            onClick={() => retryPaymentMut.mutate(o.id)}
                            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-semibold bm-btn-primary disabled:opacity-50 cursor-pointer"
                          >
                            <RefreshCw className="h-3.5 w-3.5" />
                            {retryPaymentMut.isPending ? 'Đang xử lý...' : 'Thanh toán lại'}
                          </button>
                          <Link to={`/don-hang/${o.id}`} className="text-xs font-medium text-bm-primary hover:underline">
                            Chi tiết đơn
                          </Link>
                        </div>
                      </div>
                    ) : (
                      <div className="flex justify-end">
                        <Link to={`/don-hang/${o.id}`} className="text-xs font-medium text-bm-primary hover:underline">
                          Xem chi tiết đơn →
                        </Link>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}

          <div className="pt-3 flex flex-wrap items-center justify-center gap-3">
            <Link to="/don-hang" className="px-5 py-2.5 rounded-xl text-sm font-semibold bm-btn-primary">
              Xem danh sách đơn hàng
            </Link>
            {cancelled && (
              <Link to={repurchaseNewUrl} className="px-5 py-2.5 rounded-xl text-sm font-medium border border-bm-primary text-bm-primary bg-white hover:bg-bm-bg-soft">
                Mua lại (tạo đơn mới)
              </Link>
            )}
            <Link to="/" className="px-5 py-2.5 rounded-xl text-sm font-medium border border-bm-border bg-white hover:bg-bm-bg">
              Tiếp tục mua sắm
            </Link>
          </div>
        </div>
      </div>
    );
  }
}

export function OrderConfirmationRoute() {
  const state = useOrderConfirmationPage();
  if (!state || !('viewProps' in state)) return state;
  return <OrderConfirmationPage {...state.viewProps} />;
}
