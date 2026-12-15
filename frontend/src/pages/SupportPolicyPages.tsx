import { Component } from 'react';
import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { HelpCircle, ShieldCheck } from 'lucide-react';
import { apiRequest, ApiError } from '@/lib/api';
import { useAuth } from '@/hooks/useAuth';
import { formatVnDateTime } from '@/lib/format';
import { Link, useSearchParams } from 'react-router-dom';
import { ticketStatuses } from '@/components/SupportCases';
import type { Order, SupportTicket } from '@/types/api';

export class PolicyPage extends Component {
  render() {
    return (
      <div className="bm-container px-4 py-6 max-w-4xl space-y-5">
        <div className="bm-card p-6 space-y-4">
          <h1 className="text-2xl font-bold text-bm-text flex items-center gap-2">
            <ShieldCheck className="h-6 w-6 text-bm-primary" />
            Chính sách & Quy trình vận hành Băng Market
          </h1>

          <section className="space-y-1.5 text-sm text-bm-text">
            <h2 className="font-bold text-base text-bm-primary">1. Kiểm duyệt gian hàng và sản phẩm</h2>
            <p className="text-bm-text-muted">
              Mỗi người bán sở hữu một gian hàng riêng. Gian hàng và sản phẩm mới tạo đều phải được Quản trị viên phê duyệt trước khi hiển thị công khai. Khi người bán chỉnh sửa nội dung sản phẩm, sản phẩm sẽ tự động quay về trạng thái chờ duyệt để đảm bảo thông tin chính xác.
            </p>
          </section>

          <section id="thanh-toan" className="space-y-1.5 text-sm text-bm-text">
            <h2 className="font-bold text-base text-bm-primary">2. Đặt hàng, giữ tồn và thanh toán</h2>
            <p className="text-bm-text-muted">
              Giỏ hàng không giữ tồn kho. Tại bước thanh toán, hệ thống kiểm tra lại trạng thái mở bán, giá mới nhất và tồn khả dụng trong cùng một giao dịch. Đơn gồm nhiều gian hàng được tách thành một đơn riêng cho mỗi gian hàng; nếu một dòng lỗi, toàn bộ giao dịch được hoàn tác. Bạn thanh toán bằng tiền mặt khi nhận hàng (COD).
            </p>
          </section>

          <section className="space-y-1.5 text-sm text-bm-text">
            <h2 className="font-bold text-base text-bm-primary">3. Hủy đơn và Trả hàng trong 7 ngày</h2>
            <p className="text-bm-text-muted">
              Khách hàng có thể hủy đơn trước khi gian hàng bàn giao cho đơn vị vận chuyển. Sau khi giao hàng thành công, khách hàng có 7 ngày để gửi yêu cầu trả toàn bộ đơn hàng kèm lý do và ảnh minh chứng (trước khi đơn được quyết toán). Sau khi được chấp thuận, khách gửi hàng theo hướng dẫn và cung cấp mã vận đơn. Khi gian hàng xác nhận đã nhận lại hàng, quản trị viên kiểm tra tình trạng hàng trả, ghi nhận khoản hoàn tiền sau khi chuyển tiền cho khách và nhập lại tồn kho đúng một lần nếu hàng đạt điều kiện.
            </p>
          </section>

          <section id="quyet-toan" className="space-y-1.5 text-sm text-bm-text">
            <h2 className="font-bold text-base text-bm-primary">4. Quyết toán gian hàng (Payout)</h2>
            <p className="text-bm-text-muted">
              Phí nền tảng là 5% trên giá trị hàng hóa, phí giao hàng là 0₫. Đơn hàng chỉ đủ điều kiện quyết toán khi: đã giao thành công, đã hoàn tất thu tiền (đối với COD phải đã đối soát thu hộ), đã qua cửa sổ trả hàng 7 ngày và không có yêu cầu hoàn trả/tranh chấp đang mở.
            </p>
          </section>

          <section className="space-y-1.5 text-sm text-bm-text">
            <h2 className="font-bold text-base text-bm-primary">5. Quyền riêng tư khi tìm kiếm</h2>
            <p className="text-bm-text-muted">
              Văn bản và ảnh được phân tích trên máy chủ của Băng Market. Giọng nói được chuyển thành chữ bằng Whisper hoặc gửi tới Google Gemini nếu dịch vụ này được bật. Bạn có thể nhập từ khóa thay cho ghi âm.
            </p>
          </section>
        </div>
      </div>
    );
  }
}

