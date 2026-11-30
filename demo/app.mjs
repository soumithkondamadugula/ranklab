import {methods, normalize} from './model.mjs';
import {presets} from './presets.mjs';

const $ = id => document.getElementById(id);
const matrix = $('matrix');
const results = $('results');
const run = document.querySelector('.run');
const numberFormat = new Intl.NumberFormat('en-US');
const percent = share => (share * 100).toFixed(1) + '%';
const maxAlternatives = 10;
const maxCriteria = 8;
const heatColors = {
  neutral: [247, 248, 251],
  high: [25, 61, 148],
  low: [144, 75, 35],
};

function el(tag, text, attributes = {}) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
  return node;
}

function button(text, click, attributes = {}) {
  const node = el('button', text, {type: 'button', ...attributes});
  node.addEventListener('click', click);
  return node;
}

const methodology = $('method');
document.querySelector('a[href="#method"]').addEventListener('click', () => {
  methodology.open = true;
});
if (location.hash === '#method') methodology.open = true;

let preset = 0;
let model;
let revision = 0;
let completed;
let pending;
let methodIndex = 0;

presets.forEach((scenario, i) => {
  $('presets').append(button(scenario.title, () => loadPreset(i), {class: 'preset', 'aria-pressed': 'false'}));
});

function loadPreset(index) {
  preset = index;
  model = structuredClone(presets[index]);
  Array.from($('presets').children).forEach((node, i) => node.setAttribute('aria-pressed', i === index));
  $('prompt').textContent = model.prompt;
  $('concentration').value = '50';
  $('noise').value = '0.05';
  $('draws').value = '10000';
  $('seed').value = '42';
  revision++;
  syncSliders();
  renderEditor();
  simulate();
}

function status(message, error = false) {
  $('status').textContent = message;
  $('status').classList.toggle('error', error);
}

function drawLabel(draws) {
  return numberFormat.format(draws) + (draws === 1 ? ' draw' : ' draws');
}

function markPreviousRun() {
  if (completed && completed.revision !== revision) {
    $('run-meta').textContent = 'Previous run · ' + drawLabel(completed.config.draws);
    results.classList.add('stale');
  }
}

function edited() {
  revision++;
  if (pending) {
    finishRun();
    showIdleResults();
  }
  markPreviousRun();
  status('Inputs changed. Run the simulation to update results.');
}

function field({value, label, onEdit, number = false, max, weight = false, description}) {
  const input = number
    ? el('input', undefined, {type: 'number', 'aria-label': label})
    : el('textarea', undefined, {rows: 2, maxlength: 60, 'aria-label': label});
  input.value = value;
  if (description) input.setAttribute('aria-describedby', description);
  if (!number) input.title = value;
  if (number) {
    input.min = '0';
    if (max !== undefined) input.max = max;
    input.step = 'any';
    input.inputMode = 'decimal';
  } else {
    input.addEventListener('keydown', event => {
      if (event.key === 'Enter') event.preventDefault();
    });
  }
  if (weight) input.className = 'weight';
  input.addEventListener('input', () => {
    if (!number) {
      input.value = input.value.replace(/\n/g, ' ');
      input.title = input.value;
    }
    onEdit(number ? (input.value === '' ? '' : input.valueAsNumber) : input.value);
    edited();
  });
  return input;
}

function labelField(value, label, onEdit, removeLabel, onRemove, canRemove, id) {
  const wrapper = el('div', undefined, {class: 'name-field'});
  const remove = button('×', onRemove, {class: 'remove', 'aria-label': removeLabel, title: removeLabel});
  remove.disabled = !canRemove;
  const description = el('span', value, {id, class: 'visually-hidden'});
  wrapper.append(field({value, label, onEdit: name => {
    description.textContent = name;
    onEdit(name);
  }}), description, remove);
  return wrapper;
}

