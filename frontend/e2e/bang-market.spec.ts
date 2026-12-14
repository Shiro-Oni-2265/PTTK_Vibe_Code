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
    await expect(page.getByText(/Tìm bằng ảnh hiện chưa khả dụng/)).toBeVisible();
    await expect(page.getByRole('button', { name: 'Chọn ảnh sản phẩm' })).toHaveCount(0);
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

  test('Keyboard suggestions and editing an existing delivery address', async ({ page }) => {
    await page.goto('/');
    const search = page.getByRole('combobox', { name: 'Tìm kiếm sản phẩm' });
    await search.fill('tai nghe');
    const list = page.getByRole('listbox', { name: 'Gợi ý sản phẩm' });
    await expect(list).toBeVisible();
    await search.press('Escape');
    await expect(list).toBeHidden();
    await search.fill('tai nghe bluetooth');
    await expect(list).toBeVisible();
    await search.press('ArrowDown');
    await expect(list.getByRole('option').first()).toHaveAttribute('aria-selected', 'true');
    await search.press('Enter');
    await expect(page).toHaveURL(/san-pham\/tai-nghe/);
    await page.goto('/dang-nhap');
    await page.getByRole('button', { name: 'Khách hàng' }).click();
    await page.getByRole('button', { name: 'Đăng nhập' }).click();
    await expect(page).toHaveURL('/');
    await page.goto('/tai-khoan/dia-chi');
    const edit = page.getByRole('button', { name: 'Sửa địa chỉ' });
    await expect(edit).toHaveCount(2);
    await edit.last().click();
    await page.getByLabel('Số nhà, tên đường').fill('99 Đường Mới');
    await page.getByLabel('Đặt làm địa chỉ mặc định').check();
    await page.getByRole('button', { name: 'Lưu địa chỉ' }).click();
    await expect(page.locator('.bm-card', { hasText: '99 Đường Mới' })).toContainText('Mặc định');
    await page.reload();
    await expect(edit).toHaveCount(2);
    await expect(page.getByText('Mặc định', { exact: true })).toHaveCount(1);
  });

  test('Typed intent, removable price, validation and mobile pagination', async ({ page }) => {
    await page.goto('/');
    await page.getByLabel('Tìm kiếm bằng giọng nói').click();
    await page.locator('#intent-text').fill('tai nghe dưới 1 triệu');
    await page.getByRole('dialog').getByRole('button', { name: 'Tìm sản phẩm', exact: true }).click();
    const budget = page.getByRole('button', { name: /Bỏ Dưới 1\.000\.000/ });
    await budget.click();
    await expect(budget).toHaveCount(0);
    await expect(page.getByLabel('Giá cao nhất')).toHaveValue('');
    await page.getByLabel('Giá thấp nhất').fill('500000');
    await page.getByLabel('Giá cao nhất').fill('200000');
    await page.getByRole('button', { name: 'Áp dụng khoảng giá' }).click();
    await expect(page.getByRole('alert')).toContainText('nhỏ hơn hoặc bằng');
    await page.setViewportSize({ width: 320, height: 720 });
    await page.goto('/tim-kiem');
    await page.getByRole('button', { name: 'Giá tăng dần' }).click();
    await page.getByRole('button', { name: 'Trang sau' }).click();
    await expect(page).toHaveURL(/sort=price_asc&page=2/);
    await page.reload();
    await expect(page.getByRole('navigation', { name: 'Phân trang sản phẩm' })).toContainText('2 /');
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(320);
  });

  test('Form validation, COD checkout, Seller fulfilment, and Admin delivery/COD/payout', async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 });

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
    await expect(page).toHaveURL('/gio-hang');
    await page.getByRole('button', { name: /Tiến hành đặt hàng/ }).click();
    await expect(page).toHaveURL('/thanh-toan');
    await page.getByRole('button', { name: 'Đặt hàng ngay' }).click();
    await expect(page).toHaveURL('/xac-nhan-don');
    await expect(page.getByText('Đặt hàng thành công!')).toBeVisible();
    const code = await page.locator('a[href^="/don-hang/"] span').first().innerText();
    expect(code).toMatch(/^BM-/);

    // Also test Simulated Online (Paid) checkout
    await page.goto('/san-pham/chuot-khong-day-cong-thai-hoc-silent');
    await page.getByRole('button', { name: 'Mua ngay' }).first().click();
    await page.getByRole('button', { name: /Tiến hành đặt hàng/ }).click();
    await page.getByText('Thanh toán trực tuyến (Mô phỏng)').click();
    await page.getByRole('button', { name: 'Đặt hàng ngay' }).click();
    await expect(page).toHaveURL('/xac-nhan-don');

    // Logout & Login as Seller 1 -> Fulfill order (Confirm -> Pack -> Handover)
    await page.getByLabel('Đăng xuất').click();
    await expect(page).toHaveURL('/');
    await page.goto('/dang-nhap');
    await page.getByRole('button', { name: 'Người bán' }).click();
    await page.getByRole('button', { name: 'Đăng nhập' }).click();
    await expect(page).toHaveURL('/kenh-nguoi-ban');

    await page.getByRole('button', { name: 'Đơn hàng' }).click();
    await page.getByLabel('Tìm mã đơn hàng').fill(code);
    await expect(page.getByText('1 đơn', { exact: true })).toBeVisible();
    await expect(page.getByText(code, { exact: true })).toBeVisible();
    await page.getByRole('button', { name: 'Xác nhận đơn' }).first().click();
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
    await expect(page.locator('.chart-bars button')).toHaveCount(7);
    await page.getByRole('button', { name: '30 ngày' }).click();
    await expect(page.locator('.chart-bars button')).toHaveCount(30);

    await page.getByRole('button', { name: 'Đơn & Mô phỏng' }).click();
    const filter = page.getByLabel('Tìm mã đơn hàng');
    await filter.fill(code);
    await expect(page.getByText('1 đơn', { exact: true })).toBeVisible();
    const order = page.locator('.bm-card', { hasText: code });
    const deliverBtn = order.getByRole('button', { name: 'Mô phỏng: Giao thành công' });
    await deliverBtn.click();
    await expect(deliverBtn).toHaveCount(0);
    const collect = order.getByRole('button', { name: 'Xác nhận thu COD' });
    await collect.click();
    await expect(collect).toHaveCount(0);
    await expect(order).toContainText('7 ngày');
    await expect(order.getByRole('button', { name: 'Quyết toán (Payout)' })).toHaveCount(0);
    await filter.fill('PAY001');
    const payCard = page.locator('.bm-card', { hasText: 'BM-20261125-PAY001' });
    const payout = payCard.getByRole('button', { name: 'Quyết toán (Payout)' });
    await payout.click();
    await expect(payCard).toBeVisible();
    await expect(payout).toHaveCount(0);
  });

  test('Failed payment never shows a successful checkout', async ({ page }) => {
    await page.goto('/dang-nhap');
    await page.getByRole('button', { name: 'Khách hàng' }).click();
    await page.getByRole('button', { name: 'Đăng nhập' }).click();
    await expect(page).toHaveURL('/');
    await page.goto('/san-pham/tai-nghe-bluetooth-chong-on-anc-icepod');
    await page.getByRole('button', { name: 'Mua ngay' }).first().click();
    await page.getByRole('button', { name: /Tiến hành đặt hàng/ }).click();
    await page.getByText('Thanh toán trực tuyến (Mô phỏng)').click();
    await page.getByText(/^Failed /).click();
    await page.getByRole('button', { name: 'Đặt hàng ngay' }).click();
    await expect(page.getByRole('heading', { name: 'Đơn hàng đã hủy' })).toBeVisible();
    await expect(page.getByText('Đặt hàng thành công!')).toHaveCount(0);
  });
});
