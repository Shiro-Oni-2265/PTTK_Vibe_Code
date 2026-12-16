import { Component } from 'react';
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Award, KeyRound, MapPin, Plus, Trash2, User as UserIcon } from 'lucide-react';
import { apiRequest, ApiError } from '@/lib/api';
import { useAuth } from '@/hooks/useAuth';
import { CUSTOMER_TIER_LABELS, formatVND } from '@/lib/format';
import type { Address, User } from '@/types/api';
import { LoadingState, ErrorState } from '@/components/StateViews';

function useProfilePage() {
  const { user, refreshUser } = useAuth();
  const { data: fullProfile } = useQuery({
    queryKey: ['auth', 'profile-stats', user?.id],
    queryFn: () => apiRequest<User>('/api/v1/auth/me'),
    enabled: !!user,
  });
  const effectiveUser = fullProfile ?? user;
  const [fullName, setFullName] = useState(user?.full_name || '');
  const [phone, setPhone] = useState(user?.phone || '');
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [pwMsg, setPwMsg] = useState<string | null>(null);
  const [pwErr, setPwErr] = useState<string | null>(null);

  useEffect(() => {
    if (user) {
      setFullName(user.full_name || '');
      setPhone(user.phone || '');
    }
  }, [user]);

  const mut = useMutation({
    mutationFn: () =>
      apiRequest('/api/v1/auth/profile', {
        method: 'PUT',
        body: JSON.stringify({ full_name: fullName, phone: phone || null }),
      }),
    onSuccess: async () => {
      await refreshUser();
      setMsg('Đã cập nhật thông tin tài khoản.');
      setErr(null);
    },
    onError: (e) => {
      setMsg(null);
      setErr(e instanceof ApiError ? e.message : 'Lỗi cập nhật hồ sơ.');
    },
  });

  const pwMut = useMutation({
    mutationFn: () =>
      apiRequest('/api/v1/auth/change-password', {
        method: 'POST',
        body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
      }),
    onSuccess: () => {
      setCurrentPassword('');
      setNewPassword('');
      setConfirmPassword('');
      setPwErr(null);
      setPwMsg('Đã đổi mật khẩu thành công. Các phiên đăng nhập khác đã được thu hồi.');
    },
    onError: (e) => {
      setPwMsg(null);
      setPwErr(e instanceof ApiError ? e.message : 'Không thể đổi mật khẩu lúc này.');
    },
  });

  const handlePasswordSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setPwMsg(null);
    setPwErr(null);
    if (!currentPassword) {
      setPwErr('Vui lòng nhập mật khẩu hiện tại.');
      return;
    }
    if (newPassword.length < 8) {
      setPwErr('Mật khẩu mới phải có ít nhất 8 ký tự.');
      return;
    }
    if (newPassword !== confirmPassword) {
      setPwErr('Mật khẩu xác nhận không khớp.');
      return;
    }
    if (newPassword === currentPassword) {
      setPwErr('Mật khẩu mới phải khác mật khẩu hiện tại.');
      return;
    }
    pwMut.mutate();
  };

  if (!effectiveUser) return null;
  return {
    viewProps: {
      mut,
      user: effectiveUser,
      fullName,
      setFullName,
      phone,
      setPhone,
      msg,
      err,
      currentPassword,
      setCurrentPassword,
      newPassword,
      setNewPassword,
      confirmPassword,
      setConfirmPassword,
      pwMsg,
      pwErr,
      pwMut,
      handlePasswordSubmit,
    },
  };
}

type ProfilePageProps = Extract<ReturnType<typeof useProfilePage>, { viewProps: object }>['viewProps'];

