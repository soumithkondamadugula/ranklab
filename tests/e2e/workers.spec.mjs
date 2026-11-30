import {expect, test} from '@playwright/test';
import {openDemo, ready, runButton, trackErrors} from './helpers.mjs';

async function observeWorkers(page) {
  await page.addInitScript(() => {
    const RealWorker = window.Worker;
    window.simulationWorkers = [];
    window.holdNewSimulations = false;
    window.Worker = class extends RealWorker {
      constructor(...args) {
        super(...args);
        this.simulation = {posts: 0, terminated: false, held: window.holdNewSimulations};
        window.simulationWorkers.push(this.simulation);
      }

      postMessage(config) {
        this.simulation.posts++;
        this.simulation.firstAlternative = config.names[0];
        if (!this.simulation.held) super.postMessage(config);
      }

      terminate() {
        this.simulation.terminated = true;
        super.terminate();
      }
    };
  });
}

test('identical requests deduplicate and rapid preset changes terminate obsolete workers', async ({page}) => {
  const errors = trackErrors(page);
  await observeWorkers(page);
  await openDemo(page);
  await page.evaluate(() => {
    window.holdNewSimulations = true;
    const form = document.querySelector('#experiment');
    form.requestSubmit();
    form.requestSubmit();
    document.querySelectorAll('.preset')[1].click();
    document.querySelectorAll('.preset')[0].click();
    document.querySelectorAll('.preset')[1].click();
  });
  await expect(page.locator('#results')).toHaveAttribute('aria-busy', 'true');
  await expect(page.locator('#run-meta')).toContainText('Previous run');
  expect(await page.evaluate(() => window.simulationWorkers.slice(1).map(w => ({...w})))).toEqual([
    {posts: 1, terminated: true, held: true, firstAlternative: 'Education company'},
    {posts: 1, terminated: true, held: true, firstAlternative: 'Gridline Energy'},
    {posts: 1, terminated: true, held: true, firstAlternative: 'Education company'},
    {posts: 1, terminated: false, held: true, firstAlternative: 'Gridline Energy'},
  ]);
  await page.evaluate(() => {
    window.holdNewSimulations = false;
    document.querySelectorAll('.preset')[2].click();
  });
  await ready(page);
  await expect(page.getByRole('rowheader', {name: 'Improve onboarding', exact: true})).toBeVisible();
  expect(await page.evaluate(() => window.simulationWorkers.every(w => w.terminated))).toBe(true);
  expect(errors).toEqual([]);
});

test('editing a pending simulation cancels it and leaves the editor ready to rerun', async ({page}) => {
  await observeWorkers(page);
  await openDemo(page);
  await page.evaluate(() => { window.holdNewSimulations = true; });
  await runButton(page).click();
  await expect(runButton(page)).toBeDisabled();
  await page.getByRole('spinbutton', {name: 'Draws'}).fill('128');
  await expect(runButton(page)).toBeEnabled();
  await expect(page.locator('#results')).toHaveAttribute('aria-busy', 'false');
  expect(await page.evaluate(() => window.simulationWorkers.at(-1).terminated)).toBe(true);
  await page.evaluate(() => { window.holdNewSimulations = false; });
  await runButton(page).click();
  await ready(page, '128 draws · seed 42');
});

for (const failure of ['startup', 'reported']) {
  test('recovers from a worker ' + failure + ' failure', async ({page}) => {
    let fail = true;
    await page.route('**/worker.mjs', route => {
      if (!fail) return route.continue();
      if (failure === 'startup') return route.abort();
      return route.fulfill({
        contentType: 'application/javascript',
        body: "self.onmessage = () => self.postMessage({error: 'Simulated calculation failure.'});",
      });
    });
    await page.goto('/');
    if (failure === 'startup') {
      await expect(page.locator('#status')).toContainText('could not start');
    } else {
      await expect(page.locator('#status')).toContainText('Simulated calculation failure');
    }
    await expect(page.locator('#results')).toHaveText('Run the simulation to see results.');
    await expect(page.locator('#results')).toHaveAttribute('aria-busy', 'false');
    await expect(runButton(page)).toBeEnabled();
    fail = false;
    await runButton(page).click();
    await ready(page);
  });
}

test('maximum-size simulation completes while the main thread advances frames', async ({page}, testInfo) => {
  const errors = trackErrors(page);
  await openDemo(page);
  for (let i = 4; i < 10; i++) await page.getByRole('button', {name: '+ Alternative', exact: true}).click();
  for (let j = 3; j < 8; j++) await page.getByRole('button', {name: '+ Criterion', exact: true}).click();
  await expect(page.getByRole('button', {name: '+ Alternative', exact: true})).toBeDisabled();
  await expect(page.getByRole('button', {name: '+ Criterion', exact: true})).toBeDisabled();
  for (let j = 4; j <= 8; j++) {
    await page.getByRole('spinbutton', {name: 'Weight for criterion ' + j, exact: true}).fill('0.15');
  }
  await page.getByRole('spinbutton', {name: 'Draws'}).fill('50000');
  await page.evaluate(() => {
    const results = document.querySelector('#results');
    window.maxSimulation = {frames: 0, start: performance.now()};
    function frame() {
      if (results.getAttribute('aria-busy') === 'true') {
        window.maxSimulation.frames++;
        requestAnimationFrame(frame);
      } else {
        window.maxSimulation.elapsed = performance.now() - window.maxSimulation.start;
      }
    }
    document.querySelector('#experiment').requestSubmit();
    requestAnimationFrame(frame);
  });
  await ready(page, '50,000 draws · seed 42');
  await expect.poll(() => page.evaluate(() => window.maxSimulation.elapsed)).toBeGreaterThan(0);
  const measurement = await page.evaluate(() => window.maxSimulation);
  expect(measurement.frames).toBeGreaterThan(0);
  const ranks = page.getByRole('table', {name: 'Rank distribution'});
  await expect(ranks.getByRole('button')).toHaveCount(100);
  await page.getByText('Pairwise comparisons', {exact: true}).click();
  await expect(page.getByRole('table', {name: 'Pairwise win share'}).getByRole('button')).toHaveCount(90);
  console.info('Max-size simulation:', Math.round(measurement.elapsed), 'ms,',
    measurement.frames, 'animation frames while busy');
  await testInfo.attach('max-size-worker', {body: JSON.stringify(measurement), contentType: 'application/json'});
  expect(errors).toEqual([]);
});
