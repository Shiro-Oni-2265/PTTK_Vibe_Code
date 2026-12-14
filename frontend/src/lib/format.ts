export function formatVND(amount: number | null | undefined): string {
  if (amount == null || Number.isNaN(amount)) return '0₫';
  return `${Math.round(amount).toLocaleString('vi-VN')}₫`;
}

export function formatVnDateTime(iso: string | null | undefined): string {
  if (!iso) return '—';
  try {
    // SQLite returns UTC timestamps without their offset.
    const d = new Date(/(Z|[+-]\d{2}:?\d{2})$/i.test(iso) ? iso : iso + 'Z');
    return new Intl.DateTimeFormat('vi-VN', {
      timeZone: 'Asia/Ho_Chi_Minh',
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    }).format(d);
  } catch {
    return iso;
  }
}

export const ORDER_STATUS_LABELS: Record<string, { label: string; cls: string }> = {
  pending_payment: { label: 'Chờ đối soát TT', cls: 'bg-amber-50 text-amber-800 border-amber-200' },
  placed: { label: 'Đã đặt hàng', cls: 'bg-[#E7F4FC] text-[#087CBF] border-[#BFDFF2]' },
  confirmed: { label: 'Shop đã xác nhận', cls: 'bg-sky-50 text-sky-800 border-sky-200' },
  packing: { label: 'Đang đóng gói', cls: 'bg-indigo-50 text-indigo-800 border-indigo-200' },
  handed_over: { label: 'Đang vận chuyển', cls: 'bg-blue-50 text-blue-800 border-blue-200' },
  delivered: { label: 'Đã giao hàng', cls: 'bg-emerald-50 text-emerald-800 border-emerald-200' },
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
  refunded: { label: 'Đã hoàn tiền', cls: 'bg-purple-50 text-purple-800 border-purple-200' },
};

export const SHIPMENT_STATUS_LABELS: Record<string, string> = {
  not_created: 'Chưa tạo vận đơn',
  ready_to_ship: 'Chờ lấy hàng',
  in_transit: 'Đang giao hàng',
  delivered: 'Giao thành công',
  delivery_failed: 'Giao thất bại',
  returned_to_sender: 'Đã hoàn về shop',
};

export const SETTLEMENT_STATUS_LABELS: Record<string, string> = {
  not_eligible: 'Chưa đủ điều kiện',
  pending_window: 'Trong hạn 7 ngày',
  eligible: 'Đủ điều kiện chi trả',
  settled: 'Đã quyết toán',
  blocked: 'Tạm giữ (Tranh chấp/Hoàn)',
};

export function discountPercent(price: number, originalPrice: number | null): number | null {
  if (!originalPrice || originalPrice <= price) return null;
  return Math.round(((originalPrice - price) / originalPrice) * 100);
}
