import { Component } from 'react';
import { useState } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';

import { apiRequest, ApiError } from '@/lib/api';
import { IS_LOCAL_DEMO } from '@/lib/format';
import { useAuth } from '@/hooks/useAuth';
import type { AuthResponse } from '@/types/api';

const loginSchema = z.object({
  email: z.string().email('Email không hợp lệ'),
  password: z.string().min(1, 'Vui lòng nhập mật khẩu'),
});
type LoginForm = z.infer<typeof loginSchema>;

function safeNext(search: string) {
  const next = new URLSearchParams(search).get('next');
  if (next && /^\/(?![\/\\])/.test(next) && new URL(next, location.origin).origin === location.origin) return next;
  return null;
}

function useLoginPage() {
  const { user, setSession } = useAuth();
  const navigate = useNavigate();
  const origin = useLocation();
  const next = safeNext(origin.search);
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm<LoginForm>({ resolver: zodResolver(loginSchema) });

  const onSubmit = async (values: LoginForm) => {
    setServerError(null);
    try {
      const auth = await apiRequest<AuthResponse>('/api/v1/auth/login', {
        method: 'POST',
        body: JSON.stringify(values),
      });
      setSession(auth);
      if (next) navigate(next, { replace: true, state: origin.state });
      else if (auth.user.role === 'admin') navigate('/quan-tri');
      else if (auth.user.role === 'seller') navigate('/kenh-nguoi-ban');
      else navigate('/');
    } catch (err) {
      setServerError(err instanceof ApiError ? err.message : 'Đăng nhập thất bại.');
    }
  };
  return {
    viewProps: {
      user, origin, onSubmit, handleSubmit, register, errors, serverError, isSubmitting,
      setValue,
    },
  };
}

type LoginPageProps = Extract<ReturnType<typeof useLoginPage>, { viewProps: object }>["viewProps"];

export class LoginPage extends Component<LoginPageProps> {
  render() {
    const { user, origin, onSubmit, handleSubmit, register, errors, serverError, isSubmitting, setValue } = this.props;
    return (
      <div className="bm-container px-4 py-10 flex justify-center">
        <div className="w-full max-w-md px-2 sm:px-8 space-y-6">
          <div className="text-center">
            <img src="/ice.svg" alt="" className="mx-auto size-11 mb-4" />
            <h1 className="text-2xl font-semibold tracking-tight text-bm-text">Đăng nhập Băng Market</h1>
            <p className="text-xs text-bm-text-muted mt-1">Mua sắm, theo dõi đơn hàng hoặc quản lý gian hàng</p>
          </div>
          {user && (
            <div className="rounded-xl bg-bm-bg-soft border border-bm-border px-3.5 py-2.5 text-xs text-bm-text flex flex-wrap items-center justify-between gap-2">
              <span>Đang đăng nhập: <strong>{user.full_name}</strong> ({user.role === 'admin' ? 'Quản trị' : user.role === 'seller' ? 'Người bán' : 'Khách hàng'})</span>
              <Link
                to={user.role === 'admin' ? '/quan-tri' : user.role === 'seller' ? '/kenh-nguoi-ban' : '/'}
                className="font-semibold text-bm-primary hover:underline"
              >
                Vào trang chính
              </Link>
            </div>
          )}

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-bm-text mb-1">Email</label>
              <input
                type="email"
                {...register('email')}
                placeholder="ban@example.com"
                className="w-full rounded-xl border border-bm-border px-3.5 py-2.5 text-sm"
              />
              {errors.email && <p className="text-xs text-bm-sale mt-1">{errors.email.message}</p>}
            </div>
            <div>
              <label className="block text-xs font-semibold text-bm-text mb-1">Mật khẩu</label>
              <input
                type="password"
                {...register('password')}
                placeholder="••••••••"
                className="w-full rounded-xl border border-bm-border px-3.5 py-2.5 text-sm"
              />
              {errors.password && <p className="text-xs text-bm-sale mt-1">{errors.password.message}</p>}
            </div>

            {serverError && (
              <div className="rounded-lg bg-rose-50 border border-rose-200 px-3 py-2 text-xs text-bm-sale">
                {serverError}
              </div>
            )}

            <button
              type="submit"
              disabled={isSubmitting}
              className="w-full py-2.5 rounded-xl text-sm font-semibold bm-btn-primary disabled:opacity-60 cursor-pointer"
            >
              {isSubmitting ? 'Đang đăng nhập...' : 'Đăng nhập'}
            </button>
          </form>

          {IS_LOCAL_DEMO && (
          <div className="pt-3 border-t border-[#edf0f4]">
            <p className="text-[11px] font-semibold text-bm-text-muted mb-2">Dùng thử với vai trò</p>
            <div className="grid grid-cols-3 gap-2 text-[11px]">
              <button
                type="button"
                onClick={() => {
                  setValue('email', 'khach1@bangmarket.vn');
                  setValue('password', 'Customer@123');
                }}
                className="py-1.5 px-2 rounded-lg border border-bm-border hover:bg-bm-bg-soft text-bm-text font-medium cursor-pointer"
              >
                Khách hàng
              </button>
              <button
                type="button"
                onClick={() => {
                  setValue('email', 'seller1@bangmarket.vn');
                  setValue('password', 'Seller@123456');
                }}
                className="py-1.5 px-2 rounded-lg border border-bm-border hover:bg-bm-bg-soft text-bm-text font-medium cursor-pointer"
              >
                Người bán
              </button>
              <button
                type="button"
                onClick={() => {
                  setValue('email', 'admin@bangmarket.vn');
                  setValue('password', 'Admin@123456');
                }}
                className="py-1.5 px-2 rounded-lg border border-bm-border hover:bg-bm-bg-soft text-bm-text font-medium cursor-pointer"
              >
                Quản trị
              </button>
            </div>
          </div>
          )}

          <p className="text-center text-xs text-bm-text-muted">
            Chưa có tài khoản?{' '}
            <Link to={'/dang-ky' + origin.search} state={origin.state} replace className="font-semibold text-bm-primary hover:underline">
              Đăng ký ngay
            </Link>
          </p>
        </div>
      </div>
    );
  }
}