export class ProfilePage extends Component<ProfilePageProps> {
  render() {
    const {
      mut,
      user,
      fullName,
      setFullName,
      phone,
      setPhone,
      msg,
      err,
      currentPassword,
      setCurrentPassword,
      newPassword,
      setNewPassword,
      confirmPassword,
      setConfirmPassword,
      pwMsg,
      pwErr,
      pwMut,
      handlePasswordSubmit,
    } = this.props;

    const tierCode = user.customer_tier || 'new';
    const tierStyle = CUSTOMER_TIER_LABELS[tierCode] || { label: user.customer_tier_label || 'Khách hàng mới', cls: 'bg-slate-100 text-slate-700 border-slate-200' };
    const netSpend = user.net_valid_spend_365d ?? 0;
    const vipThreshold = user.vip_threshold ?? 10_000_000;
    const progressPct = Math.min(100, Math.round((netSpend / Math.max(1, vipThreshold)) * 100));
    const remainingToVip = Math.max(0, vipThreshold - netSpend);

    return (
      <div className="bm-container px-4 py-6 max-w-3xl space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h1 className="text-xl font-bold text-bm-text flex items-center gap-2">
            <UserIcon className="h-5 w-5 text-bm-primary" />
            Hồ sơ tài khoản
          </h1>
          <div className="flex flex-wrap gap-2 text-xs">
            {user.role === 'customer' && (
              <>
                <Link to="/tai-khoan/dia-chi" className="px-3 py-1.5 rounded-lg border border-bm-border bg-white hover:bg-bm-bg-soft font-medium">
                  Sổ địa chỉ
                </Link>
                <Link to="/don-hang" className="px-3 py-1.5 rounded-lg border border-bm-border bg-white hover:bg-bm-bg-soft font-medium">
                  Đơn hàng của tôi
                </Link>
              </>
            )}
            {user.role === 'seller' && (
              <Link to="/kenh-nguoi-ban" className="px-3 py-1.5 rounded-lg border border-bm-primary text-bm-primary bg-bm-bg-soft font-medium">
                Kênh người bán
              </Link>
            )}
            {user.role === 'admin' && (
              <Link to="/quan-tri" className="px-3 py-1.5 rounded-lg border border-bm-primary text-bm-primary bg-bm-bg-soft font-medium">
                Trang quản trị
              </Link>
            )}
          </div>
        </div>

        {user.role === 'seller' && (
          <div className="bm-card p-5 space-y-3">
            <h2 className="text-sm font-bold text-bm-text">Hoạt động gian hàng ({user.shop_name || 'Kênh người bán'})</h2>
            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="rounded-lg bg-bm-bg border border-bm-border p-3">
                <span className="text-bm-text-muted block">Sản phẩm đang mở bán</span>
                <strong className="text-lg text-bm-primary tabular-nums">{user.active_listing_count ?? 0}</strong>
              </div>
              <div className="rounded-lg bg-bm-bg border border-bm-border p-3">
                <span className="text-bm-text-muted block">Đơn chờ gian hàng xử lý</span>
                <strong className="text-lg text-amber-700 tabular-nums">{user.pending_order_count ?? 0}</strong>
              </div>
            </div>
          </div>
        )}

        {user.role === 'admin' && (
          <div className="bm-card p-5 space-y-3">
            <h2 className="text-sm font-bold text-bm-text">Thống kê xử lý quản trị cá nhân</h2>
            <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5 text-xs">
              <div className="rounded-lg bg-bm-bg border border-bm-border p-2.5">
                <span className="text-bm-text-muted block">Shop đã duyệt</span>
                <strong className="text-base text-bm-primary tabular-nums">{user.approved_shop_count ?? 0}</strong>
              </div>
              <div className="rounded-lg bg-bm-bg border border-bm-border p-2.5">
                <span className="text-bm-text-muted block">SP đã duyệt</span>
                <strong className="text-base text-bm-primary tabular-nums">{user.approved_product_count ?? 0}</strong>
              </div>
              <div className="rounded-lg bg-bm-bg border border-bm-border p-2.5">
                <span className="text-bm-text-muted block">Phiếu đã xử lý</span>
                <strong className="text-base text-emerald-700 tabular-nums">{user.resolved_ticket_count ?? 0}</strong>
              </div>
              <div className="rounded-lg bg-bm-bg border border-bm-border p-2.5">
                <span className="text-bm-text-muted block">Hoàn tiền xử lý</span>
                <strong className="text-base text-bm-sale tabular-nums">{user.processed_refund_count ?? 0}</strong>
              </div>
              <div className="rounded-lg bg-bm-bg border border-bm-border p-2.5">
                <span className="text-bm-text-muted block">Lệnh quyết toán</span>
                <strong className="text-base text-emerald-700 tabular-nums">{user.settlement_count ?? 0}</strong>
              </div>
            </div>
          </div>
        )}

        {user.role === 'customer' && (
          <div className="bm-card p-5 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Award className="h-5 w-5 text-bm-primary shrink-0" />
                <div>
                  <h2 className="text-sm font-bold text-bm-text">Hạng thành viên & Ưu đãi vận chuyển</h2>
                  <p className="text-xs text-bm-text-muted">Tính theo tổng chi tiêu hợp lệ trong 365 ngày gần nhất</p>
                </div>
              </div>
              <span className={`px-3 py-1 rounded-full border text-xs font-semibold ${tierStyle.cls}`}>
                {user.customer_tier_label || tierStyle.label}
              </span>
            </div>

            <div className="space-y-1.5">
              <div className="flex flex-wrap justify-between gap-2 text-xs">
                <span className="text-bm-text-muted">Chi tiêu hợp lệ 365 ngày</span>
                <span className="font-semibold text-bm-text tabular-nums">
                  {formatVND(netSpend)} / {formatVND(vipThreshold)}
                </span>
              </div>
              <div className="h-2 rounded-full bg-bm-bg overflow-hidden border border-bm-border">
                <div
                  className="h-full bg-bm-primary transition-[width] duration-300"
                  style={{ width: `${progressPct}%` }}
                />
              </div>
              <p className="text-xs text-bm-text-muted">
                {tierCode === 'vip' || remainingToVip === 0
                  ? 'Bạn đang hưởng quyền lợi VIP: giảm 20.000₫ phí vận chuyển mỗi gian hàng (miễn phí giao cùng tỉnh, liên tỉnh chỉ 15.000₫).'
                  : `Cần thêm ${formatVND(remainingToVip)} chi tiêu hợp lệ trong 365 ngày để đạt hạng VIP (giảm 20.000₫ phí vận chuyển/gian hàng).`}
              </p>
            </div>
          </div>
        )}

        <form
          onSubmit={(e) => {
            e.preventDefault();
            mut.mutate();
          }}
          className="bm-card p-6 space-y-4"
        >
          <h2 className="text-sm font-bold text-bm-text">Thông tin cá nhân</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold text-bm-text-muted mb-1">Email</label>
              <input value={user.email} disabled className="w-full rounded-lg border border-bm-border bg-bm-bg px-3 py-2 text-sm text-bm-text-muted" />
            </div>
            <div>
              <label className="block text-xs font-semibold text-bm-text-muted mb-1">Vai trò</label>
              <input value={user.role.toUpperCase()} disabled className="w-full rounded-lg border border-bm-border bg-bm-bg px-3 py-2 text-sm text-bm-text-muted" />
            </div>
            <div>
              <label htmlFor="profile-fullname" className="block text-xs font-semibold text-bm-text mb-1">Họ và tên</label>
              <input id="profile-fullname" value={fullName} onChange={(e) => setFullName(e.target.value)} required className="w-full rounded-lg border border-bm-border px-3 py-2 text-sm" />
            </div>
            <div>
              <label htmlFor="profile-phone" className="block text-xs font-semibold text-bm-text mb-1">Số điện thoại</label>
              <input id="profile-phone" value={phone} onChange={(e) => setPhone(e.target.value)} className="w-full rounded-lg border border-bm-border px-3 py-2 text-sm" />
            </div>
          </div>
          {msg && <p role="status" className="text-xs text-emerald-700 font-medium">{msg}</p>}
          {err && <p role="alert" className="text-xs text-bm-sale font-medium">{err}</p>}
          <button type="submit" disabled={mut.isPending} className="px-5 py-2 rounded-lg text-sm font-semibold bm-btn-primary cursor-pointer">
            {mut.isPending ? 'Đang lưu...' : 'Lưu thay đổi'}
          </button>
        </form>

        <form onSubmit={handlePasswordSubmit} className="bm-card p-6 space-y-4">
          <h2 className="text-sm font-bold text-bm-text flex items-center gap-2">
            <KeyRound className="h-4 w-4 text-bm-primary" />
            Đổi mật khẩu
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label htmlFor="pw-current" className="block text-xs font-semibold text-bm-text mb-1">Mật khẩu hiện tại</label>
              <input
                id="pw-current"
                type="password"
                required
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                className="w-full rounded-lg border border-bm-border px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label htmlFor="pw-new" className="block text-xs font-semibold text-bm-text mb-1">Mật khẩu mới (tối thiểu 8 ký tự)</label>
              <input
                id="pw-new"
                type="password"
                required
                minLength={8}
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                className="w-full rounded-lg border border-bm-border px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label htmlFor="pw-confirm" className="block text-xs font-semibold text-bm-text mb-1">Xác nhận mật khẩu mới</label>
              <input
                id="pw-confirm"
                type="password"
                required
                minLength={8}
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                className="w-full rounded-lg border border-bm-border px-3 py-2 text-sm"
              />
            </div>
          </div>
          {pwMsg && (
            <div role="status" className="rounded-lg bg-emerald-50 border border-emerald-200 px-3.5 py-2 text-xs text-emerald-800 font-medium">
              {pwMsg}
            </div>
          )}
          {pwErr && (
            <div role="alert" className="rounded-lg bg-rose-50 border border-rose-200 px-3.5 py-2 text-xs text-bm-sale font-medium">
              {pwErr}
            </div>
          )}
          <button type="submit" disabled={pwMut.isPending} className="px-5 py-2 rounded-lg text-sm font-semibold border border-bm-primary text-bm-primary hover:bg-bm-bg-soft disabled:opacity-50 cursor-pointer">
            {pwMut.isPending ? 'Đang cập nhật...' : 'Cập nhật mật khẩu'}
          </button>
        </form>
      </div>
    );
  }
}

