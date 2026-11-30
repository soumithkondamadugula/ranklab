import AxeBuilder from '@axe-core/playwright';
import {expect, test} from '@playwright/test';
import {openDemo, ready, runButton, trackErrors} from './helpers.mjs';

const alternative = (page, i) => page.getByRole('textbox', {name: 'Alternative ' + i, exact: true});
const criterion = (page, j) => page.getByRole('textbox', {name: 'Criterion ' + j, exact: true});
const utility = (page, i, j) => page.getByRole('spinbutton', {
  name: 'Utility for alternative ' + i + ', criterion ' + j, exact: true,
});
const weight = (page, j) => page.getByRole('spinbutton', {name: 'Weight for criterion ' + j, exact: true});

for (const [name, width, height, stacked] of [
  ['desktop', 1440, 1000, false], ['tablet', 768, 1024, true], ['mobile', 390, 844, true],
]) {
  test(name + ' fits the viewport and exposes every statistical result', async ({page}) => {
    await page.setViewportSize({width, height});
    await openDemo(page);
    const form = await page.locator('.inputs').boundingBox();
    const results = await page.locator('.results').boundingBox();
    expect(results.y > form.y).toBe(stacked);
    expect(results.x > form.x).toBe(!stacked);
    const widths = await page.evaluate(() => [document.documentElement.scrollWidth, window.innerWidth]);
    expect(widths[0]).toBe(widths[1]);
    for (const line of await page.locator('.metric small').all()) {
      await expect(line).toBeVisible();
      expect(await line.evaluate(el => el.scrollWidth <= el.clientWidth + 1)).toBe(true);
    }
    const columns = page.getByRole('region', {name: 'Rank distribution columns'});
    const lastRank = columns.getByRole('button').last();
    await lastRank.click();
    await expect(page.locator('#cell-detail')).toContainText('Monte Carlo interval');
    const bounds = await lastRank.boundingBox();
    expect(bounds.x + bounds.width).toBeLessThanOrEqual(width);
  });
}

test('add, rename, edit and remove alternatives and criteria', async ({page}) => {
  await openDemo(page);
  await page.getByRole('button', {name: '+ Alternative', exact: true}).click();
  await expect(alternative(page, 5)).toBeFocused();
  await alternative(page, 5).fill('Pilot sponsor');
  await page.getByRole('button', {name: '+ Criterion', exact: true}).click();
  await expect(criterion(page, 4)).toBeFocused();
  await criterion(page, 4).fill('Timing');
  await weight(page, 4).fill('1');
  await utility(page, 5, 4).fill('0.89');
  await expect(utility(page, 5, 4)).toHaveAccessibleDescription('Pilot sponsor Timing');
  await runButton(page).click();
  await ready(page);
  await expect(page.getByRole('rowheader', {name: 'Pilot sponsor', exact: true})).toBeVisible();
  await page.getByRole('button', {name: 'Remove criterion 4', exact: true}).click();
  await expect(criterion(page, 3)).toBeFocused();
  await page.getByRole('button', {name: 'Remove alternative 5', exact: true}).click();
  await expect(alternative(page, 4)).toBeFocused();
  await expect(alternative(page, 5)).toHaveCount(0);
  await expect(criterion(page, 4)).toHaveCount(0);
  for (let i = 4; i > 1; i--) await page.getByRole('button', {name: 'Remove alternative ' + i, exact: true}).click();
  for (let i = 3; i > 1; i--) await page.getByRole('button', {name: 'Remove criterion ' + i, exact: true}).click();
  await expect(page.getByRole('button', {name: 'Remove alternative 1', exact: true})).toBeDisabled();
  await expect(page.getByRole('button', {name: 'Remove criterion 1', exact: true})).toBeDisabled();
  await runButton(page).click();
  await ready(page);
  await expect(page.getByRole('table', {name: 'Rank distribution'}).getByRole('button')).toHaveCount(1);
  await page.getByRole('button', {name: 'Reset preset', exact: true}).click();
  await ready(page);
  await expect(alternative(page, 1)).toHaveValue('Education company');
  await expect(criterion(page, 3)).toHaveValue('Capacity to support');
});