function renderEditor(focusLabel) {
  const previousScroll = matrix.querySelector('.scroll')?.scrollLeft ?? 0;
  const scroll = el('div', undefined, {class: 'scroll', tabindex: 0, role: 'region', 'aria-label': 'Model input matrix'});
  const table = el('table', undefined, {class: 'editor', 'aria-label': 'Editable criteria, weights and utilities'});
  table.style.setProperty('--editor-width', (144 + model.criteria.length * 116) + 'px');
  const heading = table.createTHead().insertRow();
  heading.append(el('th', 'Alternative', {scope: 'col'}));
  model.criteria.forEach((name, j) => {
    const cell = el('th', undefined, {scope: 'col'});
    cell.append(labelField(name, 'Criterion ' + (j + 1), value => { model.criteria[j] = value; },
      'Remove criterion ' + (j + 1), () => {
        model.criteria.splice(j, 1);
        model.weights.splice(j, 1);
        model.values.forEach(row => row.splice(j, 1));
        edited();
        renderEditor('Criterion ' + (Math.min(j, model.criteria.length - 1) + 1));
      }, model.criteria.length > 1, 'criterion-name-' + j));
    heading.append(cell);
  });

  const body = table.createTBody();
  const weightRow = body.insertRow();
  weightRow.append(el('th', 'Weight', {scope: 'row'}));
  model.weights.forEach((value, j) => {
    weightRow.insertCell().append(field({
      value, label: 'Weight for criterion ' + (j + 1), number: true, weight: true,
      description: 'criterion-name-' + j,
      onEdit: weight => { model.weights[j] = weight; },
    }));
  });

  model.names.forEach((name, i) => {
    const row = body.insertRow();
    const cell = el('th', undefined, {scope: 'row'});
    cell.append(labelField(name, 'Alternative ' + (i + 1), value => { model.names[i] = value; },
      'Remove alternative ' + (i + 1), () => {
        model.names.splice(i, 1);
        model.values.splice(i, 1);
        edited();
        renderEditor('Alternative ' + (Math.min(i, model.names.length - 1) + 1));
      }, model.names.length > 1, 'alternative-name-' + i));
    row.append(cell);
    model.values[i].forEach((value, j) => {
      row.insertCell().append(field({
        value, label: 'Utility for alternative ' + (i + 1) + ', criterion ' + (j + 1), number: true, max: 1,
        description: 'alternative-name-' + i + ' criterion-name-' + j,
        onEdit: utility => { model.values[i][j] = utility; },
      }));
    });
  });
  scroll.append(table);
  matrix.replaceChildren(scroll, el('small', 'Scroll across for more columns.', {class: 'scroll-note'}));
  scroll.scrollLeft = previousScroll;
  if (focusLabel) matrix.querySelector('[aria-label="' + focusLabel + '"]')?.focus();
  $('add-option').disabled = model.names.length >= maxAlternatives;
  $('add-criterion').disabled = model.criteria.length >= maxCriteria;
}

function uniqueName(prefix, names) {
  let index = 1;
  while (names.includes(prefix + ' ' + index)) index++;
  return prefix + ' ' + index;
}

$('add-option').addEventListener('click', () => {
  model.names.push(uniqueName('Alternative', model.names));
  model.values.push(model.criteria.map(() => 0.5));
  edited();
  renderEditor('Alternative ' + model.names.length);
});
$('add-criterion').addEventListener('click', () => {
  model.criteria.push(uniqueName('Criterion', model.criteria));
  model.weights.push(0);
  model.values.forEach(row => row.push(0.5));
  edited();
  renderEditor('Criterion ' + model.criteria.length);
});
$('reset').addEventListener('click', () => loadPreset(preset));

function syncSliders() {
  const position = Number($('concentration').value);
  const concentration = Math.round(position <= 50
    ? 30 ** (position / 50)
    : 30 * 20 ** ((position - 50) / 50));
  $('concentration-value').value = concentration;
  $('noise-value').value = Number($('noise').value).toFixed(3).replace(/0$/, '');
  $('concentration').setAttribute('aria-valuetext', concentration + ' concentration');
}

