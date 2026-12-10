import { expect, test } from '@playwright/test';

test.use({ channel: 'chrome' });
const app = process.env.IMPACTTWIN_TEST_URL ?? 'http://127.0.0.1:5173/';

test('reviews recorded FRR routing, restores and separates measured RTT', async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 1440, height: 1050 });
  await page.goto(app);
  await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('button', { name: 'Lab evidence' }).click();
  await expect(page.getByRole('heading', { name: 'Lab intervention evidence' })).toBeVisible();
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
  await page.route('**/api/lab/trials', (route) => route.fulfill({ json: null }));
  await page.goto(app);
  await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('button', { name: 'Lab evidence' }).click();
  await expect(page.getByText('No automated trial evidence has been collected on this instance.')).toBeVisible();
  await page.unroute('**/api/lab/trials');
  await page.route('**/api/lab/trials', (route) => route.fulfill({ status: 503, json: { detail: 'Evidence offline' } }));
  await page.getByRole('button', { name: 'Refresh evidence' }).click();
  await expect(page.getByRole('alert')).toContainText('Evidence offline');
});

test('compares recorded failure and combined traffic evidence', async ({ page }, testInfo) => {
  await page.goto(app);
  await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('button', { name: 'Lab evidence' }).click();
  const trial = page.getByRole('combobox', { name: 'Trial', exact: true });
  await trial.selectOption({ label: '1 · R1–R2 link failure' });
  await page.getByRole('button', { name: 'Intervention', exact: true }).click();
  await expect(page.getByRole('status')).toContainText('administratively down at both ends');
  await expect(page.locator('[data-state=link-down]')).toHaveCount(1);
  await page.getByRole('button', { name: 'Restored', exact: true }).click();
  await expect(page.getByRole('region', { name: 'Route evidence' })).toContainText('Full baseline verified');
  await trial.selectOption({ label: '1 · Bandwidth cap and UDP demand' });
  await page.getByRole('button', { name: 'Intervention', exact: true }).click();
  await expect(page.getByRole('heading', { name: /receiver goodput and queue counters/ })).toBeVisible();
  await expect(page.getByText('R1 eth1 observed queue drops', { exact: true })).toBeVisible();
  await expect(page.getByText(/Prediction abstained/)).toBeVisible();
  await page.getByText('GNNet simulator validation evidence', { exact: true }).click();
  await expect(page.getByText(/archive coverage at/).first()).toBeVisible();
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: testInfo.outputPath('combined-workspace.png'), fullPage: true });
  await page.setViewportSize({ width: 390, height: 844 });
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: testInfo.outputPath('combined-mobile.png'), fullPage: true });
});
