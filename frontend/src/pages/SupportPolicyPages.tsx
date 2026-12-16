import { Component, useState } from 'react';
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
        <div className="bm-card p-6 space-y-5">
          <h1 className="text-2xl font-bold text-bm-text flex items-center gap-2">
            <ShieldCheck className="h-6 w-6 text-bm-primary" />
            Chính sách &amp; Quy trình vận hành Băng Market
          </h1>

          <section className="space-y-1.5 text-sm text-bm-text">
            <h2 className="font-bold text-base text-bm-primary">1. Kiểm duyệt gian hàng, sản phẩm và cập nhật SKU</h2>
            <p className="text-bm-text-muted">
              Mỗi người bán sở hữu một gian hàng riêng. Gian hàng và sản phẩm mới tạo đều phải được Quản trị viên phê duyệt trước khi mở bán công khai. Sản phẩm mang thông số chuyên biệt theo từng loại (Sách, Laptop, Smartphone, Tai nghe, Quần áo, Giày dép…). Khi người bán chỉnh sửa nội dung sản phẩm hoặc thay đổi tên/thuộc tính phân loại SKU, sản phẩm sẽ quay lại trạng thái chờ duyệt để đảm bảo tính chính xác; riêng cập nhật giá bán và điều chỉnh tồn kho được áp dụng trực tiếp kèm sổ lịch sử biến động. Người bán có thể tạm ẩn hoặc mở bán lại sản phẩm đã duyệt; Quản trị viên có quyền tạm ngưng và khôi phục gian hàng khi cần xử lý vi phạm.
            </p>
          </section>

          <section id="hang-thanh-vien" className="space-y-1.5 text-sm text-bm-text">
            <h2 className="font-bold text-base text-bm-primary">2. Hạng khách hàng, phí vận chuyển &amp; Voucher gian hàng</h2>
            <p className="text-bm-text-muted">
              Khách hàng được phân 3 hạng dựa trên lịch sử mua sắm hợp lệ trong 365 ngày: <strong>Khách hàng mới</strong> (chưa có đơn hợp lệ), <strong>Khách hàng thân thiết</strong> (có đơn hợp lệ với chi tiêu ròng dưới 10.000.000₫) và <strong>Khách hàng VIP</strong> (tổng chi tiêu ròng hợp lệ từ 10.000.000₫ trở lên).
            </p>
            <p className="text-bm-text-muted">
              Phí vận chuyển tiêu chuẩn theo từng đơn gian hàng là <strong>20.000₫</strong> khi giao cùng tỉnh/thành phố với gian hàng và <strong>35.000₫</strong> khi giao liên tỉnh. Khách hàng VIP được sàn trợ giá giảm tối đa <strong>20.000₫</strong> phí vận chuyển cho mỗi đơn gian hàng (miễn phí nội tỉnh hoặc chỉ còn 15.000₫ liên tỉnh). Ngoài ra, mỗi gian hàng có thể phát hành mã giảm giá (Voucher) áp dụng theo phần trăm hoặc số tiền cố định trên từng đơn của gian hàng đó.
            </p>
          </section>

          <section id="thanh-toan" className="space-y-1.5 text-sm text-bm-text">
            <h2 className="font-bold text-base text-bm-primary">3. Đặt hàng, giữ tồn kho &amp; thanh toán lại trong 15 phút</h2>
            <p className="text-bm-text-muted">
              Giỏ hàng không giữ tồn kho. Khi đặt hàng, hệ thống kiểm tra giá mới nhất, hiệu lực voucher, tồn khả dụng và tách thành một đơn riêng cho mỗi gian hàng trong cùng một giao dịch. Khách hàng có thể chọn thanh toán khi nhận hàng (COD) hoặc thanh toán trực tuyến. Nếu thanh toán trực tuyến thất bại, đơn giữ tồn kho tối đa <strong>15 phút</strong> để khách hàng thử thanh toán lại; quá 15 phút chưa hoàn tất, đơn tự động hủy và giải phóng toàn bộ tồn kho giữ chỗ cũng như lượt dùng voucher.
            </p>
          </section>

          <section id="tra-hang" className="space-y-1.5 text-sm text-bm-text">
            <h2 className="font-bold text-base text-bm-primary">4. Hủy đơn, giao thất bại &amp; Trả hàng từng phần tuần tự trong 7 ngày</h2>
            <p className="text-bm-text-muted">
              Khách hàng có thể hủy đơn hoặc gian hàng có thể từ chối đơn trước khi bàn giao cho đơn vị vận chuyển. Với đơn giao thất bại, quản trị vận hành có thể sắp xếp giao lại hoặc chuyển hoàn về cho gian hàng; khi kiện chuyển hoàn về tới shop, gian hàng kiểm tra số lượng đạt chuẩn trước khi hệ thống nhập lại tồn kho và hoàn tiền (đối với đơn đã thanh toán trước).
            </p>
            <p className="text-bm-text-muted">
              Trong vòng <strong>7 ngày</strong> kể từ khi giao hàng thành công, khách hàng có thể gửi yêu cầu trả hàng cho từng phần hoặc toàn bộ đơn hàng và được gửi nhiều lượt tuần tự trên phần số lượng còn lại chưa trả (mỗi thời điểm tối đa một yêu cầu đang mở). Sau khi gian hàng nhận lại kiện hàng trả, Quản trị viên kiểm tra số lượng hàng đạt chuẩn và hàng hư hỏng theo từng dòng sản phẩm, chỉ nhập lại kho phần đạt chuẩn đúng một lần và ghi nhận khoản hoàn tiền tương ứng (hỗ trợ thử hoàn lại nếu cổng thanh toán gặp lỗi tạm thời).
            </p>
          </section>

          <section id="quyet-toan" className="space-y-1.5 text-sm text-bm-text">
            <h2 className="font-bold text-base text-bm-primary">5. Quyết toán gian hàng (Payout) — Phí nền tảng 5%</h2>
            <p className="text-bm-text-muted">
              Phí nền tảng là <strong>5% tính trên doanh thu hàng hóa ròng</strong> (sau khi đã trừ voucher của gian hàng và các khoản hoàn trả thành công), không thu phí trên phí vận chuyển. Đơn hàng chỉ đủ điều kiện quyết toán khi: đã giao thành công, đã hoàn tất thu tiền (đơn COD phải đã xác nhận thu hộ), đã qua cửa sổ trả hàng 7 ngày, không còn yêu cầu trả hàng đang mở và không còn khoản hoàn tiền chưa hoàn tất.
            </p>
          </section>

          <section className="space-y-1.5 text-sm text-bm-text">
            <h2 className="font-bold text-base text-bm-primary">6. Quyền riêng tư &amp; Hỗ trợ hai chiều</h2>
            <p className="text-bm-text-muted">
              Văn bản và ảnh tìm kiếm được phân tích trên máy chủ của Băng Market. Giọng nói được chuyển thành chữ bằng Whisper cục bộ hoặc gửi tới Google Gemini nếu dịch vụ này được bật. Người dùng có thể mở phiếu hỗ trợ gắn với từng đơn hàng và trao đổi hai chiều trực tiếp với Quản trị viên trên cùng chuỗi hội thoại.
            </p>
          </section>
        </div>
      </div>
    );
  }
}

