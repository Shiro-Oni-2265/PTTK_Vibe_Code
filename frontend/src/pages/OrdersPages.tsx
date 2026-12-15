import { Component } from 'react';
import { catalogImage } from '@/lib/catalogImage';
import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Package, RotateCcw, Star, Store, Upload, XCircle } from 'lucide-react';
import { apiRequest, ApiError, uploadImageFile } from '@/lib/api';
import {
  formatVND,
  formatVnDateTime,
  ORDER_STATUS_LABELS,
  PAYMENT_STATUS_LABELS,
  SETTLEMENT_STATUS_LABELS,
  SHIPMENT_STATUS_LABELS,
} from '@/lib/format';
import type { Order } from '@/types/api';
import { EmptyState, ErrorState, LoadingState } from '@/components/StateViews';

function useOrdersListPage() {
  const [statusFilter, setStatusFilter] = useState('');

  const { data: orders = [], isLoading, isError, refetch } = useQuery({
    queryKey: ['orders', statusFilter],
    queryFn: () =>
      apiRequest<Order[]>(
        statusFilter ? `/api/v1/orders?status=${encodeURIComponent(statusFilter)}` : '/api/v1/orders'
      ),
  });
  return {
    viewProps: {
      setStatusFilter, statusFilter, isLoading, isError, refetch, orders,
    },
  };
}

type OrdersListPageProps = Extract<ReturnType<typeof useOrdersListPage>, { viewProps: object }>["viewProps"];

