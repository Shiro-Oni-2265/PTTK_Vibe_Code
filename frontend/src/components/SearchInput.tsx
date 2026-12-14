import { useEffect, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { apiRequest } from '@/lib/api';
import { catalogImage } from '@/lib/catalogImage';
import { formatVND } from '@/lib/format';
import type { ProductCard, SearchExecuteResponse } from '@/types/api';

export function SearchInput({ value, onChange }: { value: string; onChange: (q: string) => void }) {
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const [query, setQuery] = useState('');
  const keyword = value.trim();

  useEffect(() => {
    setActive(-1);
    if (!open || keyword.length < 2 || keyword.length > 100) {
      setQuery('');
      return;
    }
    const timer = window.setTimeout(() => setQuery(keyword), 300);
    return () => window.clearTimeout(timer);
  }, [keyword, open]);

  const enabled = open && query !== '' && query === keyword;
  const results = useQuery({
    queryKey: ['suggestions', query],
    enabled,
    queryFn: ({ signal }) => apiRequest<SearchExecuteResponse>(
      '/api/v1/search?' + new URLSearchParams({ q: query, page_size: '4', in_stock_only: 'true' }),
      { signal },
    ),
    staleTime: 30_000,
    retry: false,
  });
  const items = (enabled && results.data?.items) || [];
  function select(item: ProductCard) {
    setOpen(false);
    const variant = item.matched_variant_id ? '?variant=' + item.matched_variant_id : '';
    navigate('/san-pham/' + item.slug + variant);
  }

  return (
    <>
      <input type="search" role="combobox" aria-autocomplete="list" autoComplete="off"
        maxLength={1000} value={value} placeholder="Bạn đang tìm gì hôm nay?" aria-label="Tìm kiếm sản phẩm"
        aria-expanded={!!items.length} aria-controls={items.length ? 'search-options' : undefined}
        aria-activedescendant={items[active] ? 'suggest-' + items[active].id : undefined}
        onChange={e => { onChange(e.target.value); setOpen(true); }} onBlur={() => setOpen(false)}
        onKeyDown={e => {
          if (e.nativeEvent.isComposing) return;
          if (e.key === 'Escape' && open) {
            e.preventDefault();
            setOpen(false);
          } else if (e.key === 'Enter') {
            if (items[active]) {
              e.preventDefault();
              select(items[active]);
            } else setOpen(false);
          } else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
            e.preventDefault();
            setOpen(true);
            if (items.length) setActive(e.key === 'ArrowDown'
              ? (active + 1) % items.length : active <= 0 ? items.length - 1 : active - 1);
          }
        }} />
      {!!items.length && (
        <ul id="search-options" role="listbox" aria-label="Gợi ý sản phẩm" className="search-options">
          {items.map((p, index) => (
            <li key={p.id} role="option" aria-selected={active === index} id={'suggest-' + p.id}
              onMouseDown={event => event.preventDefault()} onClick={() => select(p)}>
              {p.thumbnail_url && <img src={catalogImage(p.thumbnail_url)} width="42" height="42" alt="" />}
              <div className="min-w-0">
                <p className="truncate font-medium">{p.name}</p>
                <p className="truncate text-xs text-bm-text-muted">
                  <strong className="text-bm-primary">{formatVND(p.min_price)}</strong> · {p.shop_name}
                </p>
              </div>
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