function useSupportPage() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const [subject, setSubject] = useState('');
  const [category, setCategory] = useState('order');
  const [message, setMessage] = useState('');
  const [ok, setOk] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const [params, setParams] = useSearchParams();
  const orderId = params.get('order') || '';
  const selectOrder = (id: string) => {
    const next = new URLSearchParams(params);
    if (id) next.set('order', id);
    else next.delete('order');
    setParams(next, { replace: true });
  };
  const { data: orders = [], isLoading: loadingOrders, isError: orderError } = useQuery({
    queryKey: ['support', 'orders', user?.id],
    queryFn: () => apiRequest<Order[]>('/api/v1/orders'),
    enabled: !!user,
  });
  const invalidOrder = !!orderId && !orders.some(o => String(o.id) === orderId);
  const { data: tickets = [], isError: ticketError } = useQuery({
    queryKey: ['support', 'tickets', user?.id],
    queryFn: () => apiRequest<SupportTicket[]>('/api/v1/support/tickets'),
    enabled: !!user,
  });

  const mut = useMutation({
    mutationFn: () =>
      apiRequest('/api/v1/support/tickets', {
        method: 'POST',
        body: JSON.stringify({ subject: subject.trim(), category, message: message.trim(), order_id: orderId ? Number(orderId) : null }),
      }),
    onMutate: () => { setOk(null); setErr(null); },
    onSuccess: () => {
      selectOrder('');
      qc.invalidateQueries({ queryKey: ['support', 'tickets'] });
      setSubject('');
      setMessage('');
      setOk('Đã gửi yêu cầu hỗ trợ thành công.');
      setErr(null);
    },
    onError: (e) => setErr(e instanceof ApiError ? e.message : 'Không thể gửi phiếu hỗ trợ.'),
  });
  return {
    viewProps: {
      user, mut, subject, setSubject, category, setCategory, message,
      setMessage, ok, err, tickets, orders, orderId, selectOrder, invalidOrder, loadingOrders, orderError, ticketError,
    },
  };
}

type SupportPageProps = Extract<ReturnType<typeof useSupportPage>, { viewProps: object }>["viewProps"];

