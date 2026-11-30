import {expect} from '@playwright/test';

export const presetTitles = ['Sponsorship selection', 'Startup evaluation', 'Business prioritization'];

export async function ready(page, metadata) {
  await expect(page.locator('#status')).toHaveText('Simulation complete.', {timeout: 30_000});
  await expect(page.locator('#results')).toHaveAttribute('aria-busy', 'false');
  if (metadata) await expect(page.locator('#run-meta')).toHaveText(metadata);
}

export async function openDemo(page) {
  await page.goto('/');
  await ready(page, '10,000 draws · seed 42');
}

export function trackErrors(page) {
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('console', message => {
    if (message.type() === 'error') errors.push(message.text());
  });
  return errors;
}

export function runButton(page) {
  return page.getByRole('button', {name: 'Run simulation', exact: true});
}