export function LoginRoute() {
  const state = useLoginPage();
  if (!state || !("viewProps" in state)) return state;
  return <LoginPage {...state.viewProps} />;
}

const registerSchema = z.object({
  full_name: z.string().min(2, 'Họ tên tối thiểu 2 ký tự'),
  email: z.string().email('Email không hợp lệ'),
  phone: z.string().optional(),
  password: z.string().min(8, 'Mật khẩu tối thiểu 8 ký tự'),
  role: z.enum(['customer', 'seller']),
  shop_name: z.string().optional(),
  shop_city: z.string().optional(),
});
type RegisterForm = z.infer<typeof registerSchema>;

function useRegisterPage() {
  const { setSession } = useAuth();
  const navigate = useNavigate();
  const origin = useLocation();
  const next = safeNext(origin.search);
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    watch,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<RegisterForm>({
    resolver: zodResolver(registerSchema),
    defaultValues: { role: 'customer', shop_city: 'TP. Hồ Chí Minh' },
  });

  const role = watch('role');

  const onSubmit = async (values: RegisterForm) => {
    setServerError(null);
    try {
      const auth = await apiRequest<AuthResponse>('/api/v1/auth/register', {
        method: 'POST',
        body: JSON.stringify(values),
      });
      setSession(auth);
      navigate(auth.user.role === 'seller' ? '/kenh-nguoi-ban' : next ?? '/', { replace: true, state: origin.state });
    } catch (err) {
      setServerError(err instanceof ApiError ? err.message : 'Đăng ký không thành công.');
    }
  };
  return {
    viewProps: {
      origin, onSubmit, handleSubmit, role, register, errors, serverError, isSubmitting,
    },
  };
}

type RegisterPageProps = Extract<ReturnType<typeof useRegisterPage>, { viewProps: object }>["viewProps"];

