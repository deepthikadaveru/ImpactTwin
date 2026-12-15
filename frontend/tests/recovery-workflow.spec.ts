import { expect, test } from '@playwright/test';

test.use({ channel: 'chrome', launchOptions: { args: ['--renderer-process-limit=1'] } });
const app = process.env.IMPACTTWIN_TEST_URL ?? 'http://127.0.0.1:5173/';

test('creates a connected network from the blank canvas and reopens its saved configuration', async ({ page }) => {
  await page.goto(app);
  await page.getByRole('button', { name: /Create.*Build a topology/ }).click();
  const name = 'Recovery canvas ' + Date.now();
  await page.getByLabel('Network name').fill(name);
  const canvas = page.locator('svg[aria-label="Network building canvas"]');
  await canvas.click({ position: {x: 100, y: 100} });
  await canvas.click({ position: {x: 235, y: 160} });
  await page.getByRole('button', { name: 'Connect', exact: true }).click();
  await canvas.getByRole('button', { name: 'R1', exact: true }).click();
  await canvas.getByRole('button', { name: 'R2', exact: true }).click();
  await page.getByRole('button', { name: 'Set traffic' }).click();
  await page.getByRole('button', { name: 'Open experiment' }).click();
  await expect(page.getByRole('heading', { name, exact: true })).toBeVisible();
  await page.getByLabel('Your work').selectOption('My Projects');
  await page.getByRole('button', { name: new RegExp(name) }).click();
  await expect(page.getByRole('heading', { name, exact: true })).toBeVisible();
  await expect(page.getByRole('region', { name: 'Topology canvas' })).toContainText('2 devices · 1 connection');
});

test('imports the lab baseline, exercises eight edit modes and compares the actual receiver receipt', async ({ page }) => {
  const baseline = process.env.IMPACTTWIN_PAIRED_BASELINE ?? '';
  const receipt = process.env.IMPACTTWIN_PAIRED_RECEIPT ?? '';
  test.skip(!baseline || !receipt, 'The real isolated FRRouting fixture must have completed first.');
  await page.goto(app);
  await page.getByRole('button', { name: /Import.*Bring your existing network/ }).click();
  await page.getByLabel('Choose file').setInputFiles(baseline);
  const modes = page.locator('[aria-label="Choose what to change"]');
  const mode = (name: string) => modes.getByRole('button', { name, exact: true });
  await expect(modes.getByRole('button')).toHaveCount(8);
  const inspector = page.locator('aside.pg-controls');
  await mode('Routing').click();
  await inspector.getByRole('slider', { name: /Routing cost/ }).press('ArrowRight');
  await page.getByRole('button', { name: 'Undo', exact: true }).click();
  await mode('Queues').click();
  await inspector.getByRole('button', { name: /Advance one step/ }).click();
  await expect(inspector).toContainText('Step 1');
  await mode('Packet loss').click();
  await inspector.getByRole('button', { name: /Advance one step/ }).click();
  await expect(inspector).toContainText('Step 2');
  await mode('Resilience').click();
  const link = inspector.getByRole('button', { name: /R1 ↔ R3 Disconnect/ });
  await link.click();
  await inspector.getByRole('button', { name: /R1 ↔ R3 Restore/ }).click();
  await mode('Custom').click();
  await expect(inspector.getByText('Failure and recovery', { exact: true })).toBeVisible();

  await mode('Capacity').click();
  await inspector.getByLabel('Connection').selectOption('l1');
  await inspector.getByText('Directional capacity', { exact: true }).click();
  const forward = inspector.getByRole('slider', { name: /^Forward capacity/ });
  await forward.press('Home');
  await forward.press('ArrowRight');
  await mode('Traffic').click();
  const offer = inspector.getByRole('slider', { name: /^R1 → R3/ });
  for (let i = 0; i < 3; i++) await offer.press('ArrowRight');
  await mode('Topology').click();
  await inspector.getByLabel('Connection').selectOption('l3');
  await inspector.getByRole('button', { name: 'Remove selected connection' }).click();

  await page.getByLabel('Traffic duration (seconds)').fill('2');
  await page.getByRole('button', { name: 'Run before & after' }).click();
  await expect(page.getByRole('row', { name: /Generated packets/ })).toBeVisible();
  await page.getByLabel('Import FRRouting receiver receipt').setInputFiles(receipt);
  const result = page.getByRole('region', { name: 'Imported FRRouting receiver evidence' });
  await expect(result).toContainText('Both configuration fingerprints match');
  await expect(result).toContainText('Packet-twin versus FRR loss-change MAE');
  await mode('Capacity').click();
  await inspector.getByRole('slider', { name: /Capacity in both directions/ }).press('ArrowRight');
  await expect(result).toHaveCount(0);
});
