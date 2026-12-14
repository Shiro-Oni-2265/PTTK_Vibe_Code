import { useLocation, useSearchParams } from 'react-router-dom';

export function pageNumber(params: URLSearchParams) {
  const page = Number(params.get('page'));
  return Number.isSafeInteger(page) && page > 0 && page <= 1_000_000 ? page : 1;
}

export function CatalogPagination({ page, total }: { page: number; total: number }) {
  const [params, setParams] = useSearchParams();
  const { state } = useLocation();
  if (total <= 1 && page === 1) return null;
  function goTo(target: number) {
    const next = new URLSearchParams(params);
    if (target === 1) next.delete('page');
    else next.set('page', String(target));
    setParams(next, { state });
  }
  return (
    <nav className="paging" aria-label="Phân trang sản phẩm">
      <button disabled={page <= 1} onClick={() => goTo(Math.min(total, page - 1))}>Trang trước</button>
      <span aria-live="polite">{page} / {total}</span>
      <button disabled={page >= total} onClick={() => goTo(page + 1)}>Trang sau</button>
    </nav>
  );
}
