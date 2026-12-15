import { expect, test } from '@playwright/test';
import type { GnnetDocument } from '../src/studioTypes';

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

test('forecasts a combined GNNet proposal through all four checkpoints and reveals its recorded baseline', async ({page, request}) => {
  test.skip(process.env.IMPACTTWIN_VERIFY_LOCAL_MODELS !== '1' || process.env.IMPACTTWIN_VERIFY_DATASET !== '1',
    'Requires the approved catalog and the four local checkpoints.');
  const api = process.env.IMPACTTWIN_TEST_API ?? 'http://localhost:8000';
  // Approved 25-router quiet training catalog scenario also used in the bounded CPU verification.
  const id = '7179d40327bc342cdc10ba4286bbd336d108da8f3abf83795bd7005ab4e12731';
  const response = await request.get(`${api}/api/dataset-explorer/scenarios/${id}`);
  await expect(response).toBeOK();
  const {document}: {document: GnnetDocument} = await response.json();
  const active = document.flows.find(flow => flow.offered_rate > 0 && flow.route.length >= 3)!;
  const failure = JSON.stringify(active.route.slice(0, 2));
  const link = document.links.find(row => row.forward.bandwidth >= 20_000
    && JSON.stringify([row.source, row.target]) !== failure)!;
  await page.goto(app);
  await page.getByRole('navigation', {name: 'Main navigation'}).getByRole('button', {name: 'Studio', exact: true}).click();
  await page.getByRole('button', {name: /GNNet research/}).click();
  await page.getByLabel('Search', {exact: true}).fill(id);
  await page.getByRole('button', {name: 'Open experiment', exact: true}).click();
  const dock = page.locator('aside.rc-edit-dock');
  await dock.getByLabel('Direction').selectOption(JSON.stringify([link.source, link.target]));
  await dock.getByLabel('Capacity · native units').fill(String(link.forward.bandwidth * .8));
  await dock.getByRole('button', {name: 'Traffic', exact: true}).click();
  await dock.getByRole('combobox', {name: 'Flow', exact: true})
    .selectOption({value: JSON.stringify([active.route[0], active.route.at(-1)])});
  await dock.getByLabel('Offered rate · native units').fill(String(active.offered_rate * 1.15));
  await dock.getByRole('button', {name: 'Failure', exact: true}).click();
  await dock.getByLabel('Direction').selectOption(failure);
  await dock.getByRole('button', {name: 'Disconnect direction'}).click();
  await expect(page.getByText('Pending changes (3)')).toBeVisible();
  await dock.getByRole('button', {name: 'Forecast proposal'}).click();
  await expect(page.getByText(/600 matched flows · 600 original active/)).toBeVisible({timeout: 20000});
  for (const model of ['GraphSAGE', 'ChebNet', 'ResGatedGCN', 'GraphTransformer'])
    await expect(page.getByRole('row', {name: new RegExp(`^${model} · delay `)})).toBeVisible();
  await page.getByRole('navigation', {name: 'Network workflow'}).getByRole('button', {name: /Verify · Digital Twin/}).click();
  await page.getByRole('button', {name: 'Show recorded baseline outcomes'}).click();
  await expect(page.getByRole('columnheader', {name: 'Baseline MAE'})).toBeVisible();
  await expect(page.getByText(/No measured proposal delta is available/)).toBeVisible();
});
