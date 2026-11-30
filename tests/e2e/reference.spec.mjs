import {execFileSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {expect, test} from '@playwright/test';
import {presets} from '../../demo/presets.mjs';
import {openDemo, ready, runButton, trackErrors} from './helpers.mjs';

const percent = value => (100 * value).toFixed(1) + '%';

function uncertainty(metric, row, col) {
  const at = field => row === undefined ? metric[field] : metric[field][row][col];
  return percent(at('lower')) + '–' + percent(at('upper')) + ' · SE ' +
    (100 * at('standard_error')).toFixed(2) + ' pp';
}

test('every rendered rank share, win share and interval matches the identical Python draws', async ({page}) => {
  const reference = JSON.parse(execFileSync(process.env.RANKLAB_PYTHON || 'python', [
    fileURLToPath(new URL('./reference.py', import.meta.url)),
  ], {
    input: JSON.stringify(presets[0]), encoding: 'utf8',
    env: {...process.env, PYTHONPATH: fileURLToPath(new URL('../../src', import.meta.url))},
  }));
  const errors = trackErrors(page);
  await page.route('**/worker.mjs', route => route.fulfill({
    contentType: 'application/javascript',
    body: `import {evaluate} from './model.mjs';
      self.onmessage = ({data}) => self.postMessage({
        reports: evaluate(data, data.draws === 4 ? ${JSON.stringify(reference.scenarios)} : undefined)
      });`,
  }));
  await openDemo(page);
  await page.getByRole('spinbutton', {name: 'Draws'}).fill('4');
  await runButton(page).click();
  await ready(page, '4 draws · seed 42');
  for (const [i, method] of ['Weighted Sum', 'Anchored TOPSIS'].entries()) {
    const report = reference.reports[i];
    const mc = report.mc_uncertainty;
    await page.getByRole('button', {name: method, exact: true}).click();
    const card = page.locator('.metric').nth(i);
    await expect(card.locator('strong')).toHaveText(percent(report.nominal_winner_mass));
    await expect(card).toContainText(uncertainty(mc.nominal_winner_mass));
    const rank = page.getByRole('table', {name: 'Rank distribution'});
    for (const [row, alternative] of report.alternatives.entries()) {
      const tableRow = rank.locator('tbody tr').nth(row);
      for (const [column, share] of alternative.rank_shares.entries()) {
        const cell = tableRow.getByRole('button').nth(column);
        await expect(cell).toHaveText(percent(share));
        await expect(cell).toHaveAccessibleName(new RegExp(uncertainty(mc.rank_shares, row, column)
          .replaceAll('.', '\\.')));
      }
    }
    const pairToggle = page.getByText('Pairwise comparisons', {exact: true});
    if (await page.locator('details').filter({has: pairToggle}).getAttribute('open') === null) await pairToggle.click();
    const pair = page.getByRole('table', {name: 'Pairwise win share'});
    for (const [row, entries] of report.pairwise_win_share.entries()) {
      for (const [column, share] of entries.entries()) {
        if (row === column) continue;
        const cell = pair.locator('tbody tr').nth(row).locator('td').nth(column).getByRole('button');
        await expect(cell).toHaveText(percent(share));
        await expect(cell).toHaveAccessibleName(new RegExp(uncertainty(mc.pairwise_win_share, row, column)
          .replaceAll('.', '\\.')));
      }
    }
  }
  expect(errors).toEqual([]);
});
