import { Component } from 'react';
import { catalogImage } from '@/lib/catalogImage';
import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  AlertTriangle,
  CreditCard,
  Info,
  Package,
  RefreshCw,
  RotateCcw,
  Star,
  Store,
  Truck,
  Upload,
  XCircle,
} from 'lucide-react';
import { apiRequest, ApiError, uploadImageFile } from '@/lib/api';
import {
  formatVND,
  formatVnDateTime,
  IS_LOCAL_DEMO,
  ORDER_STATUS_LABELS,
  PAYMENT_STATUS_LABELS,
  SETTLEMENT_STATUS_LABELS,
  SHIPMENT_STATUS_LABELS,
} from '@/lib/format';
import type { Order, ReturnRequest } from '@/types/api';
import { EmptyState, ErrorState, LoadingState } from '@/components/StateViews';

const ORDER_TABS = [
  { id: '', label: 'Tất cả' },
  { id: 'pending_payment', label: 'Chờ thanh toán' },
  { id: 'placed', label: 'Đã đặt' },
  { id: 'confirmed', label: 'Đã xác nhận' },
  { id: 'packing', label: 'Đang đóng gói' },
  { id: 'handed_over', label: 'Đang giao' },
  { id: 'delivered', label: 'Đã giao' },
  { id: 'delivery_failed', label: 'Giao thất bại' },
  { id: 'return_requested', label: 'Trả hàng' },
  { id: 'returned', label: 'Đã hoàn' },
  { id: 'cancelled', label: 'Đã hủy' },
] as const;

function useOrdersListPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const statusFilter = searchParams.get('status') || '';

  const setStatusFilter = (nextStatus: string) => {
    if (!nextStatus) setSearchParams({});
    else setSearchParams({ status: nextStatus });
  };

  const { data: orders = [], isLoading, isError, refetch } = useQuery({
    queryKey: ['orders', statusFilter],
    queryFn: () =>
      apiRequest<Order[]>(
        statusFilter ? `/api/v1/orders?status=${encodeURIComponent(statusFilter)}` : '/api/v1/orders'
      ),
  });
  return {
    viewProps: {
      setStatusFilter,
      statusFilter,
      isLoading,
      isError,
      refetch,
      orders,
    },
  };
}

type OrdersListPageProps = Extract<ReturnType<typeof useOrdersListPage>, { viewProps: object }>['viewProps'];