export function ProfileRoute() {
  const state = useProfilePage();
  if (!state || !('viewProps' in state)) return state;
  return <ProfilePage {...state.viewProps} />;
}

type AddressFields = Omit<Address, 'id' | 'created_at'>;

function fields(address?: Address): AddressFields {
  return {
    recipient_name: address?.recipient_name ?? '',
    phone: address?.phone ?? '',
    province: address?.province ?? 'TP. Hồ Chí Minh',
    district: address?.district ?? '',
    ward: address?.ward ?? '',
    street_address: address?.street_address ?? '',
    is_default: address?.is_default ?? false,
  };
}

export function useAddressEditor(first: boolean, onSaved?: (id: number) => void) {
  const qc = useQueryClient();
  const [editing, setEditing] = useState<Address | null | undefined>();
  const [form, setForm] = useState(fields());
  const close = () => setEditing(undefined);
  const open = (address?: Address) => {
    saveMut.reset();
    setEditing(address ?? null);
    setForm({ ...fields(address), is_default: first || !!address?.is_default });
  };
  const saveMut = useMutation({
    mutationFn: (values: AddressFields) =>
      apiRequest<Address>(
        editing ? '/api/v1/addresses/' + editing.id : '/api/v1/addresses',
        { method: editing ? 'PUT' : 'POST', body: JSON.stringify(values) }
      ),
    onSuccess: async (saved) => {
      await qc.invalidateQueries({ queryKey: ['addresses'] });
      close();
      onSaved?.(saved.id);
    },
  });
  return {
    open,
    close,
    form,
    setForm,
    saveMut,
    visible: editing !== undefined,
    lockedDefault: first || !!editing?.is_default,
    err: saveMut.error instanceof ApiError ? saveMut.error.message : saveMut.isError ? 'Không thể lưu địa chỉ.' : null,
  };
}