for (const id of ['concentration', 'noise', 'draws', 'seed']) {
  $(id).addEventListener('input', () => {
    syncSliders();
    edited();
  });
}

function readConfig() {
  const {names, criteria, values, weights} = structuredClone(model);
  for (const labels of [names, criteria]) {
    const trimmed = labels.map(label => label.trim());
    if (trimmed.some(label => !label) || new Set(trimmed).size !== labels.length) {
      throw new Error('Give every alternative and criterion a unique, nonempty name.');
    }
    labels.splice(0, labels.length, ...trimmed);
  }
  if (!values.flat().every(value => Number.isFinite(value) && value >= 0 && value <= 1)) {
    throw new Error('Enter a utility between 0 and 1 in every cell.');
  }
  normalize(weights);
  for (const id of ['draws', 'seed']) {
    if (!$(id).value || !$(id).checkValidity()) {
      throw new Error(id === 'draws' ? 'Draws must be an integer from 1 to 50,000.' : 'Seed must be an integer from 0 to 4,294,967,295.');
    }
  }
  return {names, criteria, weights, values,
    draws: $('draws').valueAsNumber, seed: $('seed').valueAsNumber,
    noise: $('noise').valueAsNumber, concentration: Number($('concentration-value').value)};
}

function finishRun() {
  pending?.worker.terminate();
  pending = undefined;
  run.removeAttribute('aria-disabled');
  results.setAttribute('aria-busy', 'false');
}

function showIdleResults() {
  if (!completed) results.replaceChildren(el('p', 'Run the simulation to see results.', {class: 'lede'}));
}

function showRunError(message) {
  status(message, true);
  showIdleResults();
}

function simulate() {
  if (pending?.revision === revision) return;
  finishRun();
  markPreviousRun();
  try {
    const config = readConfig();
    const worker = new Worker(new URL('./worker.mjs', import.meta.url), {type: 'module'});
    const snapshot = {worker, revision, config, preset};
    pending = snapshot;
    worker.onmessage = ({data}) => {
      if (pending !== snapshot) return;
      finishRun();
      if (data.error) {
        if (revision === snapshot.revision) showRunError(data.error);
        return;
      }
      completed = {revision: snapshot.revision, config, preset: snapshot.preset, reports: data.reports};
      status(revision === snapshot.revision ? 'Simulation complete.' : 'Inputs changed. Run the simulation to update results.');
      renderResults();
    };
    worker.onerror = () => {
      if (pending !== snapshot) return;
      finishRun();
      if (revision === snapshot.revision) showRunError('The simulation could not start. Try running it again.');
    };
    worker.postMessage(config);
    run.setAttribute('aria-disabled', 'true');
    results.setAttribute('aria-busy', 'true');
    status('Simulating both methods…');
  } catch (error) {
    finishRun();
    showRunError(error.message);
  }
}

$('experiment').addEventListener('submit', event => {
  event.preventDefault();
  simulate();
});

function plotTable(first, columns, title) {
  const wrapper = el('div', undefined, {class: 'scroll', tabindex: 0, role: 'region', 'aria-label': title + ' columns'});
  const table = el('table', undefined, {class: 'plot', 'aria-label': title});
  const header = table.createTHead().insertRow();
  [first, ...columns].forEach(text => header.append(el('th', text, {scope: 'col'})));
  wrapper.append(table);
  return {wrapper, body: table.createTBody()};
}

