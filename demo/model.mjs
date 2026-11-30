const tolerance = 1e-12;
export const methods = ['Weighted Sum', 'Anchored TOPSIS'];

export function normalize(weights) {
  if (!Array.isArray(weights) || !weights.length) {
    throw new Error('Expected a nonempty criterion weight array.');
  }
  const max = Math.max(...weights);
  if (!weights.every(w => Number.isFinite(w) && w >= 0) || !(max > 0)) {
    throw new Error('Enter nonnegative weights with at least one positive weight.');
  }
  const scaled = weights.map(w => w / max);
  const sum = scaled.reduce((total, w) => total + w, 0);
  const normalized = scaled.map(w => w / sum);
  if (normalized.some((w, i) => w === 0 && weights[i] > 0)) {
    throw new Error('Positive weights must remain representable after normalization.');
  }
  return normalized;
}

// Mulberry32 with an open-interval output for Box–Muller and gamma sampling.
function sampler(seed) {
  let state = seed >>> 0;
  function uniform() {
    state = (state + 0x6D2B79F5) >>> 0;
    let bits = Math.imul(state ^ (state >>> 15), state | 1);
    bits ^= bits + Math.imul(bits ^ (bits >>> 7), bits | 61);
    return (((bits ^ (bits >>> 14)) >>> 0) + 0.5) / 4294967296;
  }

  let spare;
  function normal() {
    if (spare !== undefined) {
      const value = spare;
      spare = undefined;
      return value;
    }
    const radius = Math.sqrt(-2 * Math.log(uniform()));
    const angle = 2 * Math.PI * uniform();
    spare = radius * Math.sin(angle);
    return radius * Math.cos(angle);
  }

  // Marsaglia–Tsang, in log space to keep small Dirichlet shapes usable.
  function logGamma(shape) {
    if (shape < 1) return logGamma(shape + 1) + Math.log(uniform()) / shape;
    const d = shape - 1 / 3;
    const c = 1 / (3 * Math.sqrt(d));
    while (true) {
      const x = normal();
      const base = 1 + c * x;
      if (base <= 0) continue;
      const v = base ** 3;
      const u = uniform();
      if (u < 1 - 0.0331 * x ** 4 || Math.log(u) < x * x / 2 + d * (1 - v + Math.log(v))) {
        return Math.log(d) + Math.log(v);
      }
    }
  }

  return {normal, logGamma};
}

function validate(config) {
  const {values, weights, draws, concentration, noise, seed} = config;
  const normalized = normalize(weights);
  if (!Array.isArray(values) || !values.length || !Array.from(values).every(row =>
    Array.isArray(row) && row.length === weights.length &&
    Array.from(row).every(value => Number.isFinite(value) && value >= 0 && value <= 1))) {
    throw new Error('Utilities must form a nonempty matrix with values between 0 and 1.');
  }
  if (!Number.isSafeInteger(draws) || draws < 1) {
    throw new Error('Draws must be a positive integer.');
  }
  if (!Number.isFinite(concentration) || concentration <= 0) {
    throw new Error('Concentration must be a finite positive scalar.');
  }
  if (!Number.isInteger(seed) || seed < 0 || seed > 0xFFFFFFFF) {
    throw new Error('Seed must be an integer from 0 to 4,294,967,295.');
  }
  const sigma = Array.isArray(noise) ? Array.from(noise) : weights.map(() => noise);
  if (sigma.length !== weights.length || !sigma.every(value => Number.isFinite(value) && value >= 0)) {
    throw new Error('Noise must be a nonnegative scalar or per-criterion vector.');
  }
  return {normalized, sigma};
}

export function sampleScenarios(config) {
  return drawScenarios(config, validate(config));
}

function* drawScenarios({values, draws, concentration, seed}, {normalized, sigma}) {
  const active = normalized.map((weight, index) => ({weight, index})).filter(c => c.weight > 0);
  const shapes = active.map(c => concentration * c.weight);
  if (active.length > 1 && shapes.some(shape => !Number.isFinite(shape) || shape < 1e-300)) {
    throw new Error('Positive weights are too far apart. Increase the smallest weight or set it to zero.');
  }
  const weightRandom = sampler(seed);
  const utilityRandom = sampler(seed ^ 0x9E3779B9);
  for (let draw = 0; draw < draws; draw++) {
    const sampled = normalized.map(() => 0);
    if (active.length === 1) {
      sampled[active[0].index] = 1;
    } else {
      const logs = shapes.map(weightRandom.logGamma);
      const max = Math.max(...logs);
      const relative = logs.map(value => Math.exp(value - max));
      const sum = relative.reduce((total, value) => total + value, 0);
      active.forEach((criterion, j) => { sampled[criterion.index] = relative[j] / sum; });
    }
    const utilities = values.map(row => row.map((value, j) => {
      return Math.max(0, Math.min(1, value + utilityRandom.normal() * sigma[j]));
    }));
    yield [utilities, sampled];
  }
}

function scoreBoth(values, weights) {
  const roots = weights.map(Math.sqrt);
  const sums = [];
  const topsis = [];
  for (const row of values) {
    let sum = 0;
    let bad = 0;
    let good = 0;
    row.forEach((value, j) => {
      const weight = weights[j];
      sum += weight * value;
      const root = roots[j];
      bad = Math.hypot(bad, root * value);
      good = Math.hypot(good, root * (1 - value));
    });
    sums.push(sum);
    topsis.push(bad / (good + bad));
  }
  return [sums, topsis];
}

