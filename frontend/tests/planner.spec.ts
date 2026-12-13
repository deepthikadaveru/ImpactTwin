import { expect, test } from '@playwright/test';

test.use({ channel: 'chrome' });
const app = process.env.IMPACTTWIN_TEST_URL ?? 'http://127.0.0.1:5173/';

test('a first visit leads from baseline through a cost proposal to matched evidence', async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto(app);
  await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('button', { name: 'Network Studio' }).click();
  await page.getByRole('button', { name: 'Open lab example' }).click();
  await page.getByRole('button', { name: 'Open verified lab planner' }).click();
  await expect(page.getByRole('heading', { name: 'Plan a network change' })).toBeVisible();
  await expect(page.getByText('Saved FRR startup configuration')).toBeVisible();
  await expect(page.getByLabel('Proposed OSPF cost')).toHaveValue('50');
  await page.screenshot({ path: testInfo.outputPath('plan-before.png'), fullPage: true });
  await page.getByRole('button', { name: 'Review impact', exact: true }).click();
  const impact = page.getByRole('region', { name: 'Impact and risks' });
  await expect(impact).toBeFocused();
  await expect(impact).toContainText('lose next-hop choices');
  await expect(impact).toContainText('Unavailable for this network');
  await expect(impact).toContainText('Next routers R2, R3');
  await expect(impact).toContainText('Next routers R3');
  await expect(page.getByText(/isolated lab trial matched/)).toBeVisible();
  await page.getByText('How to validate a new proposal', { exact: true }).click();
  await page.getByRole('button', { name: 'Prepare lab validation command' }).click();
  await expect(page.locator('pre.validation-command')).toContainText('--mode ospf_cost_change');
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: testInfo.outputPath('plan-reviewed-desktop.png'), fullPage: true });
  await page.getByRole('button', { name: 'Open matching lab trial' }).click();
  await expect(page.getByRole('heading', { level: 1, name: 'Lab evidence' })).toBeVisible();
  await expect(page.getByRole('combobox', { name: 'Trial' }).locator('option:checked')).toContainText('Raise R1 eth1 cost');
  await page.getByRole('button', { name: 'Return to plan' }).click();
  await expect(impact).toBeVisible();
});

test('a bridge failure shows outage and a retaining-link alternative on mobile', async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(app);
  await page.getByRole('button', { name: 'Plan a change' }).click();
  await page.getByLabel('Change type').selectOption('failure');
  await page.getByLabel('Physical link').selectOption('r4-r5');
  await page.getByRole('button', { name: 'Review impact', exact: true }).click();
  await expect(page.getByText('8 directed paths lose reachability')).toBeVisible();
  await expect(page.getByText('No verified lab recording matches this proposal.')).toBeVisible();
  await page.getByRole('button', { name: /Keep the link up and raise outgoing cost/ }).click();
  await expect(page.getByText(/Alternative selected. 0 unreachable directed routes/)).toBeVisible();
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: testInfo.outputPath('plan-mobile-alternative.png'), fullPage: true });
});

test('bandwidth compares declared demand and clears results after editing', async ({ page }) => {
  await page.goto(app);
  await page.getByRole('button', { name: 'Plan a change' }).click();
  await page.getByLabel('Change type').selectOption('bandwidth');
  await page.getByRole('button', { name: 'Review impact', exact: true }).click();
  await expect(page.getByText(/Declared demand is 400% of the cap/)).toBeVisible();
  await expect(page.getByText(/isolated lab trial matched/)).toBeVisible();
  await page.getByRole('button', { name: 'Set cap to the declared offer (8 Mb/s)' }).click();
  await expect(page.getByText(/Declared demand is 100% of the cap/)).toBeVisible();
  await page.getByLabel('Cap (Mb/s)').fill('3');
  await expect(page.getByRole('region', { name: 'Impact and risks' })).toHaveCount(0);
  await page.getByRole('button', { name: 'Review impact', exact: true }).click();
  await expect(page.getByText('No verified lab recording matches this proposal.')).toBeVisible();
});

test('research details stay behind disclosure and the active plan stays available', async ({ page }) => {
  await page.goto(app);
  await page.getByRole('button', { name: 'Plan a change' }).click();
  await page.getByLabel('Proposed OSPF cost').fill('35');
  const nav = page.getByRole('navigation', { name: 'Main navigation' });
  await nav.getByRole('button', { name: 'Research & audit' }).click();
  await expect(page.getByRole('heading', { level: 1, name: 'Research & audit' })).toBeVisible();
  await expect(page.getByRole('region', { name: 'Matched GNNet campaign' })).toContainText('Seed 20261212');
  await expect(page.getByRole('columnheader', { name: 'Checkpoint architecture' })).not.toBeVisible();
  await page.getByText('Candidate architectures and validation statistics', { exact: true }).click();
  await expect(page.getByRole('columnheader', { name: 'Checkpoint architecture' })).toBeVisible();
  await page.getByText('Checkpoint progress', { exact: true }).click();
  await expect(page.getByRole('columnheader', { name: 'Distinct paths' })).toBeVisible();
  await nav.getByRole('button', { name: 'Plan a change' }).click();
  await expect(page.getByLabel('Proposed OSPF cost')).toHaveValue('35');
});