function heatCell(share, description, output, diverging = false) {
  const node = button(percent(share), () => {
    const selected = node.closest('table').querySelector('[aria-pressed="true"]');
    selected?.setAttribute('aria-pressed', 'false');
    node.setAttribute('aria-pressed', 'true');
    output.textContent = description;
  }, {class: 'cell', 'aria-label': description, 'aria-pressed': 'false', title: description});
  const rgb = heatColor(share, diverging);
  const luminance = rgb.map(value => {
    const channel = value / 255;
    return channel <= 0.04045 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4;
  });
  // Use the higher-contrast foreground for every interpolated background (WCAG sRGB).
  const lightness = 0.2126 * luminance[0] + 0.7152 * luminance[1] + 0.0722 * luminance[2];
  node.style.backgroundColor = 'rgb(' + rgb.join(', ') + ')';
  node.style.color = lightness < 0.179 ? '#fff' : '#000';
  return node;
}

function heatColor(share, diverging) {
  const strength = diverging ? Math.abs(share - 0.5) * 2 : share;
  const end = diverging && share < 0.5 ? heatColors.low : heatColors.high;
  return heatColors.neutral.map((value, index) => Math.round(value + strength * (end[index] - value)));
}

function heatLegend(title, diverging = false) {
  const legend = el('div', undefined, {class: 'heat-legend'});
  const scale = el('div', undefined, {class: 'heat-scale'});
  for (const share of [0, 0.25, 0.50, 0.75, 1]) {
    const tick = el('span', Math.round(share * 100) + '%');
    tick.style.setProperty('--swatch', 'rgb(' + heatColor(share, diverging).join(', ') + ')');
    scale.append(tick);
  }
  legend.append(el('span', title), scale);
  return legend;
}

function intervalText({lower, upper}) {
  return percent(lower) + '–' + percent(upper);
}

function cellUncertainty(metric, row, column) {
  const interval = intervalText({lower: metric.lower[row][column], upper: metric.upper[row][column]});
  const se = metric.standard_error[row][column];
  return ' · 95% Monte Carlo interval ' + interval +
    (se === null ? ' · SE unavailable with one draw' : ' · SE ' + (se * 100).toFixed(2) + ' pp');
}

function distribution(report) {
  const n = report.alternatives.length;
  const columns = Array.from({length: n}, (_, i) => '#' + (i + 1));
  const {wrapper, body} = plotTable('Alternative', [...columns, 'Avg. rank', 'Baseline'], 'Rank distribution');
  const detail = el('small', 'Select a cell to inspect its rank share.', {id: 'cell-detail', class: 'cell-detail', 'aria-live': 'polite'});
  for (const [i, alternative] of report.alternatives.entries()) {
    const row = body.insertRow();
    row.append(el('th', alternative.name, {scope: 'row'}));
    alternative.rank_shares.forEach((share, rank) => {
      const description = alternative.name + ' took rank ' + (rank + 1) + ' in ' + percent(share) + ' of simulated rank mass' + cellUncertainty(report.mc_uncertainty.rank_shares, i, rank);
      row.insertCell().append(heatCell(share, description, detail));
    });
    row.insertCell().append(el('span', alternative.expected_rank.toFixed(2), {class: 'value'}));
    row.insertCell().append(el('span', alternative.nominal_score.toFixed(3), {class: 'value'}));
  }
  return [wrapper, detail];
}

function pairwise(report, open) {
  const details = el('details', undefined, {class: 'pairwise'});
  details.open = open;
  details.append(el('summary', 'Pairwise comparisons'));
  details.append(el('small', 'Read across a row to see how often its alternative beats each column. Ties count as half a win.'));
  const names = report.alternatives.map(item => item.name);
  const columns = names.map((_, i) => String.fromCharCode(65 + i));
  const {wrapper, body} = plotTable('Alternative', columns, 'Pairwise win share');
  Array.from(wrapper.querySelectorAll('thead th')).slice(1).forEach((header, i) => {
    header.title = names[i];
    header.append(el('span', ' ' + names[i], {class: 'visually-hidden'}));
  });
  const detail = el('small', 'Select a matchup to inspect its share and sampling error.', {class: 'cell-detail', 'aria-live': 'polite'});
  report.pairwise_win_share.forEach((shares, i) => {
    const row = body.insertRow();
    row.append(el('th', columns[i] + ' · ' + names[i], {scope: 'row'}));
    shares.forEach((share, j) => {
      const cell = row.insertCell();
      if (i === j) cell.textContent = '—';
      else cell.append(heatCell(share, names[i] + ' vs. ' + names[j] + ' · ' + percent(share) + ' win share' +
        cellUncertainty(report.mc_uncertainty.pairwise_win_share, i, j), detail, true));
    });
  });
  details.append(heatLegend('Row win share · 50% is even', true), wrapper, detail);
  return details;
}

