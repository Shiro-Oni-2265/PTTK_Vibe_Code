import React, { Suspense, lazy, useState } from 'react';
import { Link, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  Camera,
  Home,
  LayoutGrid,
  LogOut,
  MapPin,
  Mic,
  Package,
  Search,
  ShieldCheck,
  ShoppingBag,
  AudioLines,
  Store,
  User as UserIcon,
} from 'lucide-react';
import { SearchInput } from '@/components/SearchInput';
import { apiRequest } from '@/lib/api';
import { useAuth } from '@/hooks/useAuth';
import type { Address, Cart, Category } from '@/types/api';
import { MobileCategoryDrawer } from '@/components/CategoryNav';
import { LoadingState } from '@/components/StateViews';

const AISearchModal = lazy(() => import('@/components/AISearchModal').then(m => ({ default: m.AISearchModal })));

export function Layout() {
  const { user, logout, sessionExpired, clearSessionExpired } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [searchInput, setSearchInput] = useState('');
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [aiModal, setAiModal] = useState<{ open: boolean; mode: 'voice' | 'image' }>({
    open: false,
    mode: 'voice',
  });

  const { data: categories = [] } = useQuery({
    queryKey: ['categories'],
    queryFn: () => apiRequest<Category[]>('/api/v1/categories'),
    staleTime: 5 * 60_000,
  });

  const { data: cart } = useQuery({
    queryKey: ['cart'],
    queryFn: () => apiRequest<Cart>('/api/v1/cart'),
    enabled: !!user,
    staleTime: 15_000,
  });

  const { data: addresses = [] } = useQuery({
    queryKey: ['addresses'],
    queryFn: () => apiRequest<Address[]>('/api/v1/addresses'),
    enabled: !!user,
    staleTime: 60_000,
  });

  const defaultAddr = addresses.find((a) => a.is_default) || addresses[0];

  React.useEffect(() => {
    setSearchInput(new URLSearchParams(location.search).get('q') || '');
    window.scrollTo({ top: 0 });
  }, [location.pathname, location.search]);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const q = searchInput.trim();
    navigate(q ? `/tim-kiem?q=${encodeURIComponent(q)}` : '/tim-kiem');
  };

  return (
    <div className="min-h-screen flex flex-col bg-white text-bm-text">
      {sessionExpired && (
        <div className="bg-amber-50 border-b border-amber-200 px-4 py-2 text-xs text-amber-900">
          <div className="bm-container flex items-center justify-between gap-2">
            <span>Phiên đăng nhập của bạn đã hết hạn. Vui lòng đăng nhập lại để tiếp tục thao tác.</span>
            <div className="flex items-center gap-3 shrink-0">
              <Link
                to="/dang-nhap"
                onClick={clearSessionExpired}
                className="font-semibold text-bm-primary underline"
              >
                Đăng nhập ngay
              </Link>
              <button type="button" onClick={clearSessionExpired} className="text-amber-700 cursor-pointer">
                Đóng
              </button>
            </div>
          </div>
        </div>
      )}

      <header className="masthead">
        <div className="bm-container mast-row">
          <Link to="/" className="brand"><img src="/ice.svg" alt="" width="36" height="36" />Băng Market</Link>
          <form className="market-search" role="search" onSubmit={handleSearchSubmit}>
            <button type="submit" aria-label="Tìm"><Search /></button>
            <SearchInput value={searchInput} onChange={setSearchInput} />
            <button type="button" onClick={() => setAiModal({ open: true, mode: 'voice' })}
              title="Tìm kiếm bằng giọng nói" aria-label="Tìm kiếm bằng giọng nói"><Mic /></button>
            <button type="button" onClick={() => setAiModal({ open: true, mode: 'image' })}
              title="Tìm kiếm bằng hình ảnh" aria-label="Tìm kiếm bằng hình ảnh"><Camera /></button>
          </form>

          <div className="mast-tools">
            <Link className="address-link" to={user ? '/tai-khoan/dia-chi' : '/dang-nhap'} title="Địa chỉ giao hàng">
              <MapPin /><span>{defaultAddr ? defaultAddr.district : 'Chọn địa chỉ'}</span>
            </Link>
            {user && user.role !== 'customer' && (
              <Link to={user.role === 'admin' ? '/quan-tri' : '/kenh-nguoi-ban'}
                aria-label={user.role === 'admin' ? 'Quản trị' : 'Kênh người bán'}>
                {user.role === 'admin' ? <ShieldCheck /> : <Store />}
                <span className="hidden xl:block">{user.role === 'admin' ? 'Quản trị' : 'Người bán'}</span>
              </Link>
            )}
            {user?.role === 'customer' && <Link to="/don-hang" className="order-link" title="Đơn hàng" aria-label="Đơn hàng"><Package /></Link>}
            <Link to={user ? '/tai-khoan' : '/dang-nhap'} aria-label={user?.full_name || 'Đăng nhập'}>
              <UserIcon /><span className="user-name">{user?.full_name || 'Đăng nhập'}</span>
            </Link>
            {user && (
              <button type="button" aria-label="Đăng xuất" title="Đăng xuất" onClick={async () => {
                try {
                  await logout();
                  window.location.replace('/');
                } catch {
                  window.alert('Chưa đăng xuất được. Vui lòng kiểm tra kết nối và thử lại.');
                }
              }}><LogOut /></button>
            )}
            <Link to="/gio-hang" aria-label="Giỏ hàng" className="bag-link">
              <ShoppingBag />
              {cart && cart.total_items > 0 && <b>{cart.total_items > 99 ? '99+' : cart.total_items}</b>}
            </Link>
          </div>
        </div>
      </header>
      {!['/quan-tri', '/kenh-nguoi-ban', '/thanh-toan', '/dang-nhap', '/dang-ky'].includes(location.pathname) && <nav className="category-bar" aria-label="Danh mục sản phẩm">
        <div className="bm-container">
          <h2 className="sr-only">Danh mục nổi bật</h2>
          <Link to="/tim-kiem"><LayoutGrid size={17} />Tất cả sản phẩm</Link>
          {categories.map(cat => (
            <Link key={cat.id} to={`/danh-muc/${cat.slug}`}
              aria-current={location.pathname === '/danh-muc/' + cat.slug ? 'page' : undefined}>
              {cat.name}
            </Link>
          ))}
        </div>
      </nav>}

      {/* Main content */}
      <main className="flex-1 pb-20 lg:pb-10">
        <Suspense fallback={<LoadingState />}><Outlet /></Suspense>
      </main>

      {/* Footer */}
      <footer className="bg-white border-t border-bm-border mt-auto pb-20 lg:pb-0">
        <div className="bm-container px-4 py-8 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6 text-xs text-bm-text-muted">
          <div>
            <Link to="/" className="brand mb-3"><img src="/ice.svg" alt="" width="28" height="28" />Băng Market</Link>
            <p className="leading-relaxed">
              Miễn phí vận chuyển cho mọi đơn hàng. Yêu cầu trả hàng trong vòng 7 ngày sau khi nhận.
            </p>
          </div>
          <div>
            <h3 className="font-semibold text-bm-text mb-2">Hỗ trợ khách hàng</h3>
            <ul className="space-y-1.5">
              <li><Link to="/ho-tro" className="hover:text-bm-primary">Gửi yêu cầu hỗ trợ</Link></li>
              <li><Link to="/chinh-sach" className="hover:text-bm-primary">Chính sách trả hàng trong 7 ngày</Link></li>
              <li><Link to="/chinh-sach#thanh-toan" className="hover:text-bm-primary">Thanh toán khi nhận hàng (COD)</Link></li>
              <li><Link to="/don-hang" className="hover:text-bm-primary">Tra cứu đơn hàng</Link></li>
            </ul>
          </div>
          <div>
            <h3 className="font-semibold text-bm-text mb-2">Dành cho đối tác</h3>
            <ul className="space-y-1.5">
              <li><Link to="/dang-ky" className="hover:text-bm-primary">Đăng ký mở gian hàng</Link></li>
              <li><Link to="/kenh-nguoi-ban" className="hover:text-bm-primary">Kênh Người Bán</Link></li>
              <li><Link to="/chinh-sach#quyet-toan" className="hover:text-bm-primary">Quy trình quyết toán (phí nền tảng 5%)</Link></li>
            </ul>
          </div>
          <div>
            <h3 className="font-semibold text-bm-text mb-2">Tìm bằng giọng nói hoặc ảnh</h3>
            <p className="leading-relaxed">
              Chọn micro hoặc máy ảnh trong ô tìm kiếm. Bạn có thể chỉnh lại từ khóa trước khi tìm.
            </p>
          </div>
        </div>
        <div className="border-t border-[#edf0f4] py-3 text-center text-[11px] text-bm-text-muted">
          © {new Date().getFullYear()} Băng Market. Tất cả giá hiển thị bằng VND.
        </div>
      </footer>

      {/* Mobile Bottom Navigation */}
      <nav
        aria-label="Điều hướng di động"
        className="lg:hidden fixed bottom-0 inset-x-0 z-40 bg-white border-t border-bm-border grid grid-cols-5 h-15"
      >
        <Link
          to="/"
          className={`flex flex-col items-center justify-center gap-0.5 text-[10px] font-medium ${
            location.pathname === '/' ? 'text-bm-primary' : 'text-bm-text-muted'
          }`}
        >
          <Home className="h-5 w-5" />
          <span>Trang chủ</span>
        </Link>
        <button
          type="button"
          onClick={() => setDrawerOpen(true)}
          className="flex flex-col items-center justify-center gap-0.5 text-[10px] font-medium text-bm-text-muted cursor-pointer"
        >
          <LayoutGrid className="h-5 w-5" />
          <span>Danh mục</span>
        </button>
        <button
          type="button"
          onClick={() => setAiModal({ open: true, mode: 'voice' })}
          className="flex flex-col items-center justify-center gap-0.5 text-[10px] font-semibold text-bm-primary cursor-pointer"
        >
          <AudioLines className="h-5 w-5" />
          <span>Tìm AI</span>
        </button>
        <Link
          to="/don-hang"
          className={`flex flex-col items-center justify-center gap-0.5 text-[10px] font-medium ${
            location.pathname.startsWith('/don-hang') ? 'text-bm-primary' : 'text-bm-text-muted'
          }`}
        >
          <Package className="h-5 w-5" />
          <span>Đơn hàng</span>
        </Link>
        <Link
          to={user ? '/tai-khoan' : '/dang-nhap'}
          className={`flex flex-col items-center justify-center gap-0.5 text-[10px] font-medium ${
            location.pathname.startsWith('/tai-khoan') ? 'text-bm-primary' : 'text-bm-text-muted'
          }`}
        >
          <UserIcon className="h-5 w-5" />
          <span>{user ? 'Tài khoản' : 'Đăng nhập'}</span>
        </Link>
      </nav>

      <MobileCategoryDrawer open={drawerOpen} onClose={() => setDrawerOpen(false)} categories={categories} />
      {aiModal.open && <Suspense fallback={<LoadingState />}><AISearchModal
        initialMode={aiModal.mode}
        initialText={searchInput}
        onClose={() => setAiModal((prev) => ({ ...prev, open: false }))}
      /></Suspense>}
    </div>
  );
}
