export const IS_LOCAL_DEMO =
  import.meta.env.DEV ||
  import.meta.env.VITE_DEMO_MODE === 'true' ||
  (typeof window !== 'undefined' &&
    (window.location.hostname === '127.0.0.1' || window.location.hostname === 'localhost'));

export function formatVND(amount: number | null | undefined): string {
  if (amount == null || Number.isNaN(amount)) return '0₫';
  return `${Math.round(amount).toLocaleString('vi-VN')}₫`;
}

export function parseUtcMillis(iso: string | null | undefined): number {
  if (!iso) return Number.NaN;
  const normalized = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?$/.test(iso) ? `${iso}Z` : iso;
  return Date.parse(normalized);
}

export function formatVnDateTime(iso: string | null | undefined): string {
  if (!iso) return '—';
  try {
    const ms = parseUtcMillis(iso);
    if (Number.isNaN(ms)) return iso;
    return new Intl.DateTimeFormat('vi-VN', {
      timeZone: 'Asia/Ho_Chi_Minh',
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    }).format(new Date(ms));
  } catch {
    return iso;
  }
}

export function matchesVnDateRange(
  iso: string | null | undefined,
  dateFrom: string,
  dateTo: string,
): boolean {
  if (!dateFrom && !dateTo) return true;
  const ts = parseUtcMillis(iso);
  if (Number.isNaN(ts)) return true;
  if (dateFrom) {
    const startMs = Date.parse(`${dateFrom}T00:00:00+07:00`);
    if (!Number.isNaN(startMs) && ts < startMs) return false;
  }
  if (dateTo) {
    const dayStartMs = Date.parse(`${dateTo}T00:00:00+07:00`);
    if (!Number.isNaN(dayStartMs) && ts >= dayStartMs + 86_400_000) return false;
  }
  return true;
}

export const ORDER_STATUS_LABELS: Record<string, { label: string; cls: string }> = {
  pending_payment: { label: 'Chờ thanh toán / đối soát', cls: 'bg-amber-50 text-amber-800 border-amber-200' },
  placed: { label: 'Đã đặt hàng', cls: 'bg-[#E7F4FC] text-[#087CBF] border-[#BFDFF2]' },
  confirmed: { label: 'Shop đã xác nhận', cls: 'bg-sky-50 text-sky-800 border-sky-200' },
  packing: { label: 'Đang đóng gói', cls: 'bg-indigo-50 text-indigo-800 border-indigo-200' },
  handed_over: { label: 'Đang vận chuyển', cls: 'bg-blue-50 text-blue-800 border-blue-200' },
  delivered: { label: 'Đã giao hàng', cls: 'bg-emerald-50 text-emerald-800 border-emerald-200' },
  delivery_failed: { label: 'Giao hàng thất bại', cls: 'bg-rose-50 text-rose-800 border-rose-200' },
  cancelled: { label: 'Đã hủy', cls: 'bg-slate-100 text-slate-600 border-slate-200' },
  return_requested: { label: 'Yêu cầu trả hàng', cls: 'bg-orange-50 text-orange-800 border-orange-200' },
  returned: { label: 'Đã hoàn trả', cls: 'bg-rose-50 text-rose-800 border-rose-200' },
};

export const PAYMENT_STATUS_LABELS: Record<string, { label: string; cls: string }> = {
  unpaid: { label: 'Chưa thanh toán', cls: 'bg-slate-100 text-slate-700 border-slate-200' },
  pending: { label: 'Đang xử lý', cls: 'bg-amber-50 text-amber-800 border-amber-200' },
  paid: { label: 'Đã thanh toán', cls: 'bg-emerald-50 text-emerald-800 border-emerald-200' },
  failed: { label: 'Thanh toán lỗi', cls: 'bg-rose-50 text-rose-700 border-rose-200' },
  unknown: { label: 'Cần đối soát', cls: 'bg-amber-100 text-amber-900 border-amber-300' },
  partially_refunded: { label: 'Hoàn một phần', cls: 'bg-purple-50 text-purple-800 border-purple-200' },
  refunded: { label: 'Đã hoàn tiền', cls: 'bg-purple-50 text-purple-800 border-purple-200' },
};

export const SHIPMENT_STATUS_LABELS: Record<string, string> = {
  cancelled: 'Đã hủy',
  not_created: 'Chưa tạo vận đơn',
  ready_to_ship: 'Chờ lấy hàng',
  in_transit: 'Đang giao hàng',
  delivered: 'Giao thành công',
  delivery_failed: 'Giao thất bại',
  returning_to_seller: 'Đang chuyển hoàn về shop',
  returned_to_seller: 'Shop đã nhận kiện chuyển hoàn',
};

export const SETTLEMENT_STATUS_LABELS: Record<string, string> = {
  not_eligible: 'Chưa đủ điều kiện',
  pending_window: 'Trong hạn 7 ngày',
  eligible: 'Đủ điều kiện chi trả',
  settled: 'Đã quyết toán',
  blocked: 'Tạm giữ (Tranh chấp/Hoàn)',
};

export const RETURN_STATUS_LABELS: Record<string, string> = {
  requested: 'Chờ xét duyệt',
  seller_responded: 'Shop đã phản hồi',
  authorized: 'Chờ khách gửi hàng',
  shipped: 'Chờ shop nhận hàng',
  received: 'Đã nhận hàng trả',
  approved: 'Đã duyệt kiểm hàng — chờ hoàn tiền',
  refunded: 'Đã hoàn tiền',
  rejected: 'Đã từ chối',
};

export const CUSTOMER_TIER_LABELS: Record<string, { label: string; cls: string }> = {
  new: { label: 'Khách hàng mới', cls: 'bg-slate-100 text-slate-700 border-slate-200' },
  regular: { label: 'Khách hàng thân thiết', cls: 'bg-sky-50 text-sky-800 border-sky-200' },
  vip: { label: 'Khách hàng VIP', cls: 'bg-amber-50 text-amber-800 border-amber-300' },
};

export const PRODUCT_TYPE_LABELS: Record<string, string> = {
  general: 'Sản phẩm phổ thông',
  book: 'Sách',
  electronics: 'Điện tử',
  laptop: 'Laptop',
  mobile: 'Thiết bị di động',
  smartphone: 'Smartphone',
  feature_phone: 'Điện thoại phổ thông',
  headphone: 'Tai nghe',
  clothes: 'Quần áo',
  shoes: 'Giày dép',
};

export function discountPercent(price: number, originalPrice: number | null): number | null {
  if (!originalPrice || originalPrice <= price) return null;
  return Math.round(((originalPrice - price) / originalPrice) * 100);
}