function renderResults(keepFocus = false) {
  const {reports, config, preset: scenario} = completed;
  const keepPairwise = results.querySelector('details')?.open ?? false;
  $('run-meta').textContent = completed.revision === revision
    ? drawLabel(config.draws) + ' · seed ' + config.seed
    : 'Previous run · ' + drawLabel(config.draws);
  results.classList.toggle('stale', completed.revision !== revision);
  $('run-meta').title = presets[scenario].title + ' · concentration ' + config.concentration + ' · noise ' + config.noise;

  const cards = el('div', undefined, {class: 'cards'});
  reports.forEach((report, i) => {
    const card = el('article', undefined, {class: 'metric'});
    const label = report.nominal_winners.length > 1 ? 'Baseline tie · ' : 'Baseline winner · ';
    const uncertainty = report.mc_uncertainty.nominal_winner_mass;
    const se = uncertainty.standard_error;
    const track = el('div', undefined, {class: 'interval-track', 'aria-hidden': 'true'});
    track.style.setProperty('--estimate', percent(report.nominal_winner_mass));
    track.style.setProperty('--lower', percent(uncertainty.lower));
    track.style.setProperty('--upper', percent(uncertainty.upper));
    card.append(el('h4', methods[i]), el('strong', percent(report.nominal_winner_mass)),
      el('small', label + report.nominal_winners.join(', '), {class: 'baseline-label'}), track,
      el('small', '95% MC interval ' + intervalText(uncertainty) +
        (se === null ? ' · SE unavailable' : ' · SE ' + (se * 100).toFixed(2) + ' pp')));
    cards.append(card);
  });
  const [first, second] = reports.map(report => report.nominal_winners);
  const sameWinners = first.length === second.length && first.every((name, i) => name === second[i]);
  const summary = el('p',
    (sameWinners ? 'Both methods agree on the baseline winner set. ' : 'The methods disagree on the baseline winner set. ') +
    'Each percentage is the first-place share of that method’s baseline winner set.', {class: 'summary'});
  const heading = el('div', undefined, {class: 'fig-heading'});
  const toolbar = el('div', undefined, {class: 'view-options', role: 'group', 'aria-label': 'Scoring method'});
  methods.forEach((method, i) => {
    toolbar.append(button(method, () => {
      methodIndex = i;
      renderResults(true);
    }, {'aria-pressed': i === methodIndex}));
  });
  heading.append(el('h3', 'Rank distribution'), toolbar);
  const report = reports[methodIndex];
  const note = el('small', 'Each row distributes 100% of rank mass across positions. Lower average rank is better.', {class: 'figure-note'});
  note.append(el('span', ' Scroll across for more columns.', {class: 'scroll-note'}));
  const samplingNote = el('small',
    'Intervals and standard errors describe sampling error under the simulation model. Predictions about real-world outcomes require separate evidence.',
    {id: 'sampling-note', class: 'figure-note'});
  const stability = el('div', undefined, {class: 'stability-heading'});
  stability.append(el('h3', 'Winner stability'), el('small', 'First-place share · 0–100% scale'));
  results.replaceChildren(stability, cards, summary, samplingNote, heading, note,
    heatLegend('Rank share'), ...distribution(report), pairwise(report, keepPairwise));
  if (keepFocus) toolbar.children[methodIndex].focus();
}

loadPreset(preset);
