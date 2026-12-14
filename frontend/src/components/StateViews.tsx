import React from 'react';
import { AlertCircle, Inbox, Loader2, ShieldAlert } from 'lucide-react';
import { Link } from 'react-router-dom';

export function LoadingState({ text = 'Đang tải dữ liệu...' }: { text?: string }) {
  return (
    <div role="status" className="bm-card flex flex-col items-center justify-center py-14 px-4 text-center">
      <Loader2 className="h-8 w-8 animate-spin text-bm-primary mb-3" />
      <p className="text-sm text-bm-text-muted font-medium">{text}</p>
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description?: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="bm-card flex flex-col items-center justify-center py-14 px-6 text-center">
      <div className="w-12 h-12 rounded-full bg-bm-bg-soft flex items-center justify-center mb-3">
        <Inbox className="h-6 w-6 text-bm-primary" />
      </div>
      <h3 className="text-base font-semibold text-bm-text">{title}</h3>
      {description && <p className="text-sm text-bm-text-muted mt-1 max-w-md">{description}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function ErrorState({
  message = 'Không thể tải dữ liệu lúc này.',
  onRetry,
}: {
  message?: string;
  onRetry?: () => void;
}) {
  return (
    <div role="alert" className="bm-card flex flex-col items-center justify-center py-12 px-6 text-center border-rose-200 bg-rose-50/40">
      <AlertCircle className="h-8 w-8 text-bm-sale mb-3" />
      <h3 className="text-base font-semibold text-bm-text">Đã xảy ra lỗi</h3>
      <p className="text-sm text-bm-text-muted mt-1 max-w-md">{message}</p>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="mt-4 px-4 py-2 rounded-lg text-sm font-medium bm-btn-primary cursor-pointer"
        >
          Thử lại
        </button>
      )}
    </div>
  );
}

export function ForbiddenPage() {
  return (
    <div className="bm-container px-4 py-16">
      <div className="bm-card max-w-lg mx-auto p-8 text-center">
        <div className="w-14 h-14 rounded-full bg-rose-50 flex items-center justify-center mx-auto mb-4">
          <ShieldAlert className="h-7 w-7 text-bm-sale" />
        </div>
        <h1 className="text-2xl font-bold text-bm-text">403 — Không có quyền truy cập</h1>
        <p className="text-sm text-bm-text-muted mt-2">
          Tài khoản hiện tại không có quyền mở trang này. Vui lòng đăng nhập bằng vai trò phù hợp.
        </p>
        <div className="mt-6 flex items-center justify-center gap-3">
          <Link to="/" className="px-4 py-2 rounded-lg text-sm font-medium bm-btn-primary">
            Về trang chủ
          </Link>
          <Link to="/dang-nhap" className="px-4 py-2 rounded-lg text-sm font-medium border border-bm-border bg-white hover:bg-bm-bg">
            Đổi tài khoản
          </Link>
        </div>
      </div>
    </div>
  );
}

export function NotFoundPage() {
  return (
    <div className="bm-container px-4 py-16">
      <div className="bm-card max-w-lg mx-auto p-8 text-center">
        <p className="text-5xl font-bold text-bm-primary">404</p>
        <h1 className="text-xl font-bold text-bm-text mt-3">Không tìm thấy trang</h1>
        <p className="text-sm text-bm-text-muted mt-2">
          Đường dẫn bạn truy cập không tồn tại hoặc sản phẩm đã ngừng mở bán.
        </p>
        <Link to="/" className="inline-block mt-6 px-5 py-2.5 rounded-lg text-sm font-medium bm-btn-primary">
          Quay lại Băng Market
        </Link>
      </div>
    </div>
  );
}