function TicketThreadCard({
  ticket: t, orders, highlighted,
}: {
  ticket: SupportTicket; orders: Order[]; highlighted: boolean;
}) {
  const qc = useQueryClient();
  const [replyBody, setReplyBody] = useState('');
  const [replyErr, setReplyErr] = useState<string | null>(null);

  const replyMut = useMutation({
    mutationFn: () => apiRequest<SupportTicket>(`/api/v1/support/tickets/${t.id}/messages`, {
      method: 'POST',
      body: JSON.stringify({ body: replyBody.trim() }),
    }),
    onMutate: () => setReplyErr(null),
    onSuccess: () => {
      setReplyBody('');
      qc.invalidateQueries({ queryKey: ['support', 'tickets'] });
    },
    onError: (e) => setReplyErr(e instanceof ApiError ? e.message : 'Không thể gửi phản hồi.'),
  });

  const messages = t.messages ?? [];
  const orderCode = t.order_code ?? orders.find(o => o.id === t.order_id)?.order_code;

  return (
    <div className={`py-4 text-xs space-y-2.5 break-words ${highlighted ? 'bg-bm-bg-soft/40 -mx-2 px-2 rounded-lg' : ''}`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="font-bold text-sm text-bm-text">#{t.id} — {t.subject}</span>
        <span className="px-2.5 py-0.5 rounded-full bg-bm-bg-soft text-bm-primary font-semibold">
          {ticketStatuses[t.status] ?? t.status}
        </span>
      </div>
      {t.order_id && (
        <Link className="text-bm-primary underline inline-block" to={`/don-hang/${t.order_id}`}>
          Đơn {orderCode ?? `#${t.order_id}`}
        </Link>
      )}

      {messages.length > 0 ? (
        <div className="space-y-2">
          {messages.map(m => {
            const isAdmin = m.is_from_admin ?? (m.sender_role === 'admin');
            return (
              <div
                key={m.id}
                className={`rounded-lg p-2.5 ${isAdmin ? 'bg-emerald-50 text-emerald-950 border border-emerald-200' : 'bg-bm-bg-soft text-bm-text'}`}
              >
                <div className="flex justify-between gap-2 font-semibold mb-1">
                  <span>{isAdmin ? `Quản trị viên${m.sender_name ? ` (${m.sender_name})` : ''}` : 'Bạn'}</span>
                  <span className="font-normal text-bm-text-muted">{formatVnDateTime(m.created_at)}</span>
                </div>
                <p className="whitespace-pre-line">{m.body}</p>
              </div>
            );
          })}
        </div>
      ) : (
        <>
          <p className="text-bm-text-muted whitespace-pre-line">{t.message}</p>
          {t.admin_reply && (
            <p className="whitespace-pre-line p-2.5 rounded-lg bg-emerald-50 text-emerald-900 mt-1">
              <strong>Phản hồi {formatVnDateTime(t.updated_at)}</strong> · {t.admin_reply}
            </p>
          )}
        </>
      )}

      <p className="text-[11px] text-bm-text-muted">Tạo lúc {formatVnDateTime(t.created_at)} · Cập nhật {formatVnDateTime(t.updated_at)}</p>

      <form
        className="flex flex-wrap gap-2 items-start pt-1"
        onSubmit={(e) => {
          e.preventDefault();
          if (replyBody.trim().length >= 2) replyMut.mutate();
        }}
      >
        <input
          type="text"
          minLength={2}
          maxLength={2000}
          aria-label={`Phản hồi phiếu #${t.id}`}
          placeholder={t.status === 'resolved' ? 'Nhắn thêm để mở lại trao đổi…' : 'Nhập phản hồi cho quản trị viên…'}
          value={replyBody}
          onChange={e => setReplyBody(e.target.value)}
          className="flex-1 min-w-[200px] rounded-lg border border-bm-border px-3 py-1.5 bg-white text-xs"
        />
        <button
          type="submit"
          disabled={replyMut.isPending || replyBody.trim().length < 2}
          className="px-3 py-1.5 rounded-lg border border-bm-primary text-bm-primary font-semibold hover:bg-bm-bg-soft disabled:opacity-50"
        >
          {replyMut.isPending ? 'Đang gửi…' : 'Gửi phản hồi'}
        </button>
      </form>
      {replyErr && <p role="alert" className="text-bm-sale">{replyErr}</p>}
    </div>
  );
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
  const focusId = params.get('id') || '';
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
      setMessage, ok, err, tickets, orders, orderId, selectOrder, focusId,
      invalidOrder, loadingOrders, orderError, ticketError,
    },
  };
}

