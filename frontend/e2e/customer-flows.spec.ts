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

test('guest buy now, failed payment, retry and pending reconciliation', async ({ page }) => {
  await page.goto('/san-pham/chuot-khong-day-cong-thai-hoc-silent');
  await page.getByRole('button', { name: 'Mua ngay' }).first().click();
  await page.getByRole('button', { name: 'Khách hàng' }).click();
  await page.getByRole('button', { name: 'Đăng nhập' }).click();
  await expect(page).toHaveURL(/\/thanh-toan\?buy=/);
  const direct = page.url();
  for (const scenario of ['Failed', 'Unknown']) {
    await page.getByText('Thanh toán trực tuyến (Mô phỏng)').click();
    await page.getByRole('button', { name: new RegExp(scenario) }).click();
    await page.getByRole('button', { name: 'Đặt hàng ngay' }).click();
    await expect(page.getByRole('heading', {
      name: scenario === 'Failed' ? 'Thanh toán thất bại' : 'Đang xác minh thanh toán',
    })).toBeVisible();
    const retry = page.getByRole('link', { name: 'Thử thanh toán lại' });
    if (scenario === 'Failed') {
      await retry.click();
      expect(decodeURIComponent(page.url())).toEqual(decodeURIComponent(direct));
    } else {
      await expect(retry).toHaveCount(0);
    }
  }
});