export class AddressEditor extends Component<ReturnType<typeof useAddressEditor>> {
  render() {
    const { form, setForm, close, err, saveMut, lockedDefault } = this.props;
    return (
      <form
        onSubmit={(e) => {
          e.preventDefault();
          saveMut.mutate(form);
        }}
        className="bm-card p-5 space-y-3"
      >
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <input required placeholder="Tên người nhận" minLength={2} maxLength={120} value={form.recipient_name} onChange={(e) => setForm({ ...form, recipient_name: e.target.value })} className="rounded-lg border border-bm-border px-3 py-2 text-sm" />
          <input required placeholder="Số điện thoại" minLength={8} maxLength={20} value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} className="rounded-lg border border-bm-border px-3 py-2 text-sm" />
          <input required placeholder="Tỉnh / Thành phố" minLength={2} maxLength={100} value={form.province} onChange={(e) => setForm({ ...form, province: e.target.value })} className="rounded-lg border border-bm-border px-3 py-2 text-sm" />
          <input required placeholder="Quận / Huyện" minLength={2} maxLength={100} value={form.district} onChange={(e) => setForm({ ...form, district: e.target.value })} className="rounded-lg border border-bm-border px-3 py-2 text-sm" />
          <input required placeholder="Phường / Xã" minLength={1} maxLength={100} value={form.ward} onChange={(e) => setForm({ ...form, ward: e.target.value })} className="rounded-lg border border-bm-border px-3 py-2 text-sm" />
          <input required placeholder="Số nhà, tên đường" minLength={3} maxLength={255} value={form.street_address} onChange={(e) => setForm({ ...form, street_address: e.target.value })} className="rounded-lg border border-bm-border px-3 py-2 text-sm" />
        </div>
        <label className="flex items-center gap-2 text-xs">
          <input type="checkbox" disabled={lockedDefault} checked={form.is_default} onChange={(e) => setForm({ ...form, is_default: e.target.checked })} />
          Đặt làm địa chỉ mặc định
        </label>
        {err && <p className="text-xs text-bm-sale">{err}</p>}
        <div className="flex justify-end gap-2">
          <button type="button" disabled={saveMut.isPending} onClick={close} className="px-4 py-2 rounded-lg text-xs border border-bm-border cursor-pointer">Hủy</button>
          <button type="submit" disabled={saveMut.isPending} className="px-4 py-2 rounded-lg text-xs font-semibold bm-btn-primary cursor-pointer">Lưu địa chỉ</button>
        </div>
      </form>
    );
  }
}