type SupportPageProps = Extract<ReturnType<typeof useSupportPage>, { viewProps: object }>["viewProps"];

export class SupportPage extends Component<SupportPageProps> {
  render() {
    const {
      user, mut, subject, setSubject, category, setCategory, message, setMessage,
      ok, err, tickets, orders, orderId, selectOrder, focusId,
      invalidOrder, loadingOrders, orderError, ticketError,
    } = this.props;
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
                  <option value="order">Đơn hàng &amp; Giao nhận</option>
                  <option value="payment">Thanh toán &amp; Đối soát</option>
                  <option value="return">Trả hàng &amp; Hoàn tiền</option>
                  <option value="account">Tài khoản &amp; Gian hàng</option>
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
              {orderError && <p role="alert" className="text-xs text-bm-sale">Không tải được danh sách đơn hàng.</p>}
              {invalidOrder && !loadingOrders && <p role="alert" className="text-xs text-bm-sale">Hãy chọn đơn khác hoặc bỏ liên kết đơn hàng để gửi phiếu.</p>}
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

        {user && ticketError && <p role="alert" className="text-xs text-bm-sale">Không tải được phiếu hỗ trợ.</p>}
        {user && tickets.length > 0 && (
          <div className="bm-card p-5 space-y-2">
            <h2 className="text-base font-bold text-bm-text">Phiếu hỗ trợ của tôi</h2>
            <div className="divide-y divide-[#edf0f4]">
              {tickets.map((t) => (
                <TicketThreadCard key={t.id} ticket={t} orders={orders} highlighted={focusId === String(t.id)} />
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
