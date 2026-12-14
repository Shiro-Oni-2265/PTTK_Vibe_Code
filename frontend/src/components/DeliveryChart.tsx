import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { apiRequest } from '@/lib/api';
import { formatVND } from '@/lib/format';
import { ErrorState, LoadingState } from './StateViews';

interface DailySales {
  date: string;
  orders: number;
  amount: number;
}

function shortDate(date: string) {
  const [, month, day] = date.split('-');
  return day + '/' + month;
}

export function DeliveryChart({ role }: { role: 'admin' | 'seller' }) {
  const [days, setDays] = useState(7);
  const [selected, setSelected] = useState<string | null>(null);
  const { data, isError, refetch } = useQuery({
    queryKey: [role, 'deliveries', days],
    queryFn: ({ signal }) => apiRequest<DailySales[]>('/api/v1/operations/deliveries?days=' + days, { signal }),
  });
  if (isError) return <ErrorState onRetry={() => refetch()} />;
  if (!data?.length) return <LoadingState />;
  const peak = Math.max(1, ...data.map(d => d.amount));
  const amount = data.reduce((sum, d) => sum + d.amount, 0);
  const count = data.reduce((sum, d) => sum + d.orders, 0);
  const current = data.find(d => d.date === selected) ?? data[data.length - 1];
  return (
    <section className="delivery-chart bm-card" aria-label="Giá trị hàng đã giao theo ngày">
      <div className="flex flex-wrap justify-between items-center gap-3">
        <div>
          <h2 className="font-semibold">Giá trị hàng đã giao</h2>
          <p className="mt-1 text-xs text-bm-text-muted">{shortDate(data[0].date)} – {shortDate(data[data.length - 1].date)} · Giờ Việt Nam</p>
        </div>
        <div className="chart-period">
          {[7, 30].map(n => <button key={n} aria-pressed={days === n}
            onClick={() => { setDays(n); setSelected(null); }}>{n} ngày</button>)}
        </div>
      </div>
      <div className="flex items-baseline gap-3 flex-wrap mt-5">
        <strong className="text-2xl font-semibold">{formatVND(amount)}</strong>
        <span className="text-sm text-bm-text-muted">{count} đơn</span>
      </div>
      <div className="chart-bars">
        {data.map((d, i) => (
          <button key={d.date} aria-pressed={current.date === d.date}
            aria-label={shortDate(d.date) + ', ' + d.orders + ' đơn, ' + formatVND(d.amount)}
            onFocus={() => setSelected(d.date)} onClick={() => setSelected(d.date)}
            onPointerEnter={() => setSelected(d.date)}>
            <span style={{ height: (100 * d.amount / peak) + '%' }} />
            {(days === 7 || i % 7 === 1) && <small>{shortDate(d.date)}</small>}
          </button>
        ))}
      </div>
      <p aria-live="polite" className="text-sm font-medium">
        {shortDate(current.date)} · {current.orders} đơn · {formatVND(current.amount)}
      </p>
    </section>
  );
}
