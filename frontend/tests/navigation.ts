import type { Page } from '@playwright/test';

export function openDesigner(page: Page) {
  return page.getByLabel('Your work', { exact: true }).selectOption('Network Designer');
}

export async function openWorkflow(page: Page, step: 'What-If Analysis' | 'Digital Twin') {
  const flow = page.getByRole('navigation', { name: 'Network workflow' });
  if (!await flow.isVisible())
    await page.getByRole('navigation', { name: 'Main navigation' }).getByRole('button', { name: 'Studio', exact: true }).click();
  await flow.getByRole('button', { name: new RegExp(step) }).click();
}
