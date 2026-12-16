import { test, expect } from '@playwright/test';

test.describe('Băng Market E2E Flows', () => {
  test('Storefront responsive (1440, 768, 390), images loaded, zero console errors, URL filters', async ({ page }) => {
    const errors: string[] = [];
    page.on('console', (msg) => {
      if (msg.type() === 'error') errors.push(msg.text());
    });
    page.on('pageerror', (err) => errors.push(err.message));

    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto('/');
    await expect(page.getByText('Băng Market').first()).toBeVisible();
    await expect(page.getByRole('navigation', { name: 'Danh mục sản phẩm' }).getByText('Thời trang')).toBeVisible();
    await page.getByRole('button', { name: 'Bộ sưu tập sau' }).click();
    await expect(page.getByRole('link', { name: 'Xem giày thể thao' })).toBeVisible();
    await page.getByRole('button', { name: 'Bộ sưu tập trước' }).click();
    await expect(page.getByRole('link', { name: 'Khám phá tai nghe' })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Ưu đãi nổi bật' })).toBeVisible();
    await page.waitForLoadState('networkidle');

    // Check product cards rendered from real API and images loaded
    const imgs = page.locator('img');
    const count = await imgs.count();
    expect(count).toBeGreaterThan(10);
    for (let i = 0; i < Math.min(count, 15); i++) {
      await imgs.nth(i).scrollIntoViewIfNeeded();
      await expect.poll(() => imgs.nth(i).evaluate((el: HTMLImageElement) => el.naturalWidth)).toBeGreaterThan(0);
    }

    await page.getByLabel('Tìm kiếm bằng hình ảnh').click();
    await expect(page.getByRole('dialog')).toBeVisible();
    await page.keyboard.press('Escape');
    await expect(page.getByRole('dialog')).toHaveCount(0);

    // URL-persisted search & filter
    await page.goto('/tim-kiem?q=ao+khoac&max_price=500000&sort=price_asc');
    await expect(page.getByText('Tiêu chí tìm kiếm')).toBeVisible();
    await page.reload();
    expect(page.url()).toContain('max_price=500000');

    // Tablet 768px & Mobile 390px + bottom nav
    await page.setViewportSize({ width: 768, height: 1024 });
    await page.goto('/');
    await expect(page.getByLabel('Điều hướng di động')).toBeVisible();

    await page.setViewportSize({ width: 390, height: 844 });
    await expect(page.getByRole('link', { name: 'Giỏ hàng' })).toBeInViewport();
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390);
    await page.goto('/san-pham/ao-khoac-gio-2-lop-da-lat-arctic');
    await expect(page.getByRole('button', { name: 'Mua ngay' }).last()).toBeVisible();

    // 404 page
    await page.goto('/duong-dan-khong-ton-tai');
    await expect(page.getByText('404')).toBeVisible();

    expect(errors).toEqual([]);
  });

  test('Form validation, COD checkout, Seller fulfilment, and Admin delivery/COD/payout', async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });

    test.setTimeout(120_000);
    // Login validation error check
    await page.goto('/dang-nhap');
    await page.getByRole('button', { name: 'Đăng nhập' }).click();
    await expect(page.getByText('Email không hợp lệ')).toBeVisible();

    // Login as Customer 1
    await page.getByRole('button', { name: 'Khách hàng' }).click();
    await page.getByRole('button', { name: 'Đăng nhập' }).click();
    await expect(page).toHaveURL('/');

    // Customer visiting /quan-tri -> 403
    await page.goto('/quan-tri');
    await expect(page.getByText('403 — Không có quyền truy cập')).toBeVisible();

    // Add product from Băng Tech Official (seller1) to cart and checkout COD
    await page.goto('/san-pham/tai-nghe-bluetooth-chong-on-anc-icepod');
    await page.getByRole('button', { name: 'Mua ngay' }).first().click();
    await expect(page).toHaveURL(/\/thanh-toan\?buy=/);
    const codResponse = page.waitForResponse(r => r.url().endsWith('/api/v1/checkout') && r.status() === 201);
    await page.getByRole('button', { name: 'Đặt hàng ngay' }).click();
    await expect(page).toHaveURL(/\/xac-nhan-don(\?group=.*)?$/);
    await expect(page.getByText('Đặt hàng thành công!')).toBeVisible();

    const [cod] = await (await codResponse).json();
    expect(cod.payment_method).toBe('cod');

    // Also test Simulated Online (Paid) checkout
    await page.goto('/san-pham/chuot-khong-day-cong-thai-hoc-silent');
    await page.getByRole('button', { name: 'Mua ngay' }).first().click();
    await expect(page).toHaveURL(/\/thanh-toan\?buy=/);
    await page.getByText('Thanh toán trực tuyến (Mô phỏng)').click();
    await page.getByRole('button', { name: 'Đặt hàng ngay' }).click();
    await expect(page).toHaveURL(/\/xac-nhan-don(\?group=.*)?$/);

    // Logout & Login as Seller 1 -> Fulfill order (Confirm -> Pack -> Handover)
    await page.getByLabel('Đăng xuất').click();
    await expect(page).toHaveURL('/');
    await page.goto('/dang-nhap');
    await page.getByRole('button', { name: 'Người bán' }).click();
    await page.getByRole('button', { name: 'Đăng nhập' }).click();
    await expect(page).toHaveURL('/kenh-nguoi-ban');

    await page.getByRole('button', { name: 'Đơn hàng', exact: true }).click();
    await page.getByLabel('Tìm đơn hàng').fill(cod.order_code);
    const shopOrder = page.locator('article').filter({ hasText: cod.order_code });
    await expect(shopOrder).toContainText(cod.items[0].sku_snapshot);
    await expect(shopOrder).toContainText(cod.shipping_address.phone);
    await shopOrder.getByRole('button', { name: 'Xác nhận đơn' }).click();
    await expect(page.getByText('Đã cập nhật trạng thái xử lý đơn hàng.')).toBeVisible();
    await page.getByRole('button', { name: 'Chuẩn bị / Đóng gói' }).first().click();
    const handover = page.waitForResponse(r => r.url().includes('/seller/orders/') && r.request().method() === 'POST');
    await page.getByRole('button', { name: 'Bàn giao vận chuyển' }).first().click();
    expect((await handover).ok()).toBeTruthy();

    // Logout & Login as Admin -> Simulate delivery & execute Payout on eligible historical order
    await page.getByLabel('Đăng xuất').click();
    await expect(page).toHaveURL('/');
    await page.goto('/dang-nhap');
    await page.getByRole('button', { name: 'Quản trị' }).click();
    await page.getByRole('button', { name: 'Đăng nhập' }).click();
    await expect(page).toHaveURL('/quan-tri');
    await expect(page.getByText('GMV tổng (không hủy)')).toBeVisible();

    await page.getByRole('button', { name: 'Đơn & Mô phỏng' }).click();
    await page.getByLabel('Tìm đơn hàng').fill(cod.order_code);
    const deliverBtn = page.getByRole('button', { name: 'Mô phỏng: Giao thành công' }).first();
    await deliverBtn.click();
    await expect(deliverBtn).toHaveCount(0);
    const collect = page.getByRole('button', { name: 'Xác nhận thu COD' });
    await collect.click();
    await expect(collect).toHaveCount(0);
    await expect(page.getByRole('button', { name: 'Quyết toán (Payout)' })).toHaveCount(0);
    await page.getByLabel('Tìm đơn hàng').fill('BM-20261125-PAY001');
    const payCard = page.locator('.bm-card', { hasText: 'BM-20261125-PAY001' });
    const payout = payCard.getByRole('button', { name: 'Quyết toán (Payout)' });
    await payout.click();
    await expect(payCard).toBeVisible();
    await expect(payout).toHaveCount(0);

    // Continue with the same COD order through support and a physical return.
    const signIn = async (role: string, destination: string) => {
      await page.getByLabel('Đăng xuất').click();
      await expect(page).toHaveURL('/');
      await page.goto('/dang-nhap');
      await page.getByRole('button', { name: role, exact: true }).click();
      await page.getByRole('button', { name: 'Đăng nhập' }).click();
      await expect(page).toHaveURL(destination);
    };
    const detail = '/don-hang/' + cod.id;
    await signIn('Khách hàng', '/');
    await page.goto(detail);
    await page.getByRole('link', { name: 'Yêu cầu hỗ trợ đơn này' }).click();
    await page.getByPlaceholder('Tiêu đề yêu cầu').fill('Đổi màu tai nghe');
    await page.getByPlaceholder(/Mô tả chi tiết vấn đề/).fill('Mình nhận sai màu tai nghe đã chọn');
    const ticket = page.waitForResponse(r => r.url().endsWith('/support/tickets') && r.request().method() === 'POST');
    await page.getByRole('button', { name: 'Gửi phiếu hỗ trợ' }).click();
    expect((await (await ticket).json()).order_id).toBe(cod.id);

    await page.goto(detail);
    await page.getByRole('button', { name: /Yêu cầu trả toàn bộ/ }).click();
    await page.getByPlaceholder(/Mô tả chi tiết lý do trả hàng/).fill('Tai nghe giao sai màu');
    await page.getByRole('button', { name: 'Gửi yêu cầu trả hàng' }).click();
    await expect(page.getByText('Thông tin trả hàng / hoàn tiền')).toBeVisible();

    await signIn('Người bán', '/kenh-nguoi-ban');
    await page.getByRole('button', { name: 'Trả hàng', exact: true }).click();
    const sellerReturn = page.locator('article').filter({ hasText: cod.order_code });
    await sellerReturn.getByLabel('Địa chỉ nhận và hướng dẫn gửi trả').fill('Kho 12 Lê Lợi, Quận 1');
    await sellerReturn.getByRole('button', { name: /Đồng ý nhận hàng/ }).click();
    await expect(sellerReturn).toContainText('Kho 12 Lê Lợi');

    await signIn('Khách hàng', '/');
    await page.goto(detail);
    await page.locator('input[name="tracking"]').fill('TEST-BM-42');
    await page.getByRole('button', { name: 'Xác nhận đã gửi hàng' }).click();
    await expect(page.getByText(/Vận đơn gửi trả/)).toContainText('TEST-BM-42');

    await signIn('Người bán', '/kenh-nguoi-ban');
    await page.getByRole('button', { name: 'Trả hàng', exact: true }).click();
    page.once('dialog', dialog => dialog.accept());
    const receive = sellerReturn.getByRole('button', { name: 'Xác nhận đã nhận hàng trả' });
    await receive.click();
    await expect(receive).toHaveCount(0);

    await signIn('Quản trị', '/quan-tri');
    await page.getByRole('button', { name: 'Trả hàng', exact: true }).click();
    const inspection = page.locator('article').filter({ hasText: 'TEST-BM-42' });
    await inspection.getByLabel(/Ghi chú kiểm hàng/).fill('Đã nhận đúng tai nghe, đủ phụ kiện');
    await inspection.getByRole('button', { name: /Nhập tồn/ }).click();
    await expect(inspection).toContainText('Đã nhập kho');

    await page.getByRole('button', { name: 'Hỗ trợ', exact: true }).click();
    const support = page.locator('article').filter({ hasText: 'Đổi màu tai nghe' });
    await support.getByLabel(/Phản hồi cho khách/).fill('Đã kiểm tra và hoàn đủ tiền');
    await support.getByRole('button', { name: 'Đánh dấu đã xử lý' }).click();
    await expect(support).toContainText('Đã trả lời');
    await signIn('Khách hàng', '/');
    await page.goto('/ho-tro');
    await expect(page.getByText(/Đã kiểm tra và hoàn đủ tiền/)).toBeVisible();
    await page.goto(detail);
    await expect(page.getByText(/Đã nhận đúng tai nghe/)).toBeVisible();
    await page.getByRole('link', { name: 'Mua lại' }).click();
    await expect(page).toHaveURL(/thanh-toan[?]buy=/);
  });
});
