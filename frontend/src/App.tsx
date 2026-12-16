import React, { lazy, Suspense } from 'react';
import { BrowserRouter, Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AuthProvider, useAuth } from '@/hooks/useAuth';
import { Layout } from '@/components/Layout';
import { ForbiddenPage, LoadingState, NotFoundPage } from '@/components/StateViews';
import { HomeRoute } from '@/pages/HomePage';
import { SearchRoute } from '@/pages/SearchPage';
import { CategoryRoute, ShopRoute } from '@/pages/CategoryShopPages';
import { ProductDetailRoute } from '@/pages/ProductDetailPage';
import { AddressesRoute, ProfileRoute } from '@/pages/AccountPages';
import { CartRoute, CheckoutRoute, OrderConfirmationRoute } from '@/pages/CartCheckoutPages';
import { OrderDetailRoute, OrdersListRoute } from '@/pages/OrdersPages';
import { PolicyPage, SupportRoute } from '@/pages/SupportPolicyPages';

const LoginRoute = lazy(() => import('@/pages/AuthPages').then(m => ({ default: m.LoginRoute })));
const RegisterRoute = lazy(() => import('@/pages/AuthPages').then(m => ({ default: m.RegisterRoute })));
const SellerPortalRoute = lazy(() => import('@/pages/SellerPortalPage').then(m => ({ default: m.SellerPortalRoute })));
const AdminPortalRoute = lazy(() => import('@/pages/AdminPortalPage').then(m => ({ default: m.AdminPortalRoute })));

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
              <Route path="/" element={<HomeRoute />} />
              <Route path="/tim-kiem" element={<SearchRoute />} />
              <Route path="/danh-muc/:slug" element={<CategoryRoute />} />
              <Route path="/gian-hang/:slug" element={<ShopRoute />} />
              <Route path="/san-pham/:slug" element={<ProductDetailRoute />} />

              <Route path="/dang-nhap" element={<Suspense fallback={<LoadingState />}><LoginRoute /></Suspense>} />
              <Route path="/dang-ky" element={<Suspense fallback={<LoadingState />}><RegisterRoute /></Suspense>} />

              <Route path="/tai-khoan" element={<RequireAuth><ProfileRoute /></RequireAuth>} />
              <Route path="/tai-khoan/dia-chi" element={<RequireAuth roles={['customer']}><AddressesRoute /></RequireAuth>} />
              <Route path="/gio-hang" element={<RequireAuth roles={['customer']}><CartRoute /></RequireAuth>} />
              <Route path="/thanh-toan" element={<RequireAuth roles={['customer']}><CheckoutRoute /></RequireAuth>} />
              <Route path="/xac-nhan-don" element={<RequireAuth roles={['customer']}><OrderConfirmationRoute /></RequireAuth>} />
              <Route path="/don-hang" element={<RequireAuth roles={['customer']}><OrdersListRoute /></RequireAuth>} />
              <Route path="/don-hang/:id" element={<RequireAuth roles={['customer']}><OrderDetailRoute /></RequireAuth>} />

              <Route path="/kenh-nguoi-ban" element={<RequireAuth roles={['seller']}><SellerPortalRoute /></RequireAuth>} />
              <Route path="/quan-tri" element={<RequireAuth roles={['admin']}><AdminPortalRoute /></RequireAuth>} />

              <Route path="/chinh-sach" element={<PolicyPage />} />
              <Route path="/ho-tro" element={<SupportRoute />} />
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
