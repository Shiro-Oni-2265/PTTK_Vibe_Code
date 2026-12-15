import { Component } from 'react';
import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { MapPin, Plus, Trash2, User as UserIcon } from 'lucide-react';
import { apiRequest, ApiError } from '@/lib/api';
import { useAuth } from '@/hooks/useAuth';
import type { Address } from '@/types/api';
import { LoadingState, ErrorState } from '@/components/StateViews';

function useProfilePage() {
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
  return {
    viewProps: {
      mut, user, fullName, setFullName, phone, setPhone, msg, err,
    },
  };
}

type ProfilePageProps = Extract<ReturnType<typeof useProfilePage>, { viewProps: object }>["viewProps"];

export class ProfilePage extends Component<ProfilePageProps> {
  render() {
    const { mut, user, fullName, setFullName, phone, setPhone, msg, err } = this.props;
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
}

export function ProfileRoute() {
  const state = useProfilePage();
  if (!state || !("viewProps" in state)) return state;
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
    mutationFn: (values: AddressFields) => apiRequest<Address>(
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
    open, close, form, setForm, saveMut, visible: editing !== undefined,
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

  if (isError) return <ErrorState onRetry={() => refetch()} />;
  if (isLoading) return <div className="bm-container px-4 py-6"><LoadingState /></div>;
  return {
    viewProps: {
      editor, addresses,
      delMut,
    },
  };
}

type AddressesPageProps = Extract<ReturnType<typeof useAddressesPage>, { viewProps: object }>["viewProps"];

export class AddressesPage extends Component<AddressesPageProps> {
  render() {
    const { editor, addresses, delMut } = this.props;
    return (
      <div className="bm-container px-4 py-6 max-w-3xl space-y-4">
        <div className="flex items-center justify-between">
          <h1 className="text-xl font-bold text-bm-text flex items-center gap-2">
            <MapPin className="h-5 w-5 text-bm-primary" />
            Sổ địa chỉ giao hàng
          </h1>
          <button
            type="button"
            disabled={editor.saveMut.isPending} onClick={() => editor.open()}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold bm-btn-primary cursor-pointer"
          >
            <Plus className="h-4 w-4" />
            Thêm địa chỉ
          </button>
        </div>

        {editor.visible && <AddressEditor {...editor} />}
        {delMut.isError && <p role="alert" className="text-bm-sale">Không thể xóa địa chỉ.</p>}

        <div className="space-y-3">
          {addresses.map((a) => (
            <div key={a.id} className="bm-card p-4 flex items-start justify-between gap-3">
              <div className="text-sm">
                <div className="flex items-center gap-2">
                  <span className="font-bold text-bm-text">{a.recipient_name}</span>
                  <span className="text-bm-text-muted">| {a.phone}</span>
                  {a.is_default && (
                    <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-bm-bg-soft text-bm-primary">Mặc định</span>
                  )}
                </div>
                <p className="text-xs text-bm-text-muted mt-1">
                  {a.street_address}, {a.ward}, {a.district}, {a.province}
                </p>
                <button type="button" disabled={editor.saveMut.isPending || delMut.isPending}
                  onClick={() => editor.open(a)} className="mt-2 text-xs font-semibold text-bm-primary hover:underline">
                  Sửa địa chỉ
                </button>
              </div>
              <button
                type="button"
                disabled={editor.visible || delMut.isPending} onClick={() => delMut.mutate(a.id)}
                aria-label="Xóa địa chỉ"
                className="p-2 rounded-lg text-bm-text-muted hover:text-bm-sale hover:bg-rose-50 cursor-pointer"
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
  if (!state || !("viewProps" in state)) return state;
  return <AddressesPage {...state.viewProps} />;
}
