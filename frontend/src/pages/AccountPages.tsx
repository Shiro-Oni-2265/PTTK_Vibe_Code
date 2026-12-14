import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { MapPin, Pencil, Plus, Trash2, User as UserIcon } from 'lucide-react';
import { apiRequest, ApiError } from '@/lib/api';
import { useAuth } from '@/hooks/useAuth';
import type { Address } from '@/types/api';
import { ErrorState, LoadingState } from '@/components/StateViews';

export function ProfilePage() {
  const { user, refreshUser } = useAuth();
  const [fullName, setFullName] = useState(user?.full_name || '');
  const [phone, setPhone] = useState(user?.phone || '');
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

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
    onError: (e) => setErr(e instanceof ApiError ? e.message : 'Lỗi cập nhật hồ sơ.'),
  });

  if (!user) return null;

  return (
    <div className="bm-container px-4 py-6 max-w-3xl space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="text-xl font-bold text-bm-text flex items-center gap-2">
          <UserIcon className="h-5 w-5 text-bm-primary" />
          Hồ sơ tài khoản
        </h1>
        <div className="flex gap-2 text-xs">
          <Link to="/tai-khoan/dia-chi" className="px-3 py-1.5 rounded-lg border border-bm-border bg-white hover:bg-bm-bg-soft font-medium">
            Sổ địa chỉ
          </Link>
          <Link to="/don-hang" className="px-3 py-1.5 rounded-lg border border-bm-border bg-white hover:bg-bm-bg-soft font-medium">
            Đơn hàng của tôi
          </Link>
        </div>
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          mut.mutate();
        }}
        className="bm-card p-6 space-y-4"
      >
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
            <label className="block text-xs font-semibold text-bm-text mb-1">Họ và tên</label>
            <input value={fullName} onChange={(e) => setFullName(e.target.value)} required className="w-full rounded-lg border border-bm-border px-3 py-2 text-sm" />
          </div>
          <div>
            <label className="block text-xs font-semibold text-bm-text mb-1">Số điện thoại</label>
            <input value={phone} onChange={(e) => setPhone(e.target.value)} className="w-full rounded-lg border border-bm-border px-3 py-2 text-sm" />
          </div>
        </div>
        {msg && <p className="text-xs text-emerald-700 font-medium">{msg}</p>}
        {err && <p className="text-xs text-bm-sale font-medium">{err}</p>}
        <button type="submit" disabled={mut.isPending} className="px-5 py-2 rounded-lg text-sm font-semibold bm-btn-primary cursor-pointer">
          {mut.isPending ? 'Đang lưu...' : 'Lưu thay đổi'}
        </button>
      </form>
    </div>
  );
}