export class OrdersListPage extends Component<OrdersListPageProps> {
  render() {
    const { setStatusFilter, statusFilter, isLoading, isError, refetch, orders } = this.props;
    return (
      <div className="bm-container px-3 sm:px-4 py-5 space-y-4">
        <div className="space-y-2">
          <h1 className="text-xl font-bold text-bm-text flex items-center gap-2">
            <Package className="h-5 w-5 text-bm-primary" />
            Đơn hàng của tôi
          </h1>
          <div className="portal-tabs" role="tablist" aria-label="Lọc trạng thái đơn hàng">
            {ORDER_TABS.map((t) => (
              <button
                key={t.id || 'all'}
                type="button"
                role="tab"
                aria-selected={statusFilter === t.id}
                aria-pressed={statusFilter === t.id}
                onClick={() => setStatusFilter(t.id)}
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
                    <div className="flex flex-wrap items-center gap-2">
                      <Store className="h-4 w-4 text-bm-primary" />
                      <span className="font-bold text-bm-text">{o.shop_name}</span>
                      <span className="text-bm-text-muted tabular-nums">• {o.order_code}</span>
                    </div>
                    <div className="flex flex-wrap items-center gap-1.5">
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
                        <span className="font-semibold text-bm-text shrink-0 tabular-nums">{formatVND(it.line_total)}</span>
                      </div>
                    ))}
                  </div>
                  <div className="pt-2 border-t border-[#edf0f4] flex flex-wrap items-center justify-between gap-2 text-xs">
                    <div className="text-bm-text-muted space-x-2">
                      <span>Đặt lúc {formatVnDateTime(o.created_at)}</span>
                      {o.can_retry_payment && (
                        <span className="text-amber-700 font-semibold">• Có thể thanh toán lại</span>
                      )}
                    </div>
                    <span className="text-sm font-bold text-bm-sale tabular-nums">Tổng: {formatVND(o.total_amount)}</span>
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
  if (!state || !('viewProps' in state)) return state;
  return <OrdersListPage {...state.viewProps} />;
}

const RETURN_LABEL: Record<string, string> = {
  requested: 'Đang chờ cửa hàng phản hồi',
  seller_responded: 'Cửa hàng đã phản hồi',
  authorized: 'Chờ bạn gửi lại hàng',
  shipped: 'Đã gửi hàng, chờ cửa hàng xác nhận',
  received: 'Cửa hàng đã nhận kiện, đang chờ kiểm tra',
  approved: 'Đã duyệt kiểm hàng (đang xử lý hoàn tiền)',
  refunded: 'Đã hoàn tiền',
  rejected: 'Yêu cầu bị từ chối',
};

const REFUND_STATUS_LABEL: Record<string, string> = {
  pending: 'Đang xử lý hoàn tiền',
  succeeded: 'Đã hoàn tiền',
  completed: 'Đã hoàn tiền',
  failed: 'Hoàn tiền thất bại (đang chờ xử lý lại)',
};

function getNextStepBanner(order: Order): { tone: 'info' | 'warn' | 'ok' | 'err'; text: string } {
  // 1. Cancelled / expired takes top priority (BUG-16)
  if (order.order_status === 'cancelled') {
    if (order.payment_status === 'unknown') {
      return {
        tone: 'warn',
        text: 'Đơn đã hủy. Nếu khoản chuyển tiền được xác nhận, hệ thống sẽ tự động hoàn tiền cho bạn.',
      };
    }
    return {
      tone: 'info',
      text: order.cancel_reason
        ? `Đơn hàng đã hủy (${order.cancel_reason}). Bạn có thể bấm Mua lại để tạo đơn mới.`
        : 'Đơn hàng đã hủy. Bạn có thể bấm Mua lại để tạo đơn mới với các sản phẩm còn mở bán.',
    };
  }
  // 2. Unknown / awaiting reconciliation
  if (order.payment_status === 'unknown') {
    return {
      tone: 'warn',
      text: 'Đang xác minh giao dịch trực tuyến với Admin. Vui lòng không thanh toán lại trong lúc chờ.',
    };
  }
  // 3. Failed payment
  if (order.can_retry_payment) {
    return {
      tone: 'warn',
      text: `Thanh toán trước đó chưa thành công. Bạn có thể bấm "Thanh toán lại" ngay bên dưới (giữ nguyên mã đơn ${order.order_code}${
        order.payment_expires_at ? `, hạn đến ${formatVnDateTime(order.payment_expires_at)}` : ''
      }).`,
    };
  }
  if (order.order_status === 'pending_payment' && order.payment_status === 'failed' && order.retry_block_reason) {
    return { tone: 'err', text: order.retry_block_reason };
  }
  // 4. Failed / pending refund
  if ((order.failed_refund_amount ?? 0) > 0) {
    return {
      tone: 'warn',
      text: `Yêu cầu trả hàng đã được duyệt kiểm hàng. Khoản hoàn ${formatVND(order.failed_refund_amount)} đang chờ Admin xử lý lại; bạn vẫn có thể trả tiếp các sản phẩm còn lại trong hạn 7 ngày.`,
    };
  }
  if (order.order_status === 'delivery_failed' || order.shipment_status === 'returning_to_seller') {
    return {
      tone: 'warn',
      text: 'Đơn hàng giao không thành công và đang chuyển hoàn về gian hàng. Nếu đã thanh toán trước, hệ thống sẽ hoàn tiền sau khi gian hàng nhận lại kiện.',
    };
  }
  if (order.shipment_status === 'returned_to_seller') {
    return {
      tone: 'info',
      text: 'Gian hàng đã nhận lại kiện chuyển hoàn. Bạn có thể mua lại hoặc kiểm tra lịch sử hoàn tiền bên dưới.',
    };
  }
  if (order.order_status === 'placed' || order.order_status === 'confirmed' || order.order_status === 'packing') {
    return { tone: 'info', text: 'Gian hàng đang chuẩn bị đơn hàng để bàn giao cho đơn vị vận chuyển.' };
  }
  if (order.order_status === 'handed_over') {
    return { tone: 'info', text: 'Kiện hàng đang được vận chuyển tới địa chỉ nhận hàng của bạn.' };
  }
  if (order.order_status === 'delivered') {
    return {
      tone: 'ok',
      text: order.can_return
        ? 'Đơn hàng đã giao thành công. Bạn có thể đánh giá sản phẩm hoặc gửi yêu cầu trả hàng (toàn bộ hoặc từng phần) trong vòng 7 ngày.'
        : 'Đơn hàng đã giao thành công. Cảm ơn bạn đã mua sắm tại Băng Market.',
    };
  }
  if (order.order_status === 'return_requested') {
    return { tone: 'warn', text: 'Đang xử lý yêu cầu trả hàng / hoàn tiền. Vui lòng theo dõi hướng dẫn gửi trả bên dưới.' };
  }
  if (order.order_status === 'returned') {
    return { tone: 'ok', text: 'Đơn hàng đã hoàn tất quy trình trả hàng và hoàn tiền.' };
  }
  return { tone: 'info', text: 'Đơn hàng đã hủy. Bạn có thể bấm Mua lại để tạo đơn mới với các sản phẩm còn mở bán.' };
}

function useOrderDetailPage() {
  const { id = '' } = useParams();
  const navigate = useNavigate();
  const qc = useQueryClient();

  const [cancelOpen, setCancelOpen] = useState(false);
  const [cancelReason, setCancelReason] = useState('');
  const [returnOpen, setReturnOpen] = useState(false);
  const [returnReason, setReturnReason] = useState('');
  const [returnImages, setReturnImages] = useState<string[]>([]);
  const [returnQtyByItem, setReturnQtyByItem] = useState<Record<number, number>>({});
  const [uploadingImg, setUploadingImg] = useState(false);
  const [retryOutcome, setRetryOutcome] = useState<'paid' | 'failed' | 'unknown'>('paid');

  const [reviewItem, setReviewItem] = useState<number | null>(null);
  const [editingReviewId, setEditingReviewId] = useState<number | null>(null);
  const [rating, setRating] = useState(5);
  const [comment, setComment] = useState('');
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const { data: order, isLoading, isError, refetch } = useQuery({
    queryKey: ['order', id],
    refetchOnWindowFocus: true,
    queryFn: () => apiRequest<Order>(`/api/v1/orders/${id}`),
  });

  useEffect(() => {
    if (!order) return;
    const defaults: Record<number, number> = {};
    for (const it of order.items) {
      const remaining = it.returnable_qty ?? Math.max(0, it.quantity - (it.returned_qty ?? 0));
      if (remaining > 0) defaults[it.id] = remaining;
    }
    setReturnQtyByItem(defaults);
  }, [order]);

  const invalidateOrderCaches = async () => {
    await Promise.all([
      qc.invalidateQueries({ queryKey: ['order', id] }),
      qc.invalidateQueries({ queryKey: ['orders'] }),
      qc.invalidateQueries({ queryKey: ['checkout-group'] }),
      qc.invalidateQueries({ queryKey: ['cart'] }),
      qc.invalidateQueries({ queryKey: ['products'] }),
      qc.invalidateQueries({ queryKey: ['product'] }),
      qc.invalidateQueries({ queryKey: ['search'] }),
      qc.invalidateQueries({ queryKey: ['shop-vouchers'] }),
      qc.invalidateQueries({ queryKey: ['auth'] }),
    ]);
  };

  const retryPaymentMut = useMutation({
    mutationFn: () =>
      apiRequest<Order>(`/api/v1/orders/${id}/payments/retry`, {
        method: 'POST',
        body: JSON.stringify({ online_outcome: IS_LOCAL_DEMO ? retryOutcome : 'paid' }),
      }),
    onSuccess: async (updated) => {
      qc.setQueryData(['order', id], updated);
      await invalidateOrderCaches();
      setErr(null);
      setMsg(
        updated.payment_status === 'paid'
          ? `Thanh toán lại thành công cho đơn ${updated.order_code}.`
          : updated.payment_status === 'unknown'
          ? 'Giao dịch đang chờ Admin đối soát.'
          : 'Thanh toán lại chưa thành công. Bạn có thể thử lại trong thời hạn.'
      );
    },
    onError: async (e) => {
      setMsg(null);
      setErr(e instanceof ApiError ? e.message : 'Không thể thanh toán lại.');
      await invalidateOrderCaches();
    },
  });

  const repurchaseMut = useMutation({
    mutationFn: () =>
      apiRequest<{ buy: string; warnings: string[] }>(`/api/v1/orders/${id}/repurchase-preview`, {
        method: 'POST',
      }),
    onSuccess: (res) => {
      navigate(`/thanh-toan?buy=${encodeURIComponent(res.buy)}`, {
        state: { repurchaseWarnings: res.warnings },
      });
    },
    onError: (e) => {
      setMsg(null);
      setErr(e instanceof ApiError ? e.message : 'Không thể mua lại đơn hàng này.');
    },
  });

  const shipMut = useMutation({
    mutationFn: ({ returnId, tracking }: { returnId: number; tracking: string }) =>
      apiRequest('/api/v1/returns/' + returnId + '/progress', {
        method: 'POST',
        body: JSON.stringify({ action: 'ship', note: tracking }),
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
    onSuccess: async () => {
      await invalidateOrderCaches();
      setCancelOpen(false);
      setMsg('Đã hủy đơn hàng và giải phóng tồn kho.');
      setErr(null);
    },
    onError: (e) => setErr(e instanceof ApiError ? e.message : 'Không thể hủy đơn.'),
  });

  const returnMut = useMutation({
    mutationFn: () => {
      const items = Object.entries(returnQtyByItem)
        .map(([itemId, q]) => ({ order_item_id: Number(itemId), quantity: Number(q) }))
        .filter((x) => x.quantity > 0);
      return apiRequest(`/api/v1/orders/${id}/return`, {
        method: 'POST',
        body: JSON.stringify({ reason: returnReason, evidence_images: returnImages, items }),
      });
    },
    onSuccess: async () => {
      await invalidateOrderCaches();
      setReturnOpen(false);
      setReturnReason('');
      setReturnImages([]);
      setMsg('Đã gửi yêu cầu trả hàng. Gian hàng và Admin sẽ xem xét.');
      setErr(null);
    },
    onError: (e) => setErr(e instanceof ApiError ? e.message : 'Không thể gửi yêu cầu trả hàng.'),
  });

  const reviewMut = useMutation({
    mutationFn: () =>
      editingReviewId
        ? apiRequest(`/api/v1/reviews/${editingReviewId}`, {
            method: 'PATCH',
            body: JSON.stringify({ rating, comment }),
          })
        : apiRequest('/api/v1/reviews', {
            method: 'POST',
            body: JSON.stringify({ order_item_id: reviewItem, rating, comment }),
          }),
    onSuccess: async () => {
      const wasEditing = editingReviewId !== null;
      await invalidateOrderCaches();
      setReviewItem(null);
      setEditingReviewId(null);
      setComment('');
      setMsg(wasEditing ? 'Đã cập nhật đánh giá sản phẩm.' : 'Cảm ơn bạn đã gửi đánh giá.');
      setErr(null);
    },
    onError: (e) => setErr(e instanceof ApiError ? e.message : 'Không thể lưu đánh giá.'),
  });

  const openNewReview = (orderItemId: number) => {
    setEditingReviewId(null);
    setReviewItem(orderItemId);
    setRating(5);
    setComment('');
  };

  const openEditReview = (it: Order['items'][number]) => {
    if (!it.review_id) return;
    setEditingReviewId(it.review_id);
    setReviewItem(it.id);
    setRating(it.review_rating ?? 5);
    setComment(it.review_comment ?? '');
  };

  const closeReviewEditor = () => {
    setReviewItem(null);
    setEditingReviewId(null);
  };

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
  if (isError || !order) {
    return (
      <div className="bm-container px-4 py-6">
        <ErrorState message="Không tìm thấy đơn hàng hoặc bạn không có quyền xem." onRetry={() => refetch()} />
      </div>
    );
  }

  const st = ORDER_STATUS_LABELS[order.order_status] || { label: order.order_status, cls: 'bg-slate-100' };
  const pt = PAYMENT_STATUS_LABELS[order.payment_status] || { label: order.payment_status, cls: 'bg-slate-100' };
  return {
    viewProps: {
      order,
      st,
      pt,
      msg,
      err,
      id,
      retryOutcome,
      setRetryOutcome,
      retryPaymentMut,
      repurchaseMut,
      shipMut,
      setReviewItem,
      editingReviewId,
      openNewReview,
      openEditReview,
      closeReviewEditor,
      setCancelOpen,
      setReturnOpen,
      cancelOpen,
      cancelReason,
      setCancelReason,
      cancelMut,
      returnOpen,
      returnReason,
      setReturnReason,
      returnQtyByItem,
      setReturnQtyByItem,
      uploadingImg,
      handleEvidenceUpload,
      returnImages,
      returnMut,
      reviewItem,
      setRating,
      rating,
      comment,
      setComment,
      reviewMut,
    },
  };
}

type OrderDetailPageProps = Extract<ReturnType<typeof useOrderDetailPage>, { viewProps: object }>['viewProps'];

export class OrderDetailPage extends Component<OrderDetailPageProps> {
  render() {
    const {
      order,
      st,
      pt,
      msg,
      err,
      retryOutcome,
      setRetryOutcome,
      retryPaymentMut,
      repurchaseMut,
      shipMut,
      setReviewItem,
      editingReviewId,
      openNewReview,
      openEditReview,
      closeReviewEditor,
      setCancelOpen,
      setReturnOpen,
      cancelOpen,
      cancelReason,
      setCancelReason,
      cancelMut,
      returnOpen,
      returnReason,
      setReturnReason,
      returnQtyByItem,
      setReturnQtyByItem,
      uploadingImg,
      handleEvidenceUpload,
      returnImages,
      returnMut,
      reviewItem,
      setRating,
      rating,
      comment,
      setComment,
      reviewMut,
    } = this.props;

    const banner = getNextStepBanner(order);
    const bannerStyle =
      banner.tone === 'ok'
        ? 'bg-emerald-50 border-emerald-200 text-emerald-900'
        : banner.tone === 'warn'
        ? 'bg-amber-50 border-amber-200 text-amber-950'
        : banner.tone === 'err'
        ? 'bg-rose-50 border-rose-200 text-bm-sale'
        : 'bg-bm-bg-soft/60 border-bm-border text-bm-text';

    const returnList: ReturnRequest[] =
      order.return_requests && order.return_requests.length > 0
        ? order.return_requests
        : order.return_request
        ? [order.return_request]
        : [];

    const selectedReturnCount = Object.values(returnQtyByItem).reduce((s, n) => s + (n > 0 ? 1 : 0), 0);
    const canShowRepurchase =
      ['delivered', 'returned', 'cancelled'].includes(order.order_status) && order.payment_status !== 'unknown';
    const fallbackBuyUrl =
      '/thanh-toan?buy=' + order.items.map((i) => `${i.variant_id}:${i.quantity}`).join(',');

    const voucherDiscount = order.voucher_discount ?? 0;
    const baseShipping = order.base_shipping_fee ?? order.shipping_fee;
    const vipShippingDiscount = order.vip_shipping_discount ?? 0;

    return (
      <div className="bm-container px-3 sm:px-4 py-5 max-w-4xl space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <Link to="/don-hang" className="text-xs text-bm-primary hover:underline">← Quay lại danh sách đơn</Link>
            <h1 className="text-xl font-bold text-bm-text mt-1 tabular-nums">Đơn hàng {order.order_code}</h1>
          </div>
          <div className="flex flex-wrap gap-2">
            <span className={`px-3 py-1 rounded-full border text-xs font-semibold ${st.cls}`}>{st.label}</span>
            <span className={`px-3 py-1 rounded-full border text-xs font-semibold ${pt.cls}`}>
              {order.payment_method.toUpperCase()} • {pt.label}
            </span>
          </div>
        </div>

        {/* Next-step banner */}
        <div className={`rounded-xl border p-3.5 text-xs flex items-start gap-2 ${bannerStyle}`}>
          {banner.tone === 'warn' || banner.tone === 'err' ? (
            <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" />
          ) : (
            <Info className="h-4 w-4 shrink-0 mt-0.5 text-bm-primary" />
          )}
          <span>{banner.text}</span>
        </div>

        {msg && <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-3 text-xs text-emerald-800">{msg}</div>}
        {err && <div className="rounded-xl bg-rose-50 border border-rose-200 p-3 text-xs text-bm-sale">{err}</div>}

        {/* Retry payment (keeps same order_code) */}
        {order.can_retry_payment && (
          <div className="bm-card p-4 border-amber-300 bg-amber-50/40 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-sm font-bold text-bm-text">
                <CreditCard className="h-4 w-4 text-bm-primary" />
                <span>Thanh toán lại đơn {order.order_code}</span>
              </div>
              {order.payment_expires_at && (
                <span className="text-xs text-amber-900">Hạn thanh toán: {formatVnDateTime(order.payment_expires_at)}</span>
              )}
            </div>
            {IS_LOCAL_DEMO && (
              <div className="flex flex-wrap gap-2 text-xs">
                {([
                  { id: 'paid', label: 'Paid (Thành công)' },
                  { id: 'failed', label: 'Failed (Thất bại)' },
                  { id: 'unknown', label: 'Unknown (Chờ đối soát)' },
                ] as const).map((o) => (
                  <button
                    key={o.id}
                    type="button"
                    onClick={() => setRetryOutcome(o.id)}
                    className={`px-3 py-1.5 rounded-lg border font-medium cursor-pointer ${
                      retryOutcome === o.id ? 'bg-bm-primary text-white border-bm-primary' : 'bg-white border-bm-border'
                    }`}
                  >
                    {o.label}
                  </button>
                ))}
              </div>
            )}
            <button
              type="button"
              disabled={retryPaymentMut.isPending}
              onClick={() => retryPaymentMut.mutate()}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-semibold bm-btn-primary disabled:opacity-50 cursor-pointer"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              {retryPaymentMut.isPending ? 'Đang xử lý thanh toán...' : 'Thanh toán lại'}
            </button>
          </div>
        )}

        <div className="flex flex-wrap gap-3 items-center text-sm">
          {canShowRepurchase && (
            <Link
              className="bm-btn-primary rounded-lg px-4 py-2 inline-flex items-center gap-1.5 text-xs font-semibold"
              to={fallbackBuyUrl}
              onClick={(e) => {
                e.preventDefault();
                if (!repurchaseMut.isPending) repurchaseMut.mutate();
              }}
            >
              {repurchaseMut.isPending ? 'Đang kiểm tra tồn kho...' : 'Mua lại'}
            </Link>
          )}
          <Link className="text-bm-primary underline underline-offset-4 text-xs font-medium" to={'/ho-tro?order=' + order.id}>
            Yêu cầu hỗ trợ đơn này
          </Link>
        </div>

        {order.cancel_reason && (
          <div className="bm-card p-4 text-sm break-words">
            <p className="font-semibold">Lý do hủy đơn</p>
            <p>{order.cancel_reason}</p>
            {order.cancelled_at && <p className="text-xs text-bm-text-muted mt-1">{formatVnDateTime(order.cancelled_at)}</p>}
          </div>
        )}

        {order.payment_status === 'refunded' && (order.refunded_amount ?? 0) > 0 && (
          <p className="text-sm text-emerald-800 font-medium">
            Đã ghi nhận hoàn {formatVND(order.refunded_amount)}. Xem chi tiết hoàn tiền & lịch sử thanh toán bên dưới.
          </p>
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
            <strong className="text-bm-text">
              {order.payout_eligible ? 'Đủ điều kiện' : order.payout_block_reason || SETTLEMENT_STATUS_LABELS[order.settlement_status]}
            </strong>
          </div>
        </div>

        {/* Address & Shop */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div className="bm-card p-4 text-xs space-y-1">
            <h2 className="font-bold text-bm-text text-sm mb-1.5">Địa chỉ nhận hàng (Snapshot)</h2>
            <p className="font-semibold text-bm-text">{order.shipping_address.recipient_name} • {order.shipping_address.phone}</p>
            <p className="text-bm-text-muted break-words">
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

        {/* Items & Financial Breakdown */}
        <div className="bm-card p-4 space-y-3">
          <h2 className="text-sm font-bold text-bm-text">Sản phẩm trong đơn (Snapshot lúc đặt)</h2>
          <div className="divide-y divide-[#edf0f4]">
            {order.items.map((it) => {
              const returningQty = it.returning_qty ?? 0;
              const approvedQty = it.approved_return_qty ?? 0;
              const returnedQty = it.returned_qty ?? (returningQty + approvedQty);
              const refundedQty = it.refunded_qty ?? 0;
              const returnableQty = it.returnable_qty ?? Math.max(0, it.quantity - returnedQty);
              const eligibleForReview = order.can_review && !it.has_review && (it.quantity - approvedQty) > 0;
              return (
                <div key={it.id} className="py-3 flex flex-wrap items-center justify-between gap-3">
                  <div className="flex items-center gap-3 min-w-0">
                    <img src={catalogImage(it.image_url_snapshot || '')} alt={it.product_name_snapshot} className="w-14 h-14 rounded-lg object-cover border border-bm-border shrink-0" />
                    <div className="text-xs min-w-0">
                      <p className="font-semibold text-bm-text">{it.product_name_snapshot}</p>
                      <p className="text-bm-text-muted">{it.variant_name_snapshot} • SKU: {it.sku_snapshot}</p>
                      <p className="text-bm-text-muted tabular-nums">
                        {formatVND(it.unit_price_snapshot)} × {it.quantity}
                        {(it.allocated_voucher_discount ?? 0) > 0 && (
                          <span className="text-emerald-700"> (Giảm voucher: -{formatVND(it.allocated_voucher_discount)})</span>
                        )}
                      </p>
                      {(returningQty > 0 || approvedQty > 0 || refundedQty > 0) && (
                        <p className="text-amber-800 font-medium mt-0.5 tabular-nums">
                          {returningQty > 0 ? `Đang trả: ${returningQty}` : ''}
                          {approvedQty > 0 ? `${returningQty > 0 ? ' • ' : ''}Đã duyệt trả: ${approvedQty}` : ''}
                          {refundedQty > 0 ? ` • Đã hoàn tiền: ${refundedQty}` : ''}
                          {` • Còn được trả: ${returnableQty}`}
                        </p>
                      )}
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center gap-3">
                    <span className="text-sm font-bold text-bm-text tabular-nums">{formatVND(it.line_total)}</span>
                    {eligibleForReview && (
                      <button
                        type="button"
                        onClick={() => openNewReview(it.id)}
                        className="px-3 py-1.5 rounded-lg text-xs font-semibold border border-bm-primary text-bm-primary hover:bg-bm-bg-soft cursor-pointer"
                      >
                        Đánh giá
                      </button>
                    )}
                    {it.has_review && (
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-xs text-emerald-700 font-medium">
                          Đã đánh giá{it.review_rating ? ` (${it.review_rating}★)` : ''}
                          {it.review_updated_at ? ' · Đã chỉnh sửa' : ''}
                        </span>
                        {it.can_edit_review && it.review_id && (
                          <button
                            type="button"
                            onClick={() => openEditReview(it)}
                            className="px-2.5 py-1 rounded-lg text-xs font-semibold border border-bm-primary text-bm-primary hover:bg-bm-bg-soft cursor-pointer"
                          >
                            Sửa đánh giá
                          </button>
                        )}
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
          <div className="pt-3 border-t border-bm-border flex justify-end text-sm">
            <div className="w-full sm:w-80 space-y-1.5">
              <div className="flex justify-between text-xs text-bm-text-muted">
                <span>Tạm tính</span>
                <span className="tabular-nums text-bm-text">{formatVND(order.subtotal)}</span>
              </div>
              {voucherDiscount > 0 && (
                <div className="flex justify-between text-xs text-emerald-700">
                  <span>Voucher ({order.voucher_code_snapshot || 'KM'})</span>
                  <span className="tabular-nums font-medium">-{formatVND(voucherDiscount)}</span>
                </div>
              )}
              <div className="flex justify-between text-xs text-bm-text-muted">
                <span>Phí giao hàng gốc</span>
                <span className="tabular-nums text-bm-text">{formatVND(baseShipping)}</span>
              </div>
              {vipShippingDiscount > 0 && (
                <div className="flex justify-between text-xs text-emerald-700">
                  <span>Ưu đãi VIP vận chuyển</span>
                  <span className="tabular-nums font-medium">-{formatVND(vipShippingDiscount)}</span>
                </div>
              )}
              <div className="flex justify-between text-xs text-bm-text-muted">
                <span>Phí giao hàng thực trả</span>
                <span className="tabular-nums text-bm-text">{formatVND(order.shipping_fee)}</span>
              </div>
              <div className="flex justify-between font-bold text-base pt-1.5 border-t border-[#edf0f4]">
                <span>Tổng cộng</span>
                <span className="text-bm-sale tabular-nums">{formatVND(order.total_amount)}</span>
              </div>
              {(order.refunded_amount ?? 0) > 0 && (
                <div className="flex justify-between text-xs text-emerald-700 font-medium">
                  <span>Đã hoàn tiền thành công</span>
                  <span className="tabular-nums">{formatVND(order.refunded_amount)}</span>
                </div>
              )}
              {(order.failed_refund_amount ?? 0) > 0 && (
                <div className="flex justify-between text-xs text-amber-800 font-medium">
                  <span>Khoản hoàn chờ xử lý lại</span>
                  <span className="tabular-nums">{formatVND(order.failed_refund_amount)}</span>
                </div>
              )}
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
                <RotateCcw className="h-4 w-4" /> Yêu cầu trả toàn bộ / từng phần (7 ngày)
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
            <h3 className="text-sm font-bold text-bm-text">Yêu cầu trả hàng (chọn sản phẩm & số lượng cần trả)</h3>
            <div className="space-y-2">
              {order.items.map((it) => {
                const remaining = it.returnable_qty ?? Math.max(0, it.quantity - (it.returned_qty ?? 0));
                if (remaining <= 0) return null;
                const chosenQty = returnQtyByItem[it.id] ?? 0;
                const checked = chosenQty > 0;
                return (
                  <div key={it.id} className="flex flex-wrap items-center justify-between gap-2 p-2.5 rounded-lg bg-bm-bg border border-bm-border text-xs">
                    <label className="flex items-center gap-2 cursor-pointer min-w-0 flex-1">
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={(e) =>
                          setReturnQtyByItem((prev) => ({
                            ...prev,
                            [it.id]: e.target.checked ? remaining : 0,
                          }))
                        }
                      />
                      <span className="truncate font-medium text-bm-text">
                        {it.product_name_snapshot} ({it.variant_name_snapshot})
                      </span>
                    </label>
                    <div className="flex items-center gap-2 shrink-0">
                      <span className="text-bm-text-muted tabular-nums">Tối đa {remaining}</span>
                      <input
                        type="number"
                        aria-label={`Số lượng trả ${it.product_name_snapshot}`}
                        min={0}
                        max={remaining}
                        value={chosenQty}
                        onChange={(e) => {
                          const v = Math.max(0, Math.min(remaining, Number(e.target.value) || 0));
                          setReturnQtyByItem((prev) => ({ ...prev, [it.id]: v }));
                        }}
                        className="w-16 rounded border border-bm-border bg-white px-2 py-1 text-xs text-center tabular-nums"
                      />
                    </div>
                  </div>
                );
              })}
            </div>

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
                disabled={selectedReturnCount === 0 || returnReason.trim().length < 5 || returnMut.isPending}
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
            <h3 className="text-sm font-bold text-bm-text">
              {editingReviewId ? 'Chỉnh sửa đánh giá sản phẩm' : 'Đánh giá sản phẩm'}
            </h3>
            <div className="flex items-center gap-1">
              {[1, 2, 3, 4, 5].map((n) => (
                <button key={n} type="button" aria-label={`${n} sao`} onClick={() => setRating(n)} className="p-1 cursor-pointer">
                  <Star className={`h-6 w-6 ${n <= rating ? 'fill-amber-400 text-amber-400' : 'text-slate-300'}`} />
                </button>
              ))}
            </div>
            <textarea
              rows={2}
              maxLength={1500}
              value={comment}
              onChange={(e) => setComment(e.target.value)}
              placeholder="Chia sẻ trải nghiệm thực tế của bạn về sản phẩm..."
              className="w-full rounded-lg border border-bm-border px-3 py-2 text-sm"
            />
            <div className="flex justify-end gap-2">
              <button type="button" onClick={closeReviewEditor} className="px-3 py-1.5 rounded-lg text-xs border border-bm-border cursor-pointer">Đóng</button>
              <button
                type="button"
                disabled={reviewMut.isPending}
                onClick={() => reviewMut.mutate()}
                className="px-4 py-1.5 rounded-lg text-xs font-semibold bm-btn-primary disabled:opacity-50 cursor-pointer"
              >
                {editingReviewId ? 'Lưu chỉnh sửa đánh giá' : 'Gửi đánh giá'}
              </button>
            </div>
          </div>
        )}

        {/* All Return Requests */}
        {returnList.length > 0 && (
          <div className="space-y-3">
            {returnList.map((rr, idx) => (
              <div key={rr.id} className="bm-card p-4 space-y-2.5 text-xs bg-orange-50/40 border-orange-200">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-sm font-bold text-bm-text">
                    Thông tin trả hàng / hoàn tiền {returnList.length > 1 ? `#${idx + 1}` : ''}
                  </h3>
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="px-2.5 py-0.5 rounded-full bg-white border border-orange-200 font-semibold text-orange-900">
                      {RETURN_LABEL[rr.status] || rr.status}
                    </span>
                    {rr.refund_status && (
                      <span className={`px-2.5 py-0.5 rounded-full border font-semibold ${
                        rr.refund_status === 'succeeded'
                          ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
                          : 'bg-rose-50 border-rose-200 text-bm-sale'
                      }`}>
                        {REFUND_STATUS_LABEL[rr.refund_status] || rr.refund_status}
                      </span>
                    )}
                  </div>
                </div>

                {rr.items && rr.items.length > 0 && (
                  <div className="rounded-lg bg-white border border-orange-100 p-2.5 space-y-1.5">
                    <p className="font-semibold text-bm-text">Sản phẩm yêu cầu trả:</p>
                    {rr.items.map((ri) => (
                      <div key={ri.id} className="flex flex-wrap items-center justify-between gap-2 text-xs">
                        <span>
                          {ri.product_name_snapshot} ({ri.variant_name_snapshot}) × <strong className="tabular-nums">{ri.quantity}</strong>
                          {(ri.good_quantity > 0 || ri.damaged_quantity > 0) && (
                            <span className="text-bm-text-muted"> · Nguyên vẹn: {ri.good_quantity}, Hư hỏng: {ri.damaged_quantity}</span>
                          )}
                        </span>
                        {ri.refund_amount > 0 && (
                          <span className="font-semibold text-emerald-700 tabular-nums">Hoàn: {formatVND(ri.refund_amount)}</span>
                        )}
                      </div>
                    ))}
                  </div>
                )}

                {rr.instructions && (
                  <div className="bg-bm-bg-soft p-3 rounded-lg">
                    <strong>Hướng dẫn gửi trả</strong>
                    <p className="whitespace-pre-wrap break-words mt-0.5">{rr.instructions}</p>
                  </div>
                )}
                {rr.tracking && <p className="break-words">Vận đơn gửi trả · {rr.tracking}</p>}
                {rr.received_at && (
                  <p className="text-emerald-800 font-medium">
                    Gian hàng đã xác nhận nhận hàng trả lúc {formatVnDateTime(rr.received_at)}
                  </p>
                )}
                {rr.status === 'authorized' && (
                  <form
                    className="flex items-end flex-wrap gap-2"
                    onSubmit={(e) => {
                      e.preventDefault();
                      const tracking = String(new FormData(e.currentTarget).get('tracking') || '').trim();
                      shipMut.mutate({ returnId: rr.id, tracking });
                    }}
                  >
                    <label className="grow">
                      Đơn vị vận chuyển và mã vận đơn
                      <input
                        required
                        name="tracking"
                        minLength={3}
                        maxLength={140}
                        placeholder="Ví dụ GHN · BM123456"
                        className="mt-1 w-full rounded-lg p-2 border border-bm-border bg-white"
                      />
                    </label>
                    <button disabled={shipMut.isPending} className="rounded-lg px-3.5 py-2 bm-btn-primary font-semibold">
                      Xác nhận đã gửi hàng
                    </button>
                  </form>
                )}

                <p><strong>Lý do khách gửi:</strong> {rr.reason}</p>
                {rr.evidence_images.length > 0 && (
                  <div className="flex gap-2 flex-wrap pt-1">
                    {rr.evidence_images.map((u) => (
                      <img key={u} src={u} alt="Minh chứng trả hàng" className="w-14 h-14 rounded-lg object-cover border border-bm-border" />
                    ))}
                  </div>
                )}
                {rr.seller_response && (
                  <p><strong>Phản hồi gian hàng:</strong> {rr.seller_response}</p>
                )}
                {rr.admin_inspection_note && (
                  <p>
                    <strong>Kết quả xử lý:</strong> {rr.admin_inspection_note}
                    {rr.item_condition === 'good' ? ' · Nguyên vẹn' : rr.item_condition === 'damaged' ? ' · Hư hỏng' : ''}
                  </p>
                )}
                {rr.refunded_at && (
                  <p className="text-emerald-700 font-semibold tabular-nums">
                    Đã ghi nhận hoàn tiền {formatVND(rr.refund_amount)} lúc {formatVnDateTime(rr.refunded_at)}
                  </p>
                )}
              </div>
            ))}
          </div>
        )}

        {/* Refunds */}
        {order.refunds && order.refunds.length > 0 && (
          <div className="bm-card p-4 space-y-2.5 text-xs">
            <h3 className="text-sm font-bold text-bm-text">Thông tin hoàn tiền ({order.refunds.length})</h3>
            <div className="divide-y divide-[#edf0f4]">
              {order.refunds.map((rf) => (
                <div key={rf.id} className="py-2 flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <p className="font-semibold text-bm-text">
                      {REFUND_STATUS_LABEL[rf.status] || rf.status} · <span className="tabular-nums text-emerald-700">{formatVND(rf.amount)}</span>
                    </p>
                    <p className="text-bm-text-muted">
                      Tiền hàng: {formatVND(rf.merchandise_amount)} · Phí vận chuyển: {formatVND(rf.shipping_amount)} · Lý do: {rf.reason}
                    </p>
                    {rf.last_error && <p className="text-bm-sale">Lỗi gần nhất: {rf.last_error}</p>}
                  </div>
                  <span className="text-bm-text-muted">{formatVnDateTime(rf.processed_at || rf.created_at)}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Shipment Summary + Events & Payment Attempts/Events */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div className="bm-card p-4 space-y-3">
            <h3 className="text-sm font-bold text-bm-text flex items-center gap-1.5">
              <Truck className="h-4 w-4 text-bm-primary" />
              Vận chuyển & Lịch sử giao nhận
            </h3>
            {order.shipment && (
              <div className="rounded-lg bg-bm-bg border border-bm-border p-3 text-xs space-y-1">
                <div className="flex justify-between gap-2">
                  <span className="text-bm-text-muted">Đơn vị / Mã vận đơn</span>
                  <span className="font-semibold text-bm-text tabular-nums">
                    {order.shipment.carrier} {order.shipment.tracking_code ? `· ${order.shipment.tracking_code}` : ''}
                  </span>
                </div>
                <div className="flex justify-between gap-2">
                  <span className="text-bm-text-muted">Trạng thái vận đơn</span>
                  <span className="font-semibold text-bm-text">
                    {SHIPMENT_STATUS_LABELS[order.shipment.status] || order.shipment.status}
                  </span>
                </div>
                {order.shipment.delivery_attempts > 0 && (
                  <div className="flex justify-between gap-2">
                    <span className="text-bm-text-muted">Số lần giao</span>
                    <span className="tabular-nums">{order.shipment.delivery_attempts}</span>
                  </div>
                )}
                {order.shipment.return_inspection_note && (
                  <p className="text-bm-text-muted pt-1">Kiểm kiện chuyển hoàn: {order.shipment.return_inspection_note}</p>
                )}
              </div>
            )}
            <ul className="space-y-2 text-xs">
              {order.shipment_events.map((ev) => (
                <li key={ev.id} className="border-l-2 border-bm-primary pl-2.5">
                  <p className="font-medium text-bm-text">
                    {SHIPMENT_STATUS_LABELS[ev.status] ? `[${SHIPMENT_STATUS_LABELS[ev.status]}] ` : ''}
                    {ev.description}
                  </p>
                  <p className="text-bm-text-muted">
                    {ev.tracking_code ? `Mã: ${ev.tracking_code} • ` : ''}
                    {formatVnDateTime(ev.created_at)}
                  </p>
                </li>
              ))}
            </ul>
          </div>

          <div className="bm-card p-4 space-y-3">
            <h3 className="text-sm font-bold text-bm-text flex items-center gap-1.5">
              <CreditCard className="h-4 w-4 text-bm-primary" />
              Lịch sử thanh toán & Đối soát
            </h3>
            {order.payment_attempts && order.payment_attempts.length > 0 && (
              <div className="space-y-1.5">
                <p className="text-xs font-semibold text-bm-text-muted">Các lần thanh toán trực tuyến</p>
                <ul className="space-y-1.5 text-xs">
                  {order.payment_attempts.map((att) => (
                    <li key={att.id} className="rounded-lg bg-bm-bg border border-bm-border px-2.5 py-2 flex items-center justify-between gap-2">
                      <div>
                        <span className="font-semibold text-bm-text tabular-nums">Lần #{att.attempt_number}</span>
                        <span className="text-bm-text-muted"> · {PAYMENT_STATUS_LABELS[att.outcome]?.label || att.outcome}</span>
                        {att.note && <p className="text-[11px] text-bm-text-muted">{att.note}</p>}
                      </div>
                      <span className="font-semibold text-bm-text tabular-nums shrink-0">{formatVND(att.amount)}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
            <ul className="space-y-2 text-xs">
              {order.payment_events.map((ev) => {
                const ok = ev.is_successful ?? ['paid', 'refunded', 'partially_refunded'].includes(ev.status);
                return (
                  <li key={ev.id} className={`border-l-2 pl-2.5 ${ok ? 'border-emerald-500' : 'border-amber-400'}`}>
                    <p className="font-medium text-bm-text tabular-nums">
                      {ev.note || ev.event_type} ({formatVND(ev.amount)})
                      {ok && <span className="ml-1.5 text-[11px] text-emerald-700 font-semibold">· Thành công</span>}
                    </p>
                    <p className="text-bm-text-muted">{PAYMENT_STATUS_LABELS[ev.status]?.label || ev.status} • {formatVnDateTime(ev.created_at)}</p>
                  </li>
                );
              })}
            </ul>
          </div>
        </div>
      </div>
    );
  }
}

export function OrderDetailRoute() {
  const state = useOrderDetailPage();
  if (!state || !('viewProps' in state)) return state;
  return <OrderDetailPage {...state.viewProps} />;
}
