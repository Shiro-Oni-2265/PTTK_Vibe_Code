import { Component } from 'react';
import { useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { ArrowRight, ChevronLeft, ChevronRight, MapPin, Truck, RotateCcw, ShieldCheck } from 'lucide-react';
import { apiRequest } from '@/lib/api';
import type { PaginatedProducts, Shop } from '@/types/api';
import { ProductCard } from '@/components/ProductCard';
import { EmptyState, ErrorState, LoadingState } from '@/components/StateViews';

const campaigns = [
  { image: 'sound', first: 'Âm thanh', second: 'trong veo', action: 'Khám phá tai nghe', to: '/tim-kiem?q=tai+nghe' },
  { image: 'step', first: 'Nhẹ từng', second: 'bước chân', action: 'Xem giày thể thao', to: '/tim-kiem?q=gi%C3%A0y+sneaker' },
  { image: 'skin', first: 'Chăm da', second: 'mỗi ngày', action: 'Xem sản phẩm', to: '/danh-muc/sac-dep-cham-soc' },
];

function Campaigns() {
  const [index, setIndex] = useState(0);
  const start = useRef<number | null>(null);
  const current = campaigns[index];
  const change = (delta: number) => setIndex(i => (i + delta + campaigns.length) % campaigns.length);
  return (
    <section className="campaign" aria-label="Bộ sưu tập" aria-roledescription="Trình chiếu"
      onTouchStart={e => { start.current = e.touches[0].clientX; }}
      onTouchEnd={e => {
        const delta = (start.current ?? e.changedTouches[0].clientX) - e.changedTouches[0].clientX;
        if (Math.abs(delta) > 50) change(Math.sign(delta));
        start.current = null;
      }}>
      <img key={current.image} className="campaign-art" src={`/${current.image}.webp`} alt="" fetchPriority="high" />
      <div className="campaign-copy" aria-live="polite">
        <h1>{current.first}<br />{current.second}</h1>
        <Link to={current.to}>{current.action}<ArrowRight size={18} /></Link>
      </div>
      <div className="campaign-position">
        {campaigns.map((c, i) => <button key={c.image} aria-label={c.first + ' ' + c.second}
          aria-pressed={index === i} onClick={() => setIndex(i)} />)}
      </div>
      <div className="campaign-arrows">
        <button onClick={() => change(-1)} aria-label="Bộ sưu tập trước"><ChevronLeft /></button>
        <button onClick={() => change(1)} aria-label="Bộ sưu tập sau"><ChevronRight /></button>
      </div>
    </section>
  );
}

function useHomePage() {
  const [page, setPage] = useState(1);
  const [expanded, setExpanded] = useState(false);
  const catalog = useRef<HTMLElement>(null);
  const { data: shops = [] } = useQuery({
    queryKey: ['shops'],
    queryFn: () => apiRequest<Shop[]>('/api/v1/shops'),
  });
  const featured = useQuery({
    queryKey: ['products', 'featured', 60],
    queryFn: () => apiRequest<PaginatedProducts>('/api/v1/products?featured=true&page_size=60'),
  });
  const products = useQuery({
    queryKey: ['products', 'home', page],
    queryFn: () => apiRequest<PaginatedProducts>(`/api/v1/products?page=${page}&page_size=20&sort=newest`),
    placeholderData: previous => previous,
  });

  // Lead with a mix of departments. Bundles can reuse a photo from their individual items.
  const deals = featured.data?.items ?? [];
  const lead = ['thoi-trang','dien-tu-phu-kien','nha-cua-doi-song','sac-dep-cham-soc','the-thao-du-lich']
    .map(slug => deals.find(p => p.category_slug === slug && p.total_stock > 0 && !p.name.startsWith('Combo ')))
    .filter(p => p !== undefined);
  const ordered = [...lead, ...deals.filter(p => !lead.includes(p))];
  const lastPage = products.data?.total_pages ?? 1;
  function turnPage(delta: number) {
    setPage(p => Math.min(lastPage, Math.max(1, p + delta)));
    catalog.current?.scrollIntoView();
  }
  return {
    viewProps: {
      featured, deals, ordered, expanded, setExpanded, shops, catalog,
      products, lastPage, page, turnPage,
    },
  };
}

type HomePageProps = Extract<ReturnType<typeof useHomePage>, { viewProps: object }>["viewProps"];

export class HomePage extends Component<HomePageProps> {
  render() {
    const {
      featured, deals, ordered, expanded, setExpanded, shops, catalog, products,
      lastPage, page, turnPage,
    } = this.props;
    return (
      <div className="bm-container storefront">
        <Campaigns />
        {(featured.isLoading || featured.isError || deals.length > 0) && (
          <section className="collection" id="uu-dai">
            <div className="section-title">
              <h2>Ưu đãi nổi bật</h2>
              {ordered.length > 4 && <button className={ordered.length === 5 ? 'only-small' : ''} aria-expanded={expanded} onClick={() => {
                if (expanded) document.getElementById('uu-dai')?.scrollIntoView();
                setExpanded(!expanded);
              }}>{expanded ? 'Thu gọn' : 'Xem tất cả'} <ArrowRight size={17} /></button>}
            </div>
            {featured.isLoading ? <LoadingState /> : featured.isError ? <ErrorState onRetry={() => featured.refetch()} /> :
              <div className={expanded ? 'shelf' : 'shelf preview'}>
                {(expanded ? ordered : ordered.slice(0, 5)).map(p => <ProductCard key={p.id} product={p} />)}
              </div>}
          </section>
        )}
        <div className="assurances">
          <Link to="/chinh-sach#thanh-toan"><Truck />Giao hàng toàn quốc · VIP miễn phí cùng tỉnh</Link>
          <Link to="/chinh-sach"><RotateCcw />Trả hàng trong 7 ngày</Link>
          <Link to="/chinh-sach"><ShieldCheck />Gian hàng đã kiểm duyệt</Link>
        </div>
        {shops.length > 0 && <section className="collection">
          <div className="section-title"><h2>Gian hàng nổi bật</h2></div>
          <div className="shop-list">
            {shops.map(s => (
              <Link key={s.id} to={`/gian-hang/${s.slug}`}>
                <img loading="lazy" src={s.logo_url || '/static/catalog/banners/hero-side-1.jpg'} alt="" />
                <div className="min-w-0">
                  <h3 className="truncate">{s.name}</h3>
                  <p><MapPin size={13} />{s.city} · {s.product_count} sản phẩm</p>
                </div>
              </Link>
            ))}
          </div>
        </section>}
        <section className="collection" ref={catalog}>
          <div className="section-title"><h2>Hàng mới về</h2>
            <Link to="/tim-kiem?sort=newest">Xem tất cả <ArrowRight size={17} /></Link>
          </div>
          {products.isLoading ? <LoadingState /> : products.isError ? <ErrorState onRetry={() => products.refetch()} /> :
            !products.data?.items.length ? <EmptyState title="Chưa có sản phẩm" /> : <>
              <div className="shelf" aria-busy={products.isFetching}>
                {products.data.items.map(p => <ProductCard key={p.id} product={p} />)}
              </div>
              {lastPage > 1 && <div className="paging">
                <button disabled={page === 1 || products.isFetching} onClick={() => turnPage(-1)}>Trang trước</button>
                <span>{page} / {lastPage}</span>
                <button disabled={page >= lastPage || products.isFetching} onClick={() => turnPage(1)}>Trang sau</button>
              </div>}
            </>}
        </section>
      </div>
    );
  }
}

export function HomeRoute() {
  const state = useHomePage();
  if (!state || !("viewProps" in state)) return state;
  return <HomePage {...state.viewProps} />;
}