export class RegisterPage extends Component<RegisterPageProps> {
  render() {
    const { origin, onSubmit, handleSubmit, role, register, errors, serverError, isSubmitting } = this.props;
    return (
      <div className="bm-container px-4 py-10 flex justify-center">
        <div className="w-full max-w-md px-2 sm:px-8 space-y-6">
          <div className="text-center">
            <h1 className="text-2xl font-semibold tracking-tight text-bm-text">Tạo tài khoản Băng Market</h1>
            <p className="text-xs text-bm-text-muted mt-1">Đăng ký làm Khách hàng hoặc Người bán mở gian hàng</p>
          </div>

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-3.5">
            <div>
              <label className="block text-xs font-semibold text-bm-text mb-1">Loại tài khoản</label>
              <div className="grid grid-cols-2 gap-2">
                <label className={`flex items-center justify-center gap-2 py-2 rounded-xl border text-xs font-semibold cursor-pointer ${role === 'customer' ? 'border-bm-primary bg-bm-bg-soft text-bm-primary' : 'border-bm-border'}`}>
                  <input type="radio" value="customer" {...register('role')} className="sr-only" />
                  Khách hàng
                </label>
                <label className={`flex items-center justify-center gap-2 py-2 rounded-xl border text-xs font-semibold cursor-pointer ${role === 'seller' ? 'border-bm-primary bg-bm-bg-soft text-bm-primary' : 'border-bm-border'}`}>
                  <input type="radio" value="seller" {...register('role')} className="sr-only" />
                  Người bán (Mở shop)
                </label>
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-bm-text mb-1">Họ và tên</label>
              <input {...register('full_name')} className="w-full rounded-xl border border-bm-border px-3.5 py-3 text-sm" />
              {errors.full_name && <p className="text-xs text-bm-sale mt-1">{errors.full_name.message}</p>}
            </div>

            <div>
              <label className="block text-xs font-semibold text-bm-text mb-1">Email</label>
              <input type="email" {...register('email')} className="w-full rounded-xl border border-bm-border px-3.5 py-3 text-sm" />
              {errors.email && <p className="text-xs text-bm-sale mt-1">{errors.email.message}</p>}
            </div>

            <div>
              <label className="block text-xs font-semibold text-bm-text mb-1">Số điện thoại</label>
              <input {...register('phone')} className="w-full rounded-xl border border-bm-border px-3.5 py-3 text-sm" />
            </div>

            <div>
              <label className="block text-xs font-semibold text-bm-text mb-1">Mật khẩu (tối thiểu 8 ký tự)</label>
              <input type="password" {...register('password')} className="w-full rounded-xl border border-bm-border px-3.5 py-3 text-sm" />
              {errors.password && <p className="text-xs text-bm-sale mt-1">{errors.password.message}</p>}
            </div>

            {role === 'seller' && (
              <div className="rounded-xl bg-bm-bg border border-bm-border p-3.5 space-y-2.5">
                <p className="text-xs font-bold text-bm-primary">Thông tin gian hàng (cần Admin duyệt trước khi công khai)</p>
                <div>
                  <label className="block text-xs font-medium text-bm-text mb-1">Tên gian hàng</label>
                  <input {...register('shop_name')} placeholder="Ví dụ: Cửa Hàng Tiện Ích Xanh" className="w-full rounded-lg border border-bm-border bg-white px-3 py-3 text-sm" />
                </div>
                <div>
                  <label className="block text-xs font-medium text-bm-text mb-1">Tỉnh / Thành phố</label>
                  <input {...register('shop_city')} className="w-full rounded-lg border border-bm-border bg-white px-3 py-3 text-sm" />
                </div>
              </div>
            )}

            {serverError && (
              <div className="rounded-lg bg-rose-50 border border-rose-200 px-3 py-2 text-xs text-bm-sale">
                {serverError}
              </div>
            )}

            <button
              type="submit"
              disabled={isSubmitting}
              className="w-full py-2.5 rounded-xl text-sm font-semibold bm-btn-primary disabled:opacity-60 cursor-pointer"
            >
              {isSubmitting ? 'Đang tạo tài khoản...' : 'Đăng ký'}
            </button>
          </form>

          <p className="text-center text-xs text-bm-text-muted">
            Đã có tài khoản?{' '}
            <Link to={'/dang-nhap' + origin.search} state={origin.state} replace className="font-semibold text-bm-primary hover:underline">
              Đăng nhập
            </Link>
          </p>
        </div>
      </div>
    );
  }
}

export function RegisterRoute() {
  const state = useRegisterPage();
  if (!state || !("viewProps" in state)) return state;
  return <RegisterPage {...state.viewProps} />;
}
