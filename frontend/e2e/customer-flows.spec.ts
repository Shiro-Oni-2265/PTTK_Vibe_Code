import { expect, test } from '@playwright/test';

test('AI search does not override a subsequent keyword search', async ({ page }) => {
  await page.goto('/');
  await page.getByLabel('Tìm kiếm bằng giọng nói').click();
  await page.locator('textarea').fill('tai nghe');
  await page.getByRole('button', { name: 'Tìm với AI' }).click();
  await expect(page.getByText(/Tai nghe Bluetooth chống ồn chủ động/).first()).toBeVisible();
  const box = page.getByRole('searchbox', { name: 'Tìm kiếm sản phẩm' });
  await box.fill('chuột');
  const results = page.waitForResponse(r => r.request().method() === 'GET' &&
    new URL(r.url()).pathname === '/api/v1/search' && new URL(r.url()).searchParams.get('q') === 'chuột');
  await box.press('Enter');
  expect((await (await results).json()).items[0].name.toLowerCase()).toContain('chuột');
  await expect(page.getByText(/Chuột không dây công thái học/i).first()).toBeVisible();
});

test('guest buy now, failed payment, retry keeping order code/amount/stock, and pending reconciliation', async ({ page }) => {
  const slug = 'chuot-khong-day-cong-thai-hoc-silent';
  const beforeProd = await (await page.request.get(`/api/v1/products/${slug}`)).json();
  const initialStock: number = beforeProd.total_stock;

  await page.goto(`/san-pham/${slug}`);
  await page.getByRole('button', { name: 'Mua ngay' }).first().click();
  await page.getByRole('button', { name: 'Khách hàng' }).click();
  await page.getByRole('button', { name: 'Đăng nhập' }).click();
  await expect(page).toHaveURL(/\/thanh-toan\?buy=/);

  // 1. Place order with simulated online payment failure -> stock released back, order pending_payment
  await page.getByText('Thanh toán trực tuyến (Mô phỏng)').click();
  await page.getByRole('button', { name: /Failed/ }).click();
  const failedCreateResp = page.waitForResponse(r => r.url().endsWith('/api/v1/checkout') && r.status() === 201);
  await page.getByRole('button', { name: 'Đặt hàng ngay' }).click();
  const [failedOrder] = await (await failedCreateResp).json();

  await expect(page.getByRole('heading', { name: 'Thanh toán thất bại' })).toBeVisible();
  await expect(page.getByText(failedOrder.order_code)).toBeVisible();
  const stockAfterFail = (await (await page.request.get(`/api/v1/products/${slug}`)).json()).total_stock;
  expect(stockAfterFail).toBe(initialStock);

  // 2. Retry payment directly on the existing order -> keeps exact same order_code & total_amount, increments attempt_number, reserves stock
  await page.getByRole('button', { name: /Paid \(Thành công\)/ }).click();
  const retryResp = page.waitForResponse(
    r => r.url().endsWith(`/api/v1/orders/${failedOrder.id}/payments/retry`) && r.status() === 200
  );
  await page.getByRole('button', { name: 'Thanh toán lại' }).click();
  const retriedOrder = await (await retryResp).json();

  expect(retriedOrder.id).toBe(failedOrder.id);
  expect(retriedOrder.order_code).toBe(failedOrder.order_code);
  expect(retriedOrder.total_amount).toBe(failedOrder.total_amount);
  expect(retriedOrder.order_status).toBe('placed');
  expect(retriedOrder.payment_status).toBe('paid');
  expect(retriedOrder.payment_attempts).toHaveLength(2);
  await expect(page.getByRole('heading', { name: 'Đặt hàng thành công!' })).toBeVisible();
  const stockAfterRetryPaid = (await (await page.request.get(`/api/v1/products/${slug}`)).json()).total_stock;
  expect(stockAfterRetryPaid).toBe(initialStock - 1);

  // 3. Unknown payment scenario -> awaiting reconciliation, retry button blocked/hidden, stock held
  await page.goto(`/san-pham/${slug}`);
  await page.getByRole('button', { name: 'Mua ngay' }).first().click();
  await expect(page).toHaveURL(/\/thanh-toan\?buy=/);
  await page.getByText('Thanh toán trực tuyến (Mô phỏng)').click();
  await page.getByRole('button', { name: /Unknown/ }).click();
  await page.getByRole('button', { name: 'Đặt hàng ngay' }).click();
  await expect(page.getByRole('heading', { name: 'Đang xác minh thanh toán' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Thanh toán lại' })).toHaveCount(0);
  const stockAfterUnknown = (await (await page.request.get(`/api/v1/products/${slug}`)).json()).total_stock;
  expect(stockAfterUnknown).toBe(initialStock - 2);
});

test('AI search clarification prompt preserves budget context on follow-up refinement', async ({ page }) => {
  await page.goto('/');
  await page.getByLabel('Tìm kiếm bằng giọng nói').click();
  await page.locator('#intent-text').fill('tư vấn mua đồ dưới 500k');
  await page.getByRole('button', { name: 'Tìm với AI' }).click();

  await expect(page.getByText(/AI cần làm rõ thêm:/)).toBeVisible();
  await expect(page.getByText('Dưới 500.000₫')).toBeVisible();

  await page.locator('#clarify-followup').fill('áo khoác');
  await page.getByRole('button', { name: 'Cập nhật & Tiếp tục tìm' }).click();

  await expect(page).toHaveURL(/\/tim-kiem\?.*max_price=500000/);
  await expect(page.getByText('Dưới 500.000₫')).toBeVisible();
});

test('Seller primary image & price delta, Admin entity audit lookup, and Customer review edit', async ({ page }) => {
  test.setTimeout(120_000);
  await page.setViewportSize({ width: 1440, height: 900 });

  const signIn = async (role: string, destination: string) => {
    const logoutBtn = page.getByLabel('Đăng xuất');
    if ((await logoutBtn.count()) > 0) {
      await logoutBtn.click();
      await expect(page).toHaveURL('/');
    }
    await page.goto('/dang-nhap');
    await page.getByRole('button', { name: role, exact: true }).click();
    await page.getByRole('button', { name: 'Đăng nhập' }).click();
    await expect(page).toHaveURL(destination);
  };

  // 1. Seller marks primary image (OP-04), updates SKU price (OP-05), and views signed price_change delta (OP-09)
  await signIn('Người bán', '/kenh-nguoi-ban');
  await page.getByRole('button', { name: 'Sản phẩm và tồn kho', exact: true }).click();
  const prodCard = page.locator('article').filter({ hasText: 'Bàn phím cơ không dây 75%' }).first();
  await expect(prodCard).toBeVisible();

  const markPrimaryBtn = prodCard.getByRole('button', { name: 'Đặt làm ảnh đại diện' }).first();
  await markPrimaryBtn.click();
  await expect(page.getByText('Đã cập nhật ảnh đại diện sản phẩm.')).toBeVisible();

  await prodCard.getByRole('button', { name: 'Cập nhật giá' }).first().click();
  const priceInput = prodCard.locator('input[name="price"]');
  const oldVal = Number(await priceInput.inputValue());
  const nextVal = Math.max(50_000, oldVal - 10_000);
  await priceInput.fill(String(nextVal));
  await prodCard.getByRole('button', { name: 'Lưu giá bán' }).click();
  await expect(page.getByText('Đã cập nhật giá bán và trạng thái SKU.')).toBeVisible();

  await prodCard.getByRole('button', { name: 'Xem lịch sử giá/tồn' }).first().click();
  await expect(prodCard.getByText(/-10\.000\s*₫/)).toBeVisible();

  // 2. Customer buys product online, Seller hands over, Admin delivers & inspects per-order audit log (OP-29)
  const slug = 'chuot-khong-day-cong-thai-hoc-silent';
  await signIn('Khách hàng', '/');
  await page.goto(`/san-pham/${slug}`);
  await page.getByRole('button', { name: 'Mua ngay' }).first().click();
  await expect(page).toHaveURL(/\/thanh-toan\?buy=/);
  await page.getByText('Thanh toán trực tuyến (Mô phỏng)').click();
  const createResp = page.waitForResponse(r => r.url().endsWith('/api/v1/checkout') && r.status() === 201);
  await page.getByRole('button', { name: 'Đặt hàng ngay' }).click();
  const [ord] = await (await createResp).json();
  await expect(page.getByText('Còn phải thanh toán / thu hộ')).toBeVisible();

  await signIn('Người bán', '/kenh-nguoi-ban');
  await page.getByRole('button', { name: 'Đơn hàng', exact: true }).click();
  await page.getByLabel('Tìm đơn hàng').fill(ord.order_code);
  const sellerOrder = page.locator('article').filter({ hasText: ord.order_code });
  await sellerOrder.getByRole('button', { name: 'Xác nhận đơn' }).click();
  await sellerOrder.getByRole('button', { name: 'Chuẩn bị / Đóng gói' }).click();
  await sellerOrder.getByRole('button', { name: 'Bàn giao vận chuyển' }).click();

  await signIn('Quản trị', '/quan-tri');
  await page.getByRole('button', { name: 'Đơn & Mô phỏng' }).click();
  await page.getByLabel('Tìm đơn hàng').fill(ord.order_code);
  await page.getByRole('button', { name: 'Mô phỏng: Giao thành công' }).first().click();
  await page.getByRole('button', { name: `Xem nhật ký đơn #${ord.id}` }).click();
  await expect(page.getByLabel('ID đối tượng')).toHaveValue(String(ord.id));
  await expect(page.getByText(`order #${ord.id}`).first()).toBeVisible();

  // 3. Customer creates review then edits review (OP-25) -> updates order detail & product detail page
  await signIn('Khách hàng', '/');
  await page.goto(`/don-hang/${ord.id}`);
  await page.getByRole('button', { name: 'Đánh giá' }).click();
  await page.getByRole('button', { name: '3 sao' }).click();
  await page.getByPlaceholder(/Chia sẻ trải nghiệm thực tế/).fill('Hình ảnh webcam tạm ổn lúc mới cắm.');
  await page.getByRole('button', { name: 'Gửi đánh giá' }).click();
  await expect(page.getByText('Cảm ơn bạn đã gửi đánh giá.')).toBeVisible();

  await page.getByRole('button', { name: 'Sửa đánh giá' }).click();
  await expect(page.getByPlaceholder(/Chia sẻ trải nghiệm thực tế/)).toHaveValue('Hình ảnh webcam tạm ổn lúc mới cắm.');
  await page.getByRole('button', { name: '5 sao' }).click();
  await page.getByPlaceholder(/Chia sẻ trải nghiệm thực tế/).fill('Sau khi chỉnh ánh sáng webcam nét căng 60fps!');
  await page.getByRole('button', { name: 'Lưu chỉnh sửa đánh giá' }).click();
  await expect(page.getByText('Đã cập nhật đánh giá sản phẩm.')).toBeVisible();
  await expect(page.getByText(/Đã đánh giá \(5★\) · Đã chỉnh sửa/)).toBeVisible();

  await page.goto(`/san-pham/${slug}`);
  await expect(page.getByText('Sau khi chỉnh ánh sáng webcam nét căng 60fps!')).toBeVisible();
  await expect(page.getByText(/Đã chỉnh sửa/)).toBeVisible();
});

