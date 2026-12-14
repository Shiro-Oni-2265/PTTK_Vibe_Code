import React, { lazy, Suspense } from 'react';
import { BrowserRouter, Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AuthProvider, useAuth } from '@/hooks/useAuth';
import { Layout } from '@/components/Layout';
import { ForbiddenPage, LoadingState, NotFoundPage } from '@/components/StateViews';
import { HomePage } from '@/pages/HomePage';
import { SearchPage } from '@/pages/SearchPage';
import { CategoryPage, ShopPage } from '@/pages/CategoryShopPages';
import { ProductDetailPage } from '@/pages/ProductDetailPage';
import { AddressesPage, ProfilePage } from '@/pages/AccountPages';
import { CartPage, CheckoutPage, OrderConfirmationPage } from '@/pages/CartCheckoutPages';
import { OrderDetailPage, OrdersListPage } from '@/pages/OrdersPages';
import { PolicyPage, SupportPage } from '@/pages/SupportPolicyPages';

const LoginPage = lazy(() => import('@/pages/AuthPages').then(m => ({ default: m.LoginPage })));
const RegisterPage = lazy(() => import('@/pages/AuthPages').then(m => ({ default: m.RegisterPage })));
const SellerPortalPage = lazy(() => import('@/pages/SellerPortalPage').then(m => ({ default: m.SellerPortalPage })));
const AdminPortalPage = lazy(() => import('@/pages/AdminPortalPage').then(m => ({ default: m.AdminPortalPage })));

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

function RequireAuth({ children, roles }: { children: React.ReactNode; roles?: Array<'customer' | 'seller' | 'admin'> }) {
  const { user, isLoading } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <div className="bm-container px-4 py-10">
        <LoadingState text="Đang kiểm tra phiên đăng nhập..." />
      </div>
    );
  }
  if (!user) {
    return <Navigate to={`/dang-nhap?next=${encodeURIComponent(location.pathname + location.search)}`} replace />;
  }
  if (roles && !roles.includes(user.role)) {
    return <ForbiddenPage />;
  }
  return <Suspense fallback={<LoadingState />}>{children}</Suspense>;
}

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route element={<Layout />}>
              <Route path="/" element={<HomePage />} />
              <Route path="/tim-kiem" element={<SearchPage />} />
              <Route path="/danh-muc/:slug" element={<CategoryPage />} />
              <Route path="/gian-hang/:slug" element={<ShopPage />} />
              <Route path="/san-pham/:slug" element={<ProductDetailPage />} />

              <Route path="/dang-nhap" element={<Suspense fallback={<LoadingState />}><LoginPage /></Suspense>} />
              <Route path="/dang-ky" element={<Suspense fallback={<LoadingState />}><RegisterPage /></Suspense>} />

              <Route path="/tai-khoan" element={<RequireAuth><ProfilePage /></RequireAuth>} />
              <Route path="/tai-khoan/dia-chi" element={<RequireAuth><AddressesPage /></RequireAuth>} />
              <Route path="/gio-hang" element={<RequireAuth><CartPage /></RequireAuth>} />
              <Route path="/thanh-toan" element={<RequireAuth><CheckoutPage /></RequireAuth>} />
              <Route path="/xac-nhan-don" element={<RequireAuth><OrderConfirmationPage /></RequireAuth>} />
              <Route path="/don-hang" element={<RequireAuth><OrdersListPage /></RequireAuth>} />
              <Route path="/don-hang/:id" element={<RequireAuth><OrderDetailPage /></RequireAuth>} />

              <Route path="/kenh-nguoi-ban" element={<RequireAuth roles={['seller']}><SellerPortalPage /></RequireAuth>} />
              <Route path="/quan-tri" element={<RequireAuth roles={['admin']}><AdminPortalPage /></RequireAuth>} />

              <Route path="/chinh-sach" element={<PolicyPage />} />
              <Route path="/ho-tro" element={<SupportPage />} />
              <Route path="/403" element={<ForbiddenPage />} />
              <Route path="*" element={<NotFoundPage />} />
            </Route>
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </QueryClientProvider>
  );
}

export default App;