export function AddressesPage() {
  const qc = useQueryClient();
  const [formOpen, setFormOpen] = useState(false);
  const [editing, setEditing] = useState<number | null>(null);
  const [form, setForm] = useState({
    recipient_name: '',
    phone: '',
    province: 'TP. Hồ Chí Minh',
    district: '',
    ward: '',
    street_address: '',
    is_default: true,
  });
  const [err, setErr] = useState<string | null>(null);

  const { data: addresses = [], isLoading, isError, refetch } = useQuery({
    queryKey: ['addresses'],
    queryFn: () => apiRequest<Address[]>('/api/v1/addresses'),
  });

  function openForm(address?: Address) {
    setEditing(address?.id ?? null);
    setErr(null);
    setForm({
      recipient_name: address?.recipient_name ?? '',
      phone: address?.phone ?? '',
      province: address?.province ?? 'TP. Hồ Chí Minh',
      district: address?.district ?? '',
      ward: address?.ward ?? '',
      street_address: address?.street_address ?? '',
      is_default: address?.is_default ?? !addresses.length,
    });
    setFormOpen(true);
    window.scrollTo({ top: 0 });
  }

  const saveMut = useMutation({
    mutationFn: () => apiRequest(editing ? '/api/v1/addresses/' + editing : '/api/v1/addresses',
      { method: editing ? 'PUT' : 'POST', body: JSON.stringify(form) }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['addresses'] });
      setFormOpen(false);
      setEditing(null);
      setErr(null);
    },
    onError: (e) => setErr(e instanceof ApiError ? e.message : 'Không thể lưu địa chỉ.'),
  });

  const delMut = useMutation({
    mutationFn: (id: number) => apiRequest(`/api/v1/addresses/${id}`, { method: 'DELETE' }),
    onSuccess: () => {
      setErr(null);
      return qc.invalidateQueries({ queryKey: ['addresses'] });
    },
    onError: (e) => setErr(e instanceof ApiError ? e.message : 'Không thể xóa địa chỉ.'),
  });

  if (isError) return <ErrorState onRetry={() => refetch()} />;
  if (isLoading) return <div className="bm-container px-4 py-6"><LoadingState /></div>;

  return (
    <div className="bm-container px-4 py-6 max-w-3xl space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-bold text-bm-text flex items-center gap-2">
          <MapPin className="h-5 w-5 text-bm-primary" />
          Sổ địa chỉ giao hàng
        </h1>
        <button
          type="button"
          disabled={formOpen || delMut.isPending} onClick={() => openForm()}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold bm-btn-primary cursor-pointer"
        >
          <Plus className="h-4 w-4" />
          Thêm địa chỉ
        </button>
      </div>

      {formOpen && (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (!saveMut.isPending) saveMut.mutate();
          }}
          className="bm-card p-5 space-y-3"
        >
          <h2 className="font-semibold">{editing ? 'Sửa địa chỉ' : 'Thêm địa chỉ mới'}</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <input required aria-label="Tên người nhận" placeholder="Tên người nhận" value={form.recipient_name} onChange={(e) => setForm({ ...form, recipient_name: e.target.value })} className="rounded-lg border border-bm-border px-3 py-2 text-sm" />
            <input required aria-label="Số điện thoại" placeholder="Số điện thoại" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} className="rounded-lg border border-bm-border px-3 py-2 text-sm" />
            <input required aria-label="Tỉnh / Thành phố" placeholder="Tỉnh / Thành phố" value={form.province} onChange={(e) => setForm({ ...form, province: e.target.value })} className="rounded-lg border border-bm-border px-3 py-2 text-sm" />
            <input required aria-label="Quận / Huyện" placeholder="Quận / Huyện" value={form.district} onChange={(e) => setForm({ ...form, district: e.target.value })} className="rounded-lg border border-bm-border px-3 py-2 text-sm" />
            <input required aria-label="Phường / Xã" placeholder="Phường / Xã" value={form.ward} onChange={(e) => setForm({ ...form, ward: e.target.value })} className="rounded-lg border border-bm-border px-3 py-2 text-sm" />
            <input required aria-label="Số nhà, tên đường" placeholder="Số nhà, tên đường" value={form.street_address} onChange={(e) => setForm({ ...form, street_address: e.target.value })} className="rounded-lg border border-bm-border px-3 py-2 text-sm" />
          </div>
          <label className="flex items-center gap-2 text-xs">
            <input type="checkbox" disabled={!addresses.length || addresses.some(a => a.id === editing && a.is_default)} checked={form.is_default} onChange={(e) => setForm({ ...form, is_default: e.target.checked })} />
            Đặt làm địa chỉ mặc định
          </label>

          <div className="flex justify-end gap-2">
            <button type="button" disabled={saveMut.isPending} onClick={() => setFormOpen(false)} className="px-4 py-2 rounded-lg text-xs border border-bm-border cursor-pointer">Hủy</button>
            <button type="submit" disabled={saveMut.isPending} className="px-4 py-2 rounded-lg text-xs font-semibold bm-btn-primary cursor-pointer">Lưu địa chỉ</button>
          </div>
        </form>
      )}

      {err && <p role="alert" className="text-sm text-bm-sale">{err}</p>}
      {!formOpen && !addresses.length && <p className="text-sm">Thêm địa chỉ nhận hàng để tiếp tục thanh toán.</p>}
      <div className="space-y-3">
        {addresses.map((a) => (
          <div key={a.id} className="bm-card p-4 flex flex-wrap items-start justify-between gap-3">
            <div className="text-sm break-words min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-bold text-bm-text">{a.recipient_name}</span>
                <span className="text-bm-text-muted">| {a.phone}</span>
                {a.is_default && (
                  <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-bm-bg-soft text-bm-primary">Mặc định</span>
                )}
              </div>
              <p className="text-xs text-bm-text-muted mt-1">
                {a.street_address}, {a.ward}, {a.district}, {a.province}
              </p>
            </div>
            <div className="flex gap-1">
            <button type="button" aria-label="Sửa địa chỉ" disabled={formOpen || delMut.isPending}
              onClick={() => openForm(a)} className="p-2 text-bm-primary rounded-lg hover:bg-bm-bg-soft">
              <Pencil className="h-4 w-4" />
            </button>
            <button
              type="button"
              disabled={formOpen || delMut.isPending}
              onClick={() => { if (window.confirm('Xóa địa chỉ ' + a.street_address + '?')) delMut.mutate(a.id); }}
              aria-label="Xóa địa chỉ"
              className="p-2 rounded-lg text-bm-text-muted hover:text-bm-sale hover:bg-rose-50 cursor-pointer"
            >
              <Trash2 className="h-4 w-4" />
            </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
