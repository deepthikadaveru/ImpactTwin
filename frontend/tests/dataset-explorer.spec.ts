import { expect, test } from '@playwright/test';

test.use({ channel: 'chrome', launchOptions: { args: ['--renderer-process-limit=1'] } });
const app = process.env.IMPACTTWIN_TEST_URL ?? 'http://127.0.0.1:5173/';
const api = `${process.env.IMPACTTWIN_TEST_API ?? 'http://localhost:8000'}/api/dataset-explorer`;

test('loads a saved real Dataset Explorer scenario in the existing Network Studio', async ({ page, request }, info) => {
  test.skip(process.env.IMPACTTWIN_VERIFY_DATASET !== '1', 'Requires the seeded local demonstration catalog');
  const results = await request.get(`${api}/scenarios`, { params: { node_count: 35, seed: 642, limit: 1 } });
  await expect(results).toBeOK();
  const { items } = await results.json();
  expect(items).toHaveLength(1);
  const preview = await request.get(`${api}/scenarios/${items[0].id}/preview`);
  await expect(preview).toBeOK();
  expect((await preview.json()).nodes).toHaveLength(35);
  const name = `Dataset Explorer 35-node example ${Date.now()}`;
  const saved = await request.post(`${api}/scenarios/${items[0].id}/projects`, { data: { name } });
  await expect(saved).toBeOK();

  await page.goto(app);
  await page.getByRole('navigation', { name: 'Main navigation' })
    .getByRole('button', { name: 'Network Studio' }).click();
  await page.getByRole('complementary', { name: 'Projects' })
    .getByRole('button', { name: `${name} Version 1` }).click();
  const activeFlows = new Intl.NumberFormat('en-US').format(items[0].active_flows);
  await expect(page.getByRole('region', { name: 'Configured network summary' })).toContainText(`${activeFlows} active flows`);
  await expect(page.getByLabel('Ordered archived route')).toBeVisible();
  await page.screenshot({ path: info.outputPath('catalog-scenario-in-studio.png'), fullPage: true });
});
