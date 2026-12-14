import { useEffect, useState, type ReactNode } from 'react';
import { useQuery } from '@tanstack/react-query';
import { apiRequest } from '@/lib/api';
import { ORDER_STATUS_LABELS } from '@/lib/format';
import type { Order } from '@/types/api';
import { EmptyState, ErrorState, LoadingState } from './StateViews';

interface OrdersPage {
  items: Order[];
  total: number;
  total_pages: number;
}

interface Props {
  role: 'admin' | 'seller';
  initialStatus?: string;
  children: (order: Order) => ReactNode;
}

export function PortalOrders({ role, initialStatus = '', children }: Props) {
  const [code, setCode] = useState('');
  const [status, setStatus] = useState(initialStatus);
  const [page, setPage] = useState(1);
  const [input, setInput] = useState('');
  useEffect(() => {
    if (input.trim() === code) return;
    const timer = window.setTimeout(() => {
      setCode(input.trim());
      setPage(1);
    }, 250);
    return () => window.clearTimeout(timer);
  }, [input, code]);

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: [role, 'orders', code, status, page],
    queryFn: ({ signal }) => {
      const params = new URLSearchParams({ code, status, page: String(page) });
      return apiRequest<OrdersPage>('/api/v1/operations/orders?' + params, { signal });
    },
  });
  useEffect(() => {
    if (data && page > data.total_pages) setPage(data.total_pages);
  }, [data, page]);
  function turn(target: number) {
    setPage(target);
    window.scrollTo({ top: 0 });
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-3 items-center text-sm">
        <input type="search" maxLength={40} aria-label="Tìm mã đơn hàng" placeholder="Tìm mã đơn hàng"
          className="min-w-0 flex-1 border border-bm-border rounded-lg p-3"
          value={input} onChange={e => setInput(e.target.value)} />
        <select value={status} aria-label="Lọc đơn hàng" className="rounded-lg p-3 border border-bm-border"
          onChange={e => { setStatus(e.target.value); setPage(1); }}>
          <option value="">Tất cả trạng thái</option>
          {role === 'admin' && <option value="unknown">Cần đối soát</option>}
          {role === 'admin' && <option value="cod_due">Chờ thu COD</option>}
          {Object.entries(ORDER_STATUS_LABELS).map(([key, item]) =>
            <option key={key} value={key}>{item.label}</option>)}
        </select>
        <span aria-live="polite">{data && data.total + ' đơn'}</span>
      </div>
      {isLoading ? <LoadingState /> : isError ? <ErrorState onRetry={() => refetch()} /> :
        data?.items.length ? data.items.map(children) : <EmptyState title="Không có đơn hàng phù hợp" />}
      {data && data.total_pages > 1 && (
        <nav className="paging" aria-label="Phân trang đơn hàng">
          <button disabled={page === 1} onClick={() => turn(page - 1)}>Trang trước</button>
          <span>{page} / {data.total_pages}</span>
          <button disabled={page >= data.total_pages} onClick={() => turn(page + 1)}>Trang sau</button>
        </nav>
      )}
    </div>
  );
}
