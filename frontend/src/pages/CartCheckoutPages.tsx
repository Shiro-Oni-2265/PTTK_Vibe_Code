import { catalogImage } from '@/lib/catalogImage';
import { useMemo, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertTriangle, CheckCircle2, Minus, Plus, ShoppingCart, Store, Trash2 } from 'lucide-react';
import { apiRequest, ApiError } from '@/lib/api';
import { formatVND, ORDER_STATUS_LABELS, PAYMENT_STATUS_LABELS } from '@/lib/format';
import type { Address, Cart, Order } from '@/types/api';
import { EmptyState, ErrorState, LoadingState } from '@/components/StateViews';

export function CartPage() {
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

  const confirmPriceMut = useMutation({
    mutationFn: () => apiRequest<Cart>('/api/v1/cart/confirm-prices', { method: 'POST' }),
    onSuccess: (next) => {
      qc.setQueryData(['cart'], next);
      setErr(null);
    },
    onError: e => setErr(e instanceof ApiError ? e.message : 'Không thể cập nhật giỏ hàng.'),
  });

  const removeMut = useMutation({
    mutationFn: (id: number) => apiRequest<Cart>(`/api/v1/cart/items/${id}`, { method: 'DELETE' }),
    onSuccess: (next) => {
      qc.setQueryData(['cart'], next);
      setErr(null);
    },
    onError: e => setErr(e instanceof ApiError ? e.message : 'Không thể cập nhật giỏ hàng.'),
  });

  const busy = updateMut.isPending || removeMut.isPending || confirmPriceMut.isPending;
  if (isError) return <ErrorState onRetry={() => refetch()} />;
  if (isLoading) return <div className="bm-container px-4 py-6"><LoadingState text="Đang tải giỏ hàng..." /></div>;

  if (!cart || cart.groups.length === 0) {
    return (
      <div className="bm-container px-4 py-10">
        <EmptyState
          title="Giỏ hàng của bạn đang trống"
          description="Khám phá hơn 50 sản phẩm tại Băng Market hoặc thử tìm kiếm nhanh bằng AI."
          action={<Link to="/" className="px-5 py-2.5 rounded-xl text-sm font-semibold bm-btn-primary">Tiếp tục mua sắm</Link>}
        />
      </div>
    );
  }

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
            disabled={busy} onClick={() => confirmPriceMut.mutate()}
            className="px-3 py-1.5 rounded-lg bg-amber-600 text-white font-semibold cursor-pointer"
          >
            Xác nhận giá hiện tại
          </button>
        </div>
      )}

      {err && <div className="rounded-xl bg-rose-50 border border-rose-200 p-3 text-xs text-bm-sale">{err}</div>}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <div className="lg:col-span-8 space-y-3">
          {cart.groups.map((g) => (
            <div key={g.shop_id} className="bm-card overflow-hidden">
              <div className="px-4 py-3 bg-[#FBFDFF] border-b border-bm-border flex items-center justify-between">
                <Link to={`/gian-hang/${g.shop_slug}`} className="inline-flex items-center gap-2 text-sm font-bold text-bm-text hover:text-bm-primary">
                  <Store className="h-4 w-4 text-bm-primary" />
                  {g.shop_name}
                </Link>
                <span className="text-xs text-bm-text-muted">{g.shop_city}</span>
              </div>
              <div className="divide-y divide-[#edf0f4]">
                {g.items.map((it) => (
                  <div key={it.id} className="p-4 flex gap-3 items-start">
                    <input
                      type="checkbox"
                      aria-label={`Chọn ${it.product_name}`}
                      checked={it.selected} disabled={busy}
                      onChange={(e) => updateMut.mutate({ id: it.id, body: { selected: e.target.checked } })}
                      className="mt-2 h-4 w-4 rounded border-bm-border"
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
                        <span className="text-sm font-bold text-bm-text">{formatVND(it.current_price)}</span>
                        {it.price_changed && (
                          <span className="text-xs text-amber-700 font-medium">
                            (Giá cũ: {formatVND(it.added_price)})
                          </span>
                        )}
                      </div>
                      {!it.is_available && (
                        <p className="text-xs text-bm-sale font-medium mt-1">{it.unavailable_reason}</p>
                      )}
                      <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2">
                        <div className="inline-flex items-center border border-bm-border rounded-lg">
                          <button
                            type="button"
                            aria-label="Giảm số lượng" disabled={busy || it.quantity <= 1}
                            onClick={() => updateMut.mutate({ id: it.id, body: { quantity: it.quantity - 1 } })}
                            className="p-1.5 hover:bg-bm-bg disabled:opacity-40 cursor-pointer"
                          >
                            <Minus className="h-3.5 w-3.5" />
                          </button>
                          <span className="px-3 text-xs font-semibold">{it.quantity}</span>
                          <button
                            type="button"
                            aria-label="Tăng số lượng" disabled={busy || it.quantity >= Math.min(99, it.stock_available)}
                            onClick={() => updateMut.mutate({ id: it.id, body: { quantity: it.quantity + 1 } })}
                            className="p-1.5 hover:bg-bm-bg disabled:opacity-40 cursor-pointer"
                          >
                            <Plus className="h-3.5 w-3.5" />
                          </button>
                        </div>
                        <button
                          type="button"
                          disabled={busy} onClick={() => removeMut.mutate(it.id)}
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
          ))}
        </div>

        <div className="lg:col-span-4 bm-card p-5 space-y-4 lg:sticky lg:top-[96px]">
          <h2 className="text-base font-bold text-bm-text">Tóm tắt thanh toán</h2>
          <div className="space-y-2 text-sm">
            <div className="flex justify-between text-bm-text-muted">
              <span>Sản phẩm đã chọn</span>
              <span className="font-medium text-bm-text">{cart.selected_count}</span>
            </div>
            <div className="flex justify-between text-bm-text-muted">
              <span>Phí vận chuyển</span>
              <span className="font-medium text-emerald-700">0₫</span>
            </div>
            <div className="pt-2 border-t border-[#edf0f4] flex justify-between items-baseline">
              <span className="font-semibold text-bm-text">Tạm tính</span>
              <span className="text-2xl font-semibold tracking-tight text-bm-sale">{formatVND(cart.selected_subtotal)}</span>
            </div>
          </div>
          <button
            type="button"
            disabled={busy || cart.selected_count === 0 || cart.has_unavailable_selected || cart.has_price_changes}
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

export function CheckoutPage() {
  const qc = useQueryClient();
  const navigate = useNavigate();
  const [addressId, setAddressId] = useState<number | null>(null);
  const [paymentMethod, setPaymentMethod] = useState<'cod' | 'online'>('cod');
  const [onlineOutcome, setOnlineOutcome] = useState<'paid' | 'failed' | 'unknown'>('paid');
  const [note, setNote] = useState('');
  const [confirmPrices, setConfirmPrices] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const idempotencyKey = useMemo(() => `chk-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`, []);

  const { data: cart, isLoading: loadingCart, isError: cartError, refetch: reloadCart } = useQuery({
    queryKey: ['cart'],
    queryFn: () => apiRequest<Cart>('/api/v1/cart'),
  });

  const { data: addresses = [], isLoading: loadingAddr, isError: addressError, refetch: reloadAddresses } = useQuery({
    queryKey: ['addresses'],
    queryFn: () => apiRequest<Address[]>('/api/v1/addresses'),
  });

  const selectedAddressId = addressId ?? addresses.find((a) => a.is_default)?.id ?? addresses[0]?.id ?? null;

  const checkoutMut = useMutation({
    mutationFn: () =>
      apiRequest<Order[]>('/api/v1/checkout', {
        method: 'POST',
        body: JSON.stringify({
          expected_items: selectedGroups.flatMap(group => group.items.map(
            ({ id, variant_id, quantity, current_price }) => ({ id, variant_id, quantity, current_price })
          )),
          address_id: selectedAddressId,
          payment_method: paymentMethod,
          online_outcome: paymentMethod === 'online' ? onlineOutcome : null,
          idempotency_key: idempotencyKey,
          note: note.trim() || null,
          confirm_current_prices: confirmPrices,
        }),
      }),
    onSuccess: (orders) => {
      qc.invalidateQueries({ queryKey: ['cart'] });
      qc.invalidateQueries({ queryKey: ['orders'] });
      const ids = orders.map(o => o.id);
      qc.setQueryData(['orders', 'confirmation', ids], orders);
      navigate('/xac-nhan-don', { replace: true, state: { ids } });
    },
    onError: (e) => {
      if (e instanceof ApiError) {
        if (e.code === 'CART_CHANGED') {
          qc.invalidateQueries({ queryKey: ['cart'] });
          setConfirmPrices(false);
          setErr(e.message);
        } else if (e.code === 'PRICE_CHANGED') {
          qc.invalidateQueries({ queryKey: ['cart'] });
          setConfirmPrices(true);
          setErr('Giá sản phẩm vừa cập nhật. Vui lòng kiểm tra lại và bấm Đặt hàng lần nữa để xác nhận giá mới.');
        } else {
          setErr(e.message);
        }
      } else {
        setErr('Không thể đặt hàng lúc này.');
      }
    },
  });

  if (cartError || addressError) return <ErrorState onRetry={() => { reloadCart(); reloadAddresses(); }} />;
  if (loadingCart || loadingAddr) return <div className="bm-container px-4 py-6"><LoadingState /></div>;

  const selectedGroups = (cart?.groups || [])
    .map((g) => ({ ...g, items: g.items.filter((i) => i.selected) }))
    .filter((g) => g.items.length > 0);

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

  return (
    <div className="bm-container px-3 sm:px-4 py-5 space-y-4">
      <h1 className="text-2xl font-semibold tracking-tight text-bm-text">Thanh toán & Xác nhận đơn hàng</h1>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <div className="lg:col-span-8 space-y-4">
          {/* Address selection */}
          <div className="bm-card p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold text-bm-text">1. Địa chỉ nhận hàng</h2>
              <Link to="/tai-khoan/dia-chi" className="text-xs font-semibold text-bm-primary hover:underline">Quản lý địa chỉ</Link>
            </div>
            {addresses.length === 0 ? (
              <p className="text-xs text-bm-sale">
                Bạn chưa có địa chỉ giao hàng.{' '}
                <Link to="/tai-khoan/dia-chi" className="underline font-semibold">Thêm địa chỉ ngay</Link>
              </p>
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
                    <div className="text-xs">
                      <p className="font-bold text-bm-text">{a.recipient_name} • {a.phone}</p>
                      <p className="text-bm-text-muted mt-0.5">{a.street_address}, {a.ward}, {a.district}, {a.province}</p>
                    </div>
                  </label>
                ))}
              </div>
            )}
          </div>

          {/* Items grouped by shop */}
          <div className="bm-card p-5 space-y-3">
            <h2 className="text-sm font-bold text-bm-text">
              2. Sản phẩm đặt mua ({selectedGroups.length} gian hàng → tạo {selectedGroups.length} đơn riêng trong cùng giao dịch)
            </h2>
            {selectedGroups.map((g) => (
              <div key={g.shop_id} className="rounded-xl border border-bm-border overflow-hidden">
                <div className="px-3.5 py-2 bg-bm-bg text-xs font-bold text-bm-text">{g.shop_name}</div>
                <div className="divide-y divide-[#edf0f4]">
                  {g.items.map((it) => (
                    <div key={it.id} className="p-3 flex items-center justify-between gap-3 text-xs">
                      <div className="min-w-0">
                        <p className="font-semibold text-bm-text truncate">{it.product_name}</p>
                        <p className="text-bm-text-muted">{it.variant_name} × {it.quantity}</p>
                      </div>
                      <span className="font-bold text-bm-text shrink-0">{formatVND(it.line_total)}</span>
                    </div>
                  ))}
                </div>
              </div>
            ))}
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
              {import.meta.env.DEV && <label className={`p-3.5 rounded-xl border cursor-pointer ${paymentMethod === 'online' ? 'border-bm-primary bg-bm-bg-soft/40' : 'border-bm-border'}`}>
                <div className="flex items-center gap-2">
                  <input type="radio" checked={paymentMethod === 'online'} onChange={() => setPaymentMethod('online')} />
                  <span className="text-sm font-semibold">Thanh toán trực tuyến (Mô phỏng)</span>
                </div>
                <p className="text-xs text-bm-text-muted mt-1 pl-5">Chọn kịch bản Paid / Failed / Unknown để kiểm thử.</p>
              </label>}
            </div>

            {import.meta.env.DEV && paymentMethod === 'online' && (
              <div className="rounded-xl bg-bm-bg border border-bm-border p-3.5 space-y-2">
                <p className="text-xs font-semibold text-bm-primary">Kết quả cổng thanh toán mô phỏng:</p>
                <div className="flex flex-wrap gap-2 text-xs">
                  {([
                    { id: 'paid', label: 'Paid (Thành công)' },
                    { id: 'failed', label: 'Failed (Thất bại — hủy & hoàn tồn)' },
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
          <h2 className="text-base font-bold text-bm-text">Tổng thanh toán</h2>
          <div className="space-y-2 text-sm">
            <div className="flex justify-between text-bm-text-muted">
              <span>Tiền hàng ({cart?.selected_count} SP)</span>
              <span>{formatVND(cart?.selected_subtotal)}</span>
            </div>
            <div className="flex justify-between text-bm-text-muted">
              <span>Phí vận chuyển</span>
              <span className="text-emerald-700 font-medium">0₫</span>
            </div>
            <div className="pt-2 border-t border-[#edf0f4] flex justify-between items-baseline">
              <span className="font-bold">Tổng cộng</span>
              <span className="text-2xl font-semibold tracking-tight text-bm-sale">{formatVND(cart?.selected_subtotal)}</span>
            </div>
          </div>

          {err && (
            <div className="rounded-lg bg-rose-50 border border-rose-200 p-3 text-xs text-bm-sale">{err}</div>
          )}

          <button
            type="button"
            disabled={!selectedAddressId || checkoutMut.isPending}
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

export function OrderConfirmationPage() {
  const location = useLocation();
  const ids = (location.state as { ids?: number[] } | null)?.ids ?? [];
  const { data: orders = [], isLoading, isError } = useQuery({
    queryKey: ['orders', 'confirmation', ids],
    queryFn: () => Promise.all(ids.map(id => apiRequest<Order>('/api/v1/orders/' + id))),
    staleTime: 30_000,
    enabled: ids.length > 0,
  });
  if (isLoading) return <LoadingState />;
  if (isError || !orders.length) return (
    <div className="bm-container py-10 text-center">
      Không tìm thấy thông tin xác nhận. <Link className="underline" to="/don-hang">Xem đơn hàng của bạn</Link>
    </div>
  );

  const failed = orders.some(o => o.payment_status === 'failed' || o.order_status === 'cancelled');
  const pending = orders.some(o => o.payment_status === 'unknown');
  const title = failed ? 'Đơn hàng đã hủy' : pending ? 'Đang chờ đối soát thanh toán' : 'Đặt hàng thành công!';
  const StatusIcon = failed || pending ? AlertTriangle : CheckCircle2;
  return (
    <div className="bm-container px-4 py-10 max-w-2xl">
      <div className="bm-card p-6 sm:p-8 text-center space-y-4">
        <StatusIcon className={'mx-auto h-10 w-10 ' + (failed ? 'text-bm-sale' : pending ? 'text-amber-600' : 'text-emerald-600')} />
        <h1 className="text-2xl font-bold text-bm-text">{title}</h1>
        <p className="text-sm text-bm-text-muted">
          {failed ? 'Kiểm tra chi tiết đơn hàng trước khi đặt lại.' :
            pending ? 'Vui lòng theo dõi đơn hàng và chờ xác nhận trước khi thanh toán lại.' :
              `Cảm ơn bạn đã mua sắm tại Băng Market. Hệ thống đã ghi nhận ${orders.length} đơn hàng theo từng gian hàng.`}
        </p>

        {orders.length > 0 && (
          <div className="text-left space-y-2 pt-2">
            {orders.map((o) => (
              <Link
                key={o.id}
                to={`/don-hang/${o.id}`}
                className="block p-3.5 rounded-xl border border-bm-border hover:border-bm-primary bg-bm-bg/60"
              >
                <div className="flex items-center justify-between text-sm">
                  <span className="font-bold text-bm-primary">{o.order_code}</span>
                  <span className="font-bold text-bm-text">{formatVND(o.total_amount)}</span>
                </div>
                <p className="text-xs text-bm-text-muted mt-0.5">
                  Gian hàng: {o.shop_name} • {ORDER_STATUS_LABELS[o.order_status]?.label} • {PAYMENT_STATUS_LABELS[o.payment_status]?.label}
                </p>
              </Link>
            ))}
          </div>
        )}

        <div className="pt-3 flex items-center justify-center gap-3">
          <Link to="/don-hang" className="px-5 py-2.5 rounded-xl text-sm font-semibold bm-btn-primary">
            Xem danh sách đơn hàng
          </Link>
          <Link to="/" className="px-5 py-2.5 rounded-xl text-sm font-medium border border-bm-border bg-white hover:bg-bm-bg">
            Tiếp tục mua sắm
          </Link>
        </div>
      </div>
    </div>
  );
}
