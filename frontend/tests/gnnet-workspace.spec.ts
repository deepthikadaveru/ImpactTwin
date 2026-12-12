import { expect, test } from '@playwright/test';

test.use({ channel: 'chrome', launchOptions: { args: ['--renderer-process-limit=1'] } });
const app = process.env.IMPACTTWIN_TEST_URL ?? 'http://127.0.0.1:5173/';

test('opens actual GNNet configuration, reviews an explicit route and preserves a project copy', async ({ page }, info) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto(app);
  const library = page.getByRole('region', { name: 'GNNet examples' });
  await expect(library.getByRole('img', { name: 'Topology from the GNNet configuration' })).toHaveCount(4);
  await page.screenshot({ path: info.outputPath('gnnet-library-desktop.png'), fullPage: true });
  await library.getByRole('button', { name: /Find a bottleneck/ }).click();
  await expect(page.getByRole('region', { name: 'Configured network summary' })).toContainText('600 active flows');
  await expect(page.getByLabel('Ordered archived route')).toContainText('0');
  await page.getByRole('button', { name: 'Inspect peak load' }).click();
  const input = page.getByLabel('Proposed capacity (GNNet units)');
  await input.fill(String(Number(await input.inputValue()) / 2));
  await page.getByRole('button', { name: 'Compare capacity' }).click();
  const comparison = page.getByRole('region', { name: 'Capacity comparison' });
  await expect(comparison).toContainText('124.9%');
  await expect(comparison).toContainText('249.8%');
  await comparison.getByText('Inspect affected flows').click();
  await comparison.getByRole('button', { name: /\d+ → \d+/ }).first().click();
  await expect(page.getByLabel('Ordered archived route')).toBeVisible();
  await page.screenshot({ path: info.outputPath('gnnet-route-review-desktop.png'), fullPage: true });
  await page.getByRole('button', { name: 'Copy to my projects' }).click();
  await expect(page.getByRole('heading', { name: /Find a bottleneck copy/ })).toBeVisible();
  await page.reload();
  await page.getByRole('region', { name: 'Recently opened projects' }).getByRole('button', { name: /Find a bottleneck copy/ }).click();
  await expect(page.getByRole('region', { name: 'Configured network summary' })).toContainText('600 active flows');
  await page.getByRole('button', { name: 'Inspect peak load' }).click();
  await input.fill(String(Number(await input.inputValue()) / 2));
  await page.getByRole('button', { name: 'Compare capacity' }).click();
  await comparison.getByRole('button', { name: 'Save proposed capacity' }).click();
  await expect(page.getByText('Saved version 2.', { exact: true })).toBeVisible();
  await expect(page.getByRole('region', { name: 'Configured network summary' })).toContainText('249.8%');
});

test('returns real provisional checkpoint estimates for a supported change', async ({ page }, info) => {
  test.skip(process.env.IMPACTTWIN_VERIFY_LOCAL_MODELS !== '1', 'Requires local checkpoint files and RAM headroom');
  await page.goto(app);
  await page.getByRole('button', { name: /Open 25-node · Explore a route/ }).click();
  await page.getByRole('button', { name: 'Inspect peak load' }).click();
  await page.getByLabel('Proposed capacity (GNNet units)').fill('27500');
  await page.getByRole('button', { name: 'Compare capacity' }).click();
  const comparison = page.getByRole('region', { name: 'Capacity comparison' });
  await comparison.getByRole('button', { name: 'Estimate selected flow' }).click();
  await expect(comparison.getByRole('row')).toHaveCount(13, { timeout: 20_000 });
  await comparison.screenshot({ path: info.outputPath('gnnet-provisional-estimates.png') });
});

test('keeps the catalogue and 50-node workspace usable on a narrow screen', async ({ page }, info) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(app);
  await page.getByLabel('Network size').selectOption('50');
  await page.getByRole('button', { name: /Inspect a larger network/ }).click();
  await expect(page.getByRole('region', { name: 'Configured network summary' })).toContainText('2,450 active flows');
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  await page.screenshot({ path: info.outputPath('gnnet-workspace-mobile.png'), fullPage: true });
});