function useAddressesPage() {
  const qc = useQueryClient();
  const { data: addresses = [], isLoading, isError, refetch } = useQuery({
    queryKey: ['addresses'],
    queryFn: () => apiRequest<Address[]>('/api/v1/addresses'),
  });
  const editor = useAddressEditor(!addresses.length);
  const delMut = useMutation({
    mutationFn: (id: number) => apiRequest(`/api/v1/addresses/${id}`, { method: 'DELETE' }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['addresses'] }),
  });
  const setDefaultMut = useMutation({
    mutationFn: (addr: Address) =>
      apiRequest(`/api/v1/addresses/${addr.id}`, {
        method: 'PUT',
        body: JSON.stringify({
          recipient_name: addr.recipient_name,
          phone: addr.phone,
          province: addr.province,
          district: addr.district,
          ward: addr.ward,
          street_address: addr.street_address,
          is_default: true,
        }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['addresses'] }),
  });

  if (isError) return <ErrorState onRetry={() => refetch()} />;
  if (isLoading) return <div className="bm-container px-4 py-6"><LoadingState /></div>;
  return {
    viewProps: {
      editor,
      addresses,
      delMut,
      setDefaultMut,
    },
  };
}

type AddressesPageProps = Extract<ReturnType<typeof useAddressesPage>, { viewProps: object }>['viewProps'];

export class AddressesPage extends Component<AddressesPageProps> {
  render() {
    const { editor, addresses, delMut, setDefaultMut } = this.props;
    return (
      <div className="bm-container px-4 py-6 max-w-3xl space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h1 className="text-xl font-bold text-bm-text flex items-center gap-2">
            <MapPin className="h-5 w-5 text-bm-primary" />
            Sổ địa chỉ giao hàng
          </h1>
          <button
            type="button"
            disabled={editor.saveMut.isPending}
            onClick={() => editor.open()}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold bm-btn-primary cursor-pointer"
          >
            <Plus className="h-4 w-4" />
            Thêm địa chỉ
          </button>
        </div>

        {editor.visible && <AddressEditor {...editor} />}
        {delMut.isError && <p role="alert" className="text-xs text-bm-sale">Không thể xóa địa chỉ.</p>}
        {setDefaultMut.isError && <p role="alert" className="text-xs text-bm-sale">Không thể đặt địa chỉ mặc định.</p>}

        <div className="space-y-3">
          {addresses.map((a) => (
            <div
              key={a.id}
              className={`bm-card p-4 flex items-start justify-between gap-3 ${
                a.is_default ? 'border-bm-primary bg-bm-bg-soft/25' : ''
              }`}
            >
              <div className="text-sm min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-bold text-bm-text">{a.recipient_name}</span>
                  <span className="text-bm-text-muted">| {a.phone}</span>
                  {a.is_default && (
                    <span className="px-2 py-0.5 rounded-full text-[11px] font-semibold bg-bm-primary text-white">Mặc định</span>
                  )}
                </div>
                <p className="text-xs text-bm-text-muted mt-1 break-words">
                  {a.street_address}, {a.ward}, {a.district}, {a.province}
                </p>
                <div className="mt-2 flex flex-wrap items-center gap-3">
                  <button
                    type="button"
                    disabled={editor.saveMut.isPending || delMut.isPending}
                    onClick={() => editor.open(a)}
                    className="text-xs font-semibold text-bm-primary hover:underline cursor-pointer"
                  >
                    Sửa địa chỉ
                  </button>
                  {!a.is_default && (
                    <button
                      type="button"
                      disabled={setDefaultMut.isPending}
                      onClick={() => setDefaultMut.mutate(a)}
                      className="text-xs font-medium text-bm-text-muted hover:text-bm-primary cursor-pointer"
                    >
                      Đặt làm mặc định
                    </button>
                  )}
                </div>
              </div>
              <button
                type="button"
                disabled={editor.visible || delMut.isPending}
                onClick={() => delMut.mutate(a.id)}
                aria-label="Xóa địa chỉ"
                className="p-2 rounded-lg text-bm-text-muted hover:text-bm-sale hover:bg-rose-50 cursor-pointer shrink-0"
              >
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          ))}
        </div>
      </div>
    );
  }
}

export function AddressesRoute() {
  const state = useAddressesPage();
  if (!state || !('viewProps' in state)) return state;
  return <AddressesPage {...state.viewProps} />;
}
