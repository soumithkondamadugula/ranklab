import {expect, test} from '@playwright/test';
import {openDemo, presetTitles, ready, runButton, trackErrors} from './helpers.mjs';

test('all presets, both methods and confidence details work on the public surface', async ({page}) => {
  const errors = trackErrors(page);
  await openDemo(page);
  for (const [index, preset] of presetTitles.entries()) {
    await page.getByRole('button', {name: preset, exact: true}).click();
    await ready(page);
    await expect(page.getByRole('button', {name: preset, exact: true})).toHaveAttribute('aria-pressed', 'true');
    await expect(page.getByRole('textbox', {name: 'Alternative 1', exact: true})).toHaveValue(
      ['Education company', 'Gridline Energy', 'Improve onboarding'][index]
    );
  }
  const method = page.getByRole('button', {name: 'Anchored TOPSIS', exact: true});
  await method.click();
  await expect(method).toHaveAttribute('aria-pressed', 'true');
  const rank = page.getByRole('table', {name: 'Rank distribution'}).getByRole('button').first();
  await rank.click();
  await expect(page.locator('#cell-detail')).toContainText(/95% Monte Carlo interval.*SE.*pp/);
  await page.getByText('Pairwise comparisons', {exact: true}).click();
  await page.getByRole('table', {name: 'Pairwise win share'}).getByRole('button').first().click();
  await expect(page.locator('details small').last()).toContainText(/95% Monte Carlo interval.*SE.*pp/);
  await page.getByRole('spinbutton', {name: 'Draws'}).fill('1');
  await runButton(page).click();
  await ready(page, '1 draw · seed 42');
  await expect(page.getByText(/95% MC interval 0.0%–100.0% · SE unavailable/)).toHaveCount(2);
  expect(errors).toEqual([]);
});