export class OrdersListPage extends Component<OrdersListPageProps> {
  render() {
    const { setStatusFilter, statusFilter, isLoading, isError, refetch, orders } = this.props;
    return (
      <div className="bm-container px-3 sm:px-4 py-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h1 className="text-xl font-bold text-bm-text flex items-center gap-2">
            <Package className="h-5 w-5 text-bm-primary" />
            Đơn hàng của tôi
          </h1>
          <div className="flex flex-wrap gap-1.5 text-xs">
            {[
              { id: '', label: 'Tất cả' },
              { id: 'pending_payment', label: 'Chờ thanh toán' },
              { id: 'confirmed', label: 'Đã xác nhận' },
              { id: 'packing', label: 'Đang đóng gói' },
              { id: 'returned', label: 'Đã hoàn' },
              { id: 'placed', label: 'Đã đặt' },
              { id: 'handed_over', label: 'Đang giao' },
              { id: 'delivered', label: 'Đã giao' },
              { id: 'return_requested', label: 'Trả hàng' },
              { id: 'cancelled', label: 'Đã hủy' },
            ].map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => setStatusFilter(t.id)}
                className={`px-3 py-1.5 rounded-lg font-medium cursor-pointer ${
                  statusFilter === t.id ? 'bg-bm-primary text-white' : 'bg-white border border-bm-border text-bm-text'
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>
        </div>

        {isLoading ? (
          <LoadingState text="Đang tải danh sách đơn hàng..." />
        ) : isError ? (
          <ErrorState onRetry={() => refetch()} />
        ) : orders.length === 0 ? (
          <EmptyState
            title="Chưa có đơn hàng nào"
            action={<Link to="/" className="px-4 py-2 rounded-lg text-sm font-semibold bm-btn-primary">Mua sắm ngay</Link>}
          />
        ) : (
          <div className="space-y-3">
            {orders.map((o) => {
              const st = ORDER_STATUS_LABELS[o.order_status] || { label: o.order_status, cls: 'bg-slate-100' };
              const pt = PAYMENT_STATUS_LABELS[o.payment_status] || { label: o.payment_status, cls: 'bg-slate-100' };
              return (
                <Link
                  key={o.id}
                  to={`/don-hang/${o.id}`}
                  className="block bm-card p-4 hover:border-bm-primary/50 transition-colors space-y-3"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 pb-2.5 border-b border-[#edf0f4] text-xs">
                    <div className="flex items-center gap-2">
                      <Store className="h-4 w-4 text-bm-primary" />
                      <span className="font-bold text-bm-text">{o.shop_name}</span>
                      <span className="text-bm-text-muted">• {o.order_code}</span>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <span className={`px-2 py-0.5 rounded-full border text-[11px] font-semibold ${st.cls}`}>{st.label}</span>
                      <span className={`px-2 py-0.5 rounded-full border text-[11px] font-medium ${pt.cls}`}>{pt.label}</span>
                    </div>
                  </div>
                  <div className="space-y-2">
                    {o.items.map((it) => (
                      <div key={it.id} className="flex items-center justify-between gap-3 text-xs">
                        <div className="flex items-center gap-3 min-w-0">
                          <img src={catalogImage(it.image_url_snapshot || '')} alt={it.product_name_snapshot} className="w-12 h-12 rounded-lg object-cover border border-bm-border shrink-0" />
                          <div className="min-w-0">
                            <p className="font-semibold text-bm-text truncate">{it.product_name_snapshot}</p>
                            <p className="text-bm-text-muted">{it.variant_name_snapshot} × {it.quantity}</p>
                          </div>
                        </div>
                        <span className="font-semibold text-bm-text shrink-0">{formatVND(it.line_total)}</span>
                      </div>
                    ))}
                  </div>
                  <div className="pt-2 border-t border-[#edf0f4] flex items-center justify-between text-xs">
                    <span className="text-bm-text-muted">Đặt lúc {formatVnDateTime(o.created_at)}</span>
                    <span className="text-sm font-bold text-bm-sale">Tổng: {formatVND(o.total_amount)}</span>
                  </div>
                </Link>
              );
            })}
          </div>
        )}
      </div>
    );
  }
}

export function OrdersListRoute() {
  const state = useOrdersListPage();
  if (!state || !("viewProps" in state)) return state;
  return <OrdersListPage {...state.viewProps} />;
}

const RETURN_LABEL: Record<string, string> = {
  requested: 'Đang chờ cửa hàng phản hồi',
  seller_responded: 'Cửa hàng đã phản hồi',
  authorized: 'Chờ bạn gửi lại hàng',
  shipped: 'Đã gửi hàng, chờ cửa hàng xác nhận',
  received: 'Cửa hàng đã nhận kiện, đang chờ kiểm tra',
  refunded: 'Đã hoàn tiền',
  rejected: 'Yêu cầu bị từ chối',
};

function useOrderDetailPage() {
  const { id = '' } = useParams();
  const qc = useQueryClient();

  const [cancelOpen, setCancelOpen] = useState(false);
  const [cancelReason, setCancelReason] = useState('');
  const [returnOpen, setReturnOpen] = useState(false);
  const [returnReason, setReturnReason] = useState('');
  const [returnImages, setReturnImages] = useState<string[]>([]);
  const [uploadingImg, setUploadingImg] = useState(false);

  const [reviewItem, setReviewItem] = useState<number | null>(null);
  const [rating, setRating] = useState(5);
  const [comment, setComment] = useState('');
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const { data: order, isLoading, isError, refetch } = useQuery({
    queryKey: ['order', id],
    refetchOnWindowFocus: true,
    queryFn: () => apiRequest<Order>(`/api/v1/orders/${id}`),
  });

  const shipMut = useMutation({
    mutationFn: ({ returnId, tracking }: { returnId: number; tracking: string }) =>
      apiRequest('/api/v1/returns/' + returnId + '/progress', {
        method: 'POST', body: JSON.stringify({ action: 'ship', note: tracking }),
      }),
    onSuccess: async () => {
      setErr(null);
      setMsg('Đã gửi mã vận đơn cho cửa hàng.');
      await qc.invalidateQueries({ queryKey: ['order', id] });
      qc.invalidateQueries({ queryKey: ['orders'] });
    },
    onError: (error: Error) => setErr(error.message),
  });

  const cancelMut = useMutation({
    mutationFn: () =>
      apiRequest(`/api/v1/orders/${id}/cancel`, {
        method: 'POST',
        body: JSON.stringify({ reason: cancelReason }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['order', id] });
      qc.invalidateQueries({ queryKey: ['orders'] });
      setCancelOpen(false);
      setMsg('Đã hủy đơn hàng và giải phóng tồn kho.');
      setErr(null);
    },
    onError: (e) => setErr(e instanceof ApiError ? e.message : 'Không thể hủy đơn.'),
  });

  const returnMut = useMutation({
    mutationFn: () =>
      apiRequest(`/api/v1/orders/${id}/return`, {
        method: 'POST',
        body: JSON.stringify({ reason: returnReason, evidence_images: returnImages }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['order', id] });
      qc.invalidateQueries({ queryKey: ['orders'] });
      setReturnOpen(false);
      setMsg('Đã gửi yêu cầu trả hàng toàn đơn. Gian hàng và Admin sẽ xem xét.');
      setErr(null);
    },
    onError: (e) => setErr(e instanceof ApiError ? e.message : 'Không thể gửi yêu cầu trả hàng.'),
  });

  const reviewMut = useMutation({
    mutationFn: () =>
      apiRequest('/api/v1/reviews', {
        method: 'POST',
        body: JSON.stringify({ order_item_id: reviewItem, rating, comment }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['order', id] });
      setReviewItem(null);
      setComment('');
      setMsg('Cảm ơn bạn đã gửi đánh giá!');
      setErr(null);
    },
    onError: (e) => setErr(e instanceof ApiError ? e.message : 'Không thể gửi đánh giá.'),
  });

  const handleEvidenceUpload = async (file: File | null) => {
    if (!file) return;
    setUploadingImg(true);
    try {
      const url = await uploadImageFile(file, 'returns');
      setReturnImages((prev) => [...prev, url]);
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : 'Lỗi tải ảnh minh chứng.');
    } finally {
      setUploadingImg(false);
    }
  };

  if (isLoading) return <div className="bm-container px-4 py-6"><LoadingState /></div>;
  if (isError || !order) return <div className="bm-container px-4 py-6"><ErrorState message="Không tìm thấy đơn hàng hoặc bạn không có quyền xem." onRetry={() => refetch()} /></div>;

  const st = ORDER_STATUS_LABELS[order.order_status] || { label: order.order_status, cls: 'bg-slate-100' };
  const pt = PAYMENT_STATUS_LABELS[order.payment_status] || { label: order.payment_status, cls: 'bg-slate-100' };
  return {
    viewProps: {
      order, st, pt, msg, err, id, shipMut, setReviewItem, setCancelOpen, setReturnOpen,
      cancelOpen, cancelReason, setCancelReason, cancelMut, returnOpen,
      returnReason, setReturnReason, uploadingImg, handleEvidenceUpload,
      returnImages, returnMut, reviewItem, setRating, rating, comment,
      setComment, reviewMut,
    },
  };
}

type OrderDetailPageProps = Extract<ReturnType<typeof useOrderDetailPage>, { viewProps: object }>["viewProps"];

export class OrderDetailPage extends Component<OrderDetailPageProps> {
  render() {
    const {
      order, st, pt, msg, err, id, shipMut, setReviewItem, setCancelOpen, setReturnOpen,
      cancelOpen, cancelReason, setCancelReason, cancelMut, returnOpen, returnReason,
      setReturnReason, uploadingImg, handleEvidenceUpload, returnImages,
      returnMut, reviewItem, setRating, rating, comment, setComment, reviewMut,
    } = this.props;
    return (
      <div className="bm-container px-3 sm:px-4 py-5 max-w-4xl space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <Link to="/don-hang" className="text-xs text-bm-primary hover:underline">← Quay lại danh sách đơn</Link>
            <h1 className="text-xl font-bold text-bm-text mt-1">Đơn hàng {order.order_code}</h1>
          </div>
          <div className="flex flex-wrap gap-2">
            <span className={`px-3 py-1 rounded-full border text-xs font-semibold ${st.cls}`}>{st.label}</span>
            <span className={`px-3 py-1 rounded-full border text-xs font-semibold ${pt.cls}`}>
              {order.payment_method.toUpperCase()} • {pt.label}
            </span>
          </div>
        </div>

        {msg && <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-3 text-xs text-emerald-800">{msg}</div>}
        {err && <div className="rounded-xl bg-rose-50 border border-rose-200 p-3 text-xs text-bm-sale">{err}</div>}

        <div className="flex flex-wrap gap-3 items-center text-sm">
          {['delivered', 'returned', 'cancelled'].includes(order.order_status) && order.payment_status !== 'unknown' && (
            <Link className="bm-btn-primary rounded-lg px-4 py-2" to={'/thanh-toan?buy=' +
              order.items.map(i => i.variant_id + ':' + i.quantity).join(',')}>
              {order.payment_status === 'failed' ? 'Thử thanh toán lại' : 'Mua lại'}
            </Link>
          )}
          <Link className="text-bm-primary underline underline-offset-4" to={'/ho-tro?order=' + order.id}>
            Yêu cầu hỗ trợ đơn này
          </Link>
        </div>
        {order.cancel_reason && (
          <div className="bm-card p-4 text-sm break-words">
            <p className="font-semibold">Lý do hủy đơn</p>
            <p>{order.cancel_reason}</p>
            {order.cancelled_at && <p className="text-xs text-bm-text-muted">{formatVnDateTime(order.cancelled_at)}</p>}
          </div>
        )}
        {order.payment_status === 'unknown' && (
          <p className="text-sm p-4 bg-amber-50 text-amber-900 rounded-lg">
            {order.order_status === 'cancelled'
              ? 'Đơn đã hủy. Nếu khoản chuyển tiền được xác nhận, hệ thống sẽ hoàn tiền cho bạn.'
              : 'Đang kiểm tra giao dịch. Bạn không cần thanh toán lần nữa.'}
          </p>
        )}
        {order.payment_status === 'refunded' && (
          <p className="text-sm text-emerald-800 font-medium">Đã ghi nhận hoàn {formatVND(order.total_amount)}. Xem lịch sử thanh toán bên dưới.</p>
        )}

        {/* Independent Statuses */}
        <div className="bm-card p-4 grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
          <div>
            <span className="text-bm-text-muted block">Trạng thái đơn</span>
            <strong className="text-bm-text">{st.label}</strong>
          </div>
          <div>
            <span className="text-bm-text-muted block">Thanh toán</span>
            <strong className="text-bm-text">{pt.label}</strong>
          </div>
          <div>
            <span className="text-bm-text-muted block">Vận chuyển</span>
            <strong className="text-bm-text">{SHIPMENT_STATUS_LABELS[order.shipment_status] || order.shipment_status}</strong>
          </div>
          <div>
            <span className="text-bm-text-muted block">Quyết toán</span>
            <strong className="text-bm-text">{order.payout_eligible ? 'Đủ điều kiện' : order.payout_block_reason || SETTLEMENT_STATUS_LABELS[order.settlement_status]}</strong>
          </div>
        </div>

        {/* Address & Shop */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div className="bm-card p-4 text-xs space-y-1">
            <h2 className="font-bold text-bm-text text-sm mb-1.5">Địa chỉ nhận hàng (Snapshot)</h2>
            <p className="font-semibold text-bm-text">{order.shipping_address.recipient_name} • {order.shipping_address.phone}</p>
            <p className="text-bm-text-muted">
              {order.shipping_address.street_address}, {order.shipping_address.ward}, {order.shipping_address.district}, {order.shipping_address.province}
            </p>
          </div>
          <div className="bm-card p-4 text-xs space-y-1">
            <h2 className="font-bold text-bm-text text-sm mb-1.5">Thông tin gian hàng</h2>
            <Link to={`/gian-hang/${order.shop_slug}`} className="font-semibold text-bm-primary hover:underline">{order.shop_name}</Link>
            <p className="text-bm-text-muted">Ngày đặt: {formatVnDateTime(order.created_at)}</p>
            {order.delivered_at && <p className="text-emerald-700">Đã giao: {formatVnDateTime(order.delivered_at)}</p>}
          </div>
        </div>

        {/* Items */}
        <div className="bm-card p-4 space-y-3">
          <h2 className="text-sm font-bold text-bm-text">Sản phẩm trong đơn (Snapshot lúc đặt)</h2>
          <div className="divide-y divide-[#edf0f4]">
            {order.items.map((it) => (
              <div key={it.id} className="py-3 flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-3 min-w-0">
                  <img src={catalogImage(it.image_url_snapshot || '')} alt={it.product_name_snapshot} className="w-14 h-14 rounded-lg object-cover border border-bm-border" />
                  <div className="text-xs">
                    <p className="font-semibold text-bm-text">{it.product_name_snapshot}</p>
                    <p className="text-bm-text-muted">{it.variant_name_snapshot} • SKU: {it.sku_snapshot}</p>
                    <p className="text-bm-text-muted">{formatVND(it.unit_price_snapshot)} × {it.quantity}</p>
                  </div>
                </div>
                <div className="flex items-center gap-3">
                  <span className="text-sm font-bold text-bm-text">{formatVND(it.line_total)}</span>
                  {order.can_review && !it.has_review && (
                    <button
                      type="button"
                      onClick={() => setReviewItem(it.id)}
                      className="px-3 py-1.5 rounded-lg text-xs font-semibold border border-bm-primary text-bm-primary hover:bg-bm-bg-soft cursor-pointer"
                    >
                      Đánh giá
                    </button>
                  )}
                  {it.has_review && <span className="text-xs text-emerald-700 font-medium">Đã đánh giá</span>}
                </div>
              </div>
            ))}
          </div>
          <div className="pt-3 border-t border-bm-border flex justify-end text-sm">
            <div className="w-64 space-y-1">
              <div className="flex justify-between text-xs text-bm-text-muted"><span>Tạm tính</span><span>{formatVND(order.subtotal)}</span></div>
              <div className="flex justify-between text-xs text-bm-text-muted"><span>Phí giao hàng</span><span>{formatVND(order.shipping_fee)}</span></div>
              <div className="flex justify-between font-bold text-base pt-1"><span>Tổng cộng</span><span className="text-bm-sale">{formatVND(order.total_amount)}</span></div>
            </div>
          </div>
        </div>

        {/* Actions: Cancel / Return */}
        {(order.can_cancel || order.can_return) && (
          <div className="flex flex-wrap gap-2">
            {order.can_cancel && (
              <button
                type="button"
                onClick={() => setCancelOpen((v) => !v)}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-xs font-semibold border border-rose-200 text-bm-sale bg-white hover:bg-rose-50 cursor-pointer"
              >
                <XCircle className="h-4 w-4" /> Hủy đơn hàng
              </button>
            )}
            {order.can_return && (
              <button
                type="button"
                onClick={() => setReturnOpen((v) => !v)}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-xs font-semibold border border-bm-primary text-bm-primary bg-white hover:bg-bm-bg-soft cursor-pointer"
              >
                <RotateCcw className="h-4 w-4" /> Yêu cầu trả toàn bộ đơn (7 ngày)
              </button>
            )}
          </div>
        )}

        {cancelOpen && (
          <div className="bm-card p-4 space-y-3 border-rose-200">
            <h3 className="text-sm font-bold text-bm-text">Xác nhận hủy đơn hàng</h3>
            <input
              value={cancelReason}
              onChange={(e) => setCancelReason(e.target.value)}
              placeholder="Nhập lý do hủy đơn (tối thiểu 3 ký tự)..."
              className="w-full rounded-lg border border-bm-border px-3 py-2 text-sm"
            />
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setCancelOpen(false)} className="px-3 py-1.5 rounded-lg text-xs border border-bm-border cursor-pointer">Đóng</button>
              <button
                type="button"
                disabled={cancelReason.trim().length < 3 || cancelMut.isPending}
                onClick={() => cancelMut.mutate()}
                className="px-4 py-1.5 rounded-lg text-xs font-semibold bg-bm-sale text-white disabled:opacity-50 cursor-pointer"
              >
                Xác nhận hủy
              </button>
            </div>
          </div>
        )}

        {returnOpen && (
          <div className="bm-card p-4 space-y-3 border-[#c0d0ee]">
            <h3 className="text-sm font-bold text-bm-text">Yêu cầu trả toàn bộ đơn hàng</h3>
            <textarea
              rows={3}
              value={returnReason}
              onChange={(e) => setReturnReason(e.target.value)}
              placeholder="Mô tả chi tiết lý do trả hàng (lỗi sản phẩm, sai mẫu, hư hỏng...)"
              className="w-full rounded-lg border border-bm-border px-3 py-2 text-sm"
            />
            <div className="space-y-2">
              <label className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-bm-border text-xs font-medium bg-bm-bg cursor-pointer">
                <Upload className="h-3.5 w-3.5 text-bm-primary" />
                {uploadingImg ? 'Đang tải ảnh...' : 'Tải ảnh minh chứng (JPG/PNG/WEBP)'}
                <input
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  className="hidden"
                  onChange={(e) => handleEvidenceUpload(e.target.files?.[0] || null)}
                />
              </label>
              {returnImages.length > 0 && (
                <div className="flex gap-2 flex-wrap">
                  {returnImages.map((u) => (
                    <img key={u} src={u} alt="Minh chứng" className="w-16 h-16 rounded-lg object-cover border border-bm-border" />
                  ))}
                </div>
              )}
            </div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setReturnOpen(false)} className="px-3 py-1.5 rounded-lg text-xs border border-bm-border cursor-pointer">Đóng</button>
              <button
                type="button"
                disabled={returnReason.trim().length < 5 || returnMut.isPending}
                onClick={() => returnMut.mutate()}
                className="px-4 py-1.5 rounded-lg text-xs font-semibold bm-btn-primary disabled:opacity-50 cursor-pointer"
              >
                Gửi yêu cầu trả hàng
              </button>
            </div>
          </div>
        )}

        {reviewItem && (
          <div className="bm-card p-4 space-y-3 border-[#c0d0ee]">
            <h3 className="text-sm font-bold text-bm-text">Đánh giá sản phẩm</h3>
            <div className="flex items-center gap-1">
              {[1, 2, 3, 4, 5].map((n) => (
                <button key={n} type="button" onClick={() => setRating(n)} className="p-1 cursor-pointer">
                  <Star className={`h-6 w-6 ${n <= rating ? 'fill-amber-400 text-amber-400' : 'text-slate-300'}`} />
                </button>
              ))}
            </div>
            <textarea
              rows={2}
              value={comment}
              onChange={(e) => setComment(e.target.value)}
              placeholder="Chia sẻ trải nghiệm thực tế của bạn về sản phẩm..."
              className="w-full rounded-lg border border-bm-border px-3 py-2 text-sm"
            />
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setReviewItem(null)} className="px-3 py-1.5 rounded-lg text-xs border border-bm-border cursor-pointer">Đóng</button>
              <button
                type="button"
                disabled={reviewMut.isPending}
                onClick={() => reviewMut.mutate()}
                className="px-4 py-1.5 rounded-lg text-xs font-semibold bm-btn-primary cursor-pointer"
              >
                Gửi đánh giá
              </button>
            </div>
          </div>
        )}

        {/* Return status detail */}
        {order.return_request && (
          <div className="bm-card p-4 space-y-2 text-xs bg-orange-50/40 border-orange-200">
            <h3 className="text-sm font-bold text-bm-text">Thông tin trả hàng / hoàn tiền</h3>
            <p><strong>Trạng thái:</strong>  {RETURN_LABEL[order.return_request.status] || order.return_request.status}</p>
            {order.return_request.instructions && <div className="bg-bm-bg-soft p-3 rounded-lg">
              <strong>Hướng dẫn gửi trả</strong>
              <p className="whitespace-pre-wrap break-words">{order.return_request.instructions}</p>
            </div>}
            {order.return_request.tracking && <p className="break-words">Vận đơn gửi trả · {order.return_request.tracking}</p>}
            {order.return_request.status === 'authorized' && (
              <form className="flex items-end flex-wrap gap-2" onSubmit={e => {
                e.preventDefault();
                const tracking = String(new FormData(e.currentTarget).get('tracking') || '').trim();
                if (order.return_request) shipMut.mutate({ returnId: order.return_request.id, tracking });
              }}>
                <label className="grow">Đơn vị vận chuyển và mã vận đơn
                  <input required name="tracking" minLength={3} maxLength={140} placeholder="Ví dụ GHN · BM123456"
                    className="mt-1 w-full rounded-lg p-2 border border-bm-border" />
                </label>
                <button disabled={shipMut.isPending} className="rounded-lg p-2 bm-btn-primary">Xác nhận đã gửi hàng</button>
              </form>
            )}
            <p><strong>Lý do khách gửi:</strong> {order.return_request.reason}</p>
            {order.return_request.seller_response && (
              <p><strong>Phản hồi gian hàng:</strong> {order.return_request.seller_response}</p>
            )}
            {order.return_request.admin_inspection_note && (
              <p><strong>Kết quả xử lý:</strong> {order.return_request.admin_inspection_note}{order.return_request.item_condition === 'good' ? ' · Nguyên vẹn' : order.return_request.item_condition === 'damaged' ? ' · Hư hỏng' : ''}</p>
            )}
            {order.return_request.refunded_at && (
              <p className="text-emerald-700 font-semibold">
                Đã ghi nhận hoàn tiền {formatVND(order.return_request.refund_amount)} lúc {formatVnDateTime(order.return_request.refunded_at)}
              </p>
            )}
          </div>
        )}

        {/* Shipment & Payment Events */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div className="bm-card p-4">
            <h3 className="text-sm font-bold text-bm-text mb-2">Lịch sử vận chuyển</h3>
            <ul className="space-y-2 text-xs">
              {order.shipment_events.map((ev) => (
                <li key={ev.id} className="border-l-2 border-bm-primary pl-2.5">
                  <p className="font-medium text-bm-text">{ev.description}</p>
                  <p className="text-bm-text-muted">{formatVnDateTime(ev.created_at)}</p>
                </li>
              ))}
            </ul>
          </div>
          <div className="bm-card p-4">
            <h3 className="text-sm font-bold text-bm-text mb-2">Lịch sử thanh toán</h3>
            <ul className="space-y-2 text-xs">
              {order.payment_events.map((ev) => (
                <li key={ev.id} className="border-l-2 border-emerald-500 pl-2.5">
                  <p className="font-medium text-bm-text">{ev.note || ev.event_type} ({formatVND(ev.amount)})</p>
                  <p className="text-bm-text-muted">{PAYMENT_STATUS_LABELS[ev.status]?.label || ev.status} • {formatVnDateTime(ev.created_at)}</p>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </div>
    );
  }
}

export function OrderDetailRoute() {
  const state = useOrderDetailPage();
  if (!state || !("viewProps" in state)) return state;
  return <OrderDetailPage {...state.viewProps} />;
}