function mcSummary(mean, squares, center, draws) {
  const radius = Math.sqrt(Math.log(40) / (2 * draws));
  const variance = (squares / draws - (mean - center) ** 2) / (draws - 1);
  return {
    standard_error: draws > 1 ? Math.sqrt(Math.max(0, variance)) : null,
    lower: Math.max(0, Math.min(1, mean - radius)),
    upper: Math.max(0, Math.min(1, mean + radius)),
  };
}

function matrixSummary(means, squares, centers, draws) {
  const entries = means.map((row, i) => row.map((mean, j) =>
    mcSummary(mean, squares[i][j], centers[i][j], draws)));
  return Object.fromEntries(['standard_error', 'lower', 'upper'].map(key => [
    key, entries.map(row => row.map(entry => entry[key])),
  ]));
}

function accumulator(nominal) {
  const n = nominal.length;
  const matrix = () => nominal.map(() => Array(n).fill(0));
  const ranks = matrix();
  const pairs = matrix();
  const totals = Array(n).fill(0);
  const rankDraw = matrix();
  const rankSquares = matrix();
  const pairSquares = matrix();
  const pairCenters = matrix();
  const max = Math.max(...nominal);
  const winnerIndices = nominal.map((_, i) => i).filter(i => max - nominal[i] <= tolerance);
  let rankCenters;
  let winnerCenter;
  let winnerSquares = 0;
  return {
    add(scores) {
      rankDraw.forEach(row => row.fill(0));
      const order = scores.map((_, i) => i).sort((a, b) => scores[b] - scores[a]);
      for (let start = 0; start < n;) {
        let end = start + 1;
        while (end < n && scores[order[start]] - scores[order[end]] <= tolerance) end++;
        for (let i = start; i < end; i++) {
          for (let rank = start; rank < end; rank++) rankDraw[order[i]][rank] = 1 / (end - start);
        }
        start = end;
      }
      const firstDraw = rankCenters === undefined;
      if (firstDraw) rankCenters = rankDraw.map(row => row.slice());
      const winner = winnerIndices.reduce((sum, i) => sum + rankDraw[i][0], 0);
      if (firstDraw) winnerCenter = winner;
      winnerSquares += (winner - winnerCenter) ** 2;
      scores.forEach((score, i) => {
        totals[i] += score;
        for (let rank = 0; rank < n; rank++) {
          ranks[i][rank] += rankDraw[i][rank];
          rankSquares[i][rank] += (rankDraw[i][rank] - rankCenters[i][rank]) ** 2;
        }
        pairCenters[i][i] = 0.5;
        for (let j = 0; j < i; j++) {
          const difference = score - scores[j];
          const win = Math.abs(difference) <= tolerance ? 0.5 : Number(difference > 0);
          pairs[i][j] += win;
          pairs[j][i] += 1 - win;
          if (firstDraw) {
            pairCenters[i][j] = win;
            pairCenters[j][i] = 1 - win;
          }
          const squared = (win - pairCenters[i][j]) ** 2;
          pairSquares[i][j] += squared;
          pairSquares[j][i] += squared;
        }
      });
    },
    report(names, draws) {
      const alternatives = names.map((name, i) => {
        const rank_shares = ranks[i].map(count => count / draws);
        return {
          name, nominal_score: nominal[i], rank_shares,
          top_rank_share: rank_shares[0],
          expected_rank: rank_shares.reduce((sum, share, rank) => sum + share * (rank + 1), 0),
          mean_sampled_score: totals[i] / draws,
        };
      });
      const nominal_winner_mass = winnerIndices.reduce((sum, i) => sum + alternatives[i].top_rank_share, 0);
      const pairwise_win_share = pairs.map((row, i) => row.map((count, j) => i === j ? 0.5 : count / draws));
      return {
        alternatives,
        nominal_winners: winnerIndices.map(i => names[i]),
        nominal_winner_mass,
        pairwise_win_share,
        mc_uncertainty: {
          confidence_level: 0.95,
          interval_method: 'hoeffding',
          rank_shares: matrixSummary(alternatives.map(row => row.rank_shares), rankSquares, rankCenters, draws),
          nominal_winner_mass: mcSummary(nominal_winner_mass, winnerSquares, winnerCenter, draws),
          pairwise_win_share: matrixSummary(pairwise_win_share, pairSquares, pairCenters, draws),
        },
      };
    },
  };
}

export function evaluate(config, scenarios) {
  const sampling = validate(config);
  const {values, names, draws} = config;
  if (!Array.isArray(names) || names.length !== values.length ||
      !Array.from(names).every(name => typeof name === 'string' && name.trim()) ||
      new Set(names).size !== names.length) {
    throw new Error('Names must be unique, nonempty strings, one per alternative.');
  }
  const reports = scoreBoth(values, sampling.normalized).map(accumulator);
  let count = 0;
  for (const [utilities, sampledWeights] of scenarios ?? drawScenarios(config, sampling)) {
    if (++count > draws) throw new Error('Scenario count must match the requested draws.');
    scoreBoth(utilities, sampledWeights).forEach((scores, method) => reports[method].add(scores));
  }
  if (count !== draws) throw new Error('Scenario count must match the requested draws.');
  return reports.map(report => report.report(names, draws));
}