export class SupportPage extends Component<SupportPageProps> {
  render() {
    const { user, mut, subject, setSubject, category, setCategory, message, setMessage, ok, err, tickets, orders, orderId, selectOrder, invalidOrder, loadingOrders, orderError, ticketError } = this.props;
    return (
      <div className="bm-container px-4 py-6 max-w-4xl space-y-5">
        <div className="bm-card p-6 space-y-4">
          <h1 className="text-xl font-bold text-bm-text flex items-center gap-2">
            <HelpCircle className="h-5 w-5 text-bm-primary" />
            Trung tâm hỗ trợ Băng Market
          </h1>

          {user ? (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (!invalidOrder) mut.mutate();
              }}
              className="space-y-3"
            >
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <input
                  required
                  minLength={3} maxLength={200} aria-label="Tiêu đề yêu cầu"
                  placeholder="Tiêu đề yêu cầu"
                  value={subject}
                  onChange={(e) => setSubject(e.target.value)}
                  className="sm:col-span-2 rounded-lg border border-bm-border px-3 py-2 text-sm"
                />
                <select
                  aria-label="Chủ đề hỗ trợ" value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  className="rounded-lg border border-bm-border px-3 py-2 text-sm bg-white"
                >
                  <option value="order">Đơn hàng & Giao nhận</option>
                  <option value="payment">Thanh toán & Đối soát</option>
                  <option value="return">Trả hàng & Hoàn tiền</option>
                  <option value="account">Tài khoản & Gian hàng</option>
                </select>
              </div>
              <label className="block text-sm">
                Đơn hàng liên quan (không bắt buộc)
                <select value={orderId} onChange={e => selectOrder(e.target.value)}
                  className="block w-full mt-1 rounded-lg border border-bm-border px-3 py-2 text-sm bg-white">
                  <option value="">Không gắn đơn hàng</option>
                  {invalidOrder && <option disabled value={orderId}>{loadingOrders ? 'Đang tải đơn...' : 'Đơn không khả dụng'}</option>}
                  {orders.map(o => <option value={o.id} key={o.id}>{o.order_code} · {o.shop_name} · {formatVnDateTime(o.created_at)}</option>)}
                </select>
              </label>
              {orderError && <p role="alert">Không tải được danh sách đơn hàng.</p>}
              {invalidOrder && !loadingOrders && <p role="alert">Hãy chọn đơn khác hoặc bỏ liên kết đơn hàng để gửi phiếu.</p>}
              <textarea
                minLength={5} maxLength={2000} aria-label="Mô tả vấn đề"
                required
                rows={3}
                placeholder="Mô tả chi tiết vấn đề bạn gặp phải..."
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                className="w-full rounded-lg border border-bm-border px-3 py-2 text-sm"
              />
              {ok && <p className="text-xs text-emerald-700 font-medium">{ok}</p>}
              {err && <p className="text-xs text-bm-sale font-medium">{err}</p>}
              <button type="submit" disabled={mut.isPending || invalidOrder || subject.trim().length < 3 || message.trim().length < 5} className="px-5 py-2 rounded-lg text-sm font-semibold bm-btn-primary cursor-pointer">
                {mut.isPending ? 'Đang gửi...' : 'Gửi phiếu hỗ trợ'}
              </button>
            </form>
          ) : (
            <p className="text-sm text-bm-text-muted">Vui lòng đăng nhập để gửi phiếu hỗ trợ và theo dõi phản hồi từ Quản trị viên.</p>
          )}
        </div>

        {user && ticketError && <p role="alert">Không tải được phiếu hỗ trợ.</p>}
        {user && tickets.length > 0 && (
          <div className="bm-card p-5 space-y-3">
            <h2 className="text-base font-bold text-bm-text">Phiếu hỗ trợ của tôi</h2>
            <div className="divide-y divide-[#edf0f4]">
              {tickets.map((t) => (
                <div key={t.id} className="py-3 text-xs space-y-1 break-words">
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-sm text-bm-text">#{t.id} — {t.subject}</span>
                    <span className="px-2 py-0.5 rounded-full bg-bm-bg-soft text-bm-primary font-semibold">{ticketStatuses[t.status] ?? t.status}</span>
                  </div>
                  {t.order_id && <Link className="text-bm-primary underline" to={`/don-hang/${t.order_id}`}>
                    Đơn {orders.find(o => o.id === t.order_id)?.order_code ?? '#' + t.order_id}
                  </Link>}
                  <p className="text-bm-text-muted whitespace-pre-line">{t.message}</p>
                  {t.admin_reply && (
                    <p className="whitespace-pre-line p-2.5 rounded-lg bg-emerald-50 text-emerald-900 mt-1">
                      <strong>Phản hồi {formatVnDateTime(t.updated_at)}</strong> · {t.admin_reply}
                    </p>
                  )}
                  <p className="text-[11px] text-bm-text-muted">{formatVnDateTime(t.created_at)}</p>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    );
  }
}

export function SupportRoute() {
  const state = useSupportPage();
  if (!state || !("viewProps" in state)) return state;
  return <SupportPage {...state.viewProps} />;
}