test('invalid utilities, weights, names, draws and seeds recover without a reload', async ({page}) => {
  const errors = trackErrors(page);
  await openDemo(page);
  const invalid = async message => {
    await runButton(page).click();
    await expect(page.locator('#status')).toContainText(message);
    await expect(page.locator('#results')).toHaveAttribute('aria-busy', 'false');
    await expect(page.locator('#run-meta')).toContainText('Previous run');
  };
  for (const val of ['-0.1', '1.1', '']) {
    await utility(page, 1, 1).fill(val);
    await invalid('between 0 and 1');
  }
  await utility(page, 1, 1).fill('0.95');
  await weight(page, 1).fill('-1');
  await invalid('nonnegative weights');
  await weight(page, 1).fill('0');
  await weight(page, 2).fill('0');
  await weight(page, 3).fill('0');
  await invalid('one positive weight');
  await weight(page, 1).fill('1');
  await alternative(page, 2).fill(' Education company ');
  await invalid('unique, nonempty name');
  await alternative(page, 2).fill('Local technology firm');
  await criterion(page, 1).fill(' ');
  await invalid('unique, nonempty name');
  await criterion(page, 1).fill('Mission alignment');
  await page.getByRole('spinbutton', {name: 'Draws'}).fill('50001');
  await invalid('Draws must be an integer');
  await page.getByRole('spinbutton', {name: 'Draws'}).fill('2.5');
  await invalid('Draws must be an integer');
  await page.getByRole('spinbutton', {name: 'Draws'}).fill('128');
  for (const seed of ['-1', '4294967296', '']) {
    await page.getByRole('spinbutton', {name: 'Random seed'}).fill(seed);
    await invalid('Seed must be an integer');
  }
  await page.getByRole('spinbutton', {name: 'Random seed'}).fill('4294967295');
  await runButton(page).click();
  await ready(page, '128 draws · seed 4294967295');
  expect(errors).toEqual([]);
});

test('slider changes and repeated seeds produce identical results', async ({page}) => {
  await openDemo(page);
  const concentration = page.getByRole('slider', {name: /Preference concentration/});
  const noise = page.getByRole('slider', {name: /Measurement noise/});
  await concentration.press('Home');
  await expect(concentration).toHaveAttribute('aria-valuetext', '1 concentration');
  await concentration.press('End');
  await expect(concentration).toHaveAttribute('aria-valuetext', '600 concentration');
  await noise.press('Home');
  await expect(page.locator('#noise-value')).toHaveText('0.00');
  await noise.press('End');
  await expect(page.locator('#noise-value')).toHaveText('0.30');
  await page.getByRole('spinbutton', {name: 'Draws'}).fill('127');
  const seed = page.getByRole('spinbutton', {name: 'Random seed'});
  await seed.fill('123');
  await runButton(page).click();
  await ready(page, '127 draws · seed 123');
  await expect(page.locator('#run-meta')).toHaveAttribute('title', /concentration 600 · noise 0.3/);
  const first = await page.locator('#results').innerText();
  await runButton(page).click();
  await ready(page, '127 draws · seed 123');
  expect(await page.locator('#results').innerText()).toBe(first);
  await seed.fill('124');
  await runButton(page).click();
  await ready(page, '127 draws · seed 124');
  expect(await page.locator('#results').innerText()).not.toBe(first);
});

test('keyboard operation, reduced motion and axe-core scan', async ({page}) => {
  await page.emulateMedia({reducedMotion: 'reduce'});
  await openDemo(page);
  await page.keyboard.press('Tab');
  await expect(page.getByRole('link', {name: 'RankLab'})).toBeFocused();
  const methods = page.getByRole('group', {name: 'Scoring method'});
  const weighted = methods.getByRole('button', {name: 'Weighted Sum', exact: true});
  const topsis = methods.getByRole('button', {name: 'Anchored TOPSIS', exact: true});
  await weighted.focus();
  await page.keyboard.press('Tab');
  await expect(topsis).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(topsis).toBeFocused();
  await expect(topsis).toHaveAttribute('aria-pressed', 'true');
  await page.keyboard.press('Tab');
  await expect(page.getByRole('region', {name: 'Rank distribution columns'})).toBeFocused();
  await page.keyboard.press('Tab');
  await page.keyboard.press('Space');
  await expect(page.locator('#cell-detail')).toContainText('Monte Carlo interval');
  expect(await runButton(page).evaluate(el => getComputedStyle(el).transitionDuration)).toBe('0s');
  await page.getByText('Pairwise comparisons', {exact: true}).click();
  const scan = () => new AxeBuilder({page}).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze();
  expect((await scan()).violations).toEqual([]);
  await page.setViewportSize({width: 390, height: 844});
  await utility(page, 1, 1).fill('2');
  await runButton(page).click();
  await expect(page.locator('#status')).toContainText('between 0 and 1');
  expect((await scan()).violations).toEqual([]);
});

test('results explain that intervals measure simulation sampling error', async ({page}) => {
  await openDemo(page);
  await expect(page.getByText('Where the model stops', {exact: true}).locator('..'))
    .toContainText(/sampling error.*under the model/);
  await expect(page.getByText('Where the model stops', {exact: true}).locator('..'))
    .toContainText(/don’t predict sponsor responses/);
  await expect(page.locator('#sampling-note')).toContainText('sampling error');
  await expect(page.locator('#sampling-note')).toContainText('real-world outcomes');
});
