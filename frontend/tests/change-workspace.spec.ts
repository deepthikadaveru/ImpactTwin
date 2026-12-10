import { expect, test } from '@playwright/test';

test.use({ channel: 'chrome' });

test('reviews recorded FRR routing, restores and separates measured RTT', async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 1440, height: 1050 });
  await page.goto('http://127.0.0.1:5173/');
  await page.getByRole('button', { name: 'Digital twin', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'OSPF cost and sham trials' })).toBeVisible();
  await expect(page.getByRole('img', { name: /Selected route through the five-router lab/ })).toBeVisible();
  await page.getByRole('combobox', { name: 'Trial', exact: true }).selectOption({ label: '1 · Raise R1 eth1 cost' });
  const inspector = page.getByRole('region', { name: 'Route evidence' });
  await expect(inspector).toContainText('10.0.12.2, 10.0.13.2');
  await page.getByRole('button', { name: 'Intervention', exact: true }).focus();
  await page.keyboard.press('Enter');
  await expect(inspector).toContainText('2 → 1 installed next hops');
  await expect(inspector).not.toContainText('10.0.12.2, 10.0.13.2');
  await expect(page.getByRole('img', { name: /Measured ICMP RTT samples/ })).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath('route-comparison-desktop.png'), fullPage: true });
  await page.getByRole('button', { name: 'Restored', exact: true }).click();
  await expect(inspector).toContainText('10.0.12.2, 10.0.13.2');
  await expect(inspector).toContainText('Full baseline verified');
  await page.getByRole('combobox', { name: 'Directed route' }).selectOption('r2:r5');
  await expect(page.getByText('No phased ICMP measurements for the selected route.')).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole('combobox', { name: 'Directed route' }).selectOption('r1:r5');
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  await page.screenshot({ path: testInfo.outputPath('route-restored-mobile.png'), fullPage: true });
});

test('handles missing evidence and a failed request without inventing metrics', async ({ page }) => {
  await page.route('**/api/lab/cost-trials', (route) => route.fulfill({ json: null }));
  await page.goto('http://127.0.0.1:5173/');
  await page.getByRole('button', { name: 'Digital twin', exact: true }).click();
  await expect(page.getByText('No automated trial evidence has been collected on this instance.')).toBeVisible();
  await page.unroute('**/api/lab/cost-trials');
  await page.route('**/api/lab/cost-trials', (route) => route.fulfill({ status: 503, json: { detail: 'Evidence offline' } }));
  await page.getByRole('button', { name: 'Refresh evidence' }).click();
  await expect(page.getByRole('alert')).toContainText('Evidence offline');
});
