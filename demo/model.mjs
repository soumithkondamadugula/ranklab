const tolerance = 1e-12;
export const methods = ['Weighted Sum', 'Anchored TOPSIS'];

export function normalize(weights) {
  const max = Math.max(...weights);
  if (!weights.every(w => Number.isFinite(w) && w >= 0) || !(max > 0)) {
    throw new Error('Enter nonnegative weights with at least one positive weight.');
  }
  const scaled = weights.map(w => w / max);
  const sum = scaled.reduce((total, w) => total + w, 0);
  return scaled.map(w => w / sum);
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

export function* sampleScenarios({values, weights, draws, concentration, noise, seed}) {
  const active = normalize(weights).map((weight, index) => ({weight, index})).filter(c => c.weight > 0);
  const shapes = active.map(c => concentration * c.weight);
  if (active.length > 1 && shapes.some(shape => !Number.isFinite(shape) || shape < 1e-300)) {
    throw new Error('Positive weights are too far apart. Increase the smallest weight or set it to zero.');
  }
  const weightRandom = sampler(seed);
  const utilityRandom = sampler(seed ^ 0x9E3779B9);
  const sigma = Array.isArray(noise) ? noise : weights.map(() => noise);
  for (let draw = 0; draw < draws; draw++) {
    const sampled = weights.map(() => 0);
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
  const sums = [];
  const topsis = [];
  for (const row of values) {
    let sum = 0;
    let bad = 0;
    let good = 0;
    row.forEach((value, j) => {
      const weight = weights[j];
      sum += weight * value;
      bad += weight * value ** 2;
      good += weight * (1 - value) ** 2;
    });
    sums.push(sum);
    topsis.push(Math.sqrt(bad) / (Math.sqrt(good) + Math.sqrt(bad)));
  }
  return [sums, topsis];
}

function accumulator(nominal) {
  const n = nominal.length;
  const matrix = () => nominal.map(() => Array(n).fill(0));
  const ranks = matrix();
  const pairs = matrix();
  const totals = Array(n).fill(0);
  return {
    add(scores) {
      const order = scores.map((_, i) => i).sort((a, b) => scores[b] - scores[a]);
      for (let start = 0; start < n;) {
        let end = start + 1;
        while (end < n && scores[order[start]] - scores[order[end]] <= tolerance) end++;
        for (let i = start; i < end; i++) {
          for (let rank = start; rank < end; rank++) ranks[order[i]][rank] += 1 / (end - start);
        }
        start = end;
      }
      scores.forEach((score, i) => {
        totals[i] += score;
        for (let j = 0; j < i; j++) {
          const difference = score - scores[j];
          const win = Math.abs(difference) <= tolerance ? 0.5 : Number(difference > 0);
          pairs[i][j] += win;
          pairs[j][i] += 1 - win;
        }
      });
    },
    report(names, draws) {
      const max = Math.max(...nominal);
      const winnerIndices = nominal.map((_, i) => i).filter(i => max - nominal[i] <= tolerance);
      const alternatives = names.map((name, i) => {
        const rank_shares = ranks[i].map(count => count / draws);
        return {
          name, nominal_score: nominal[i], rank_shares,
          top_rank_share: rank_shares[0],
          expected_rank: rank_shares.reduce((sum, share, rank) => sum + share * (rank + 1), 0),
          mean_sampled_score: totals[i] / draws,
        };
      });
      return {
        alternatives,
        nominal_winners: winnerIndices.map(i => names[i]),
        nominal_winner_mass: winnerIndices.reduce((sum, i) => sum + alternatives[i].top_rank_share, 0),
        pairwise_win_share: pairs.map((row, i) => row.map((count, j) => i === j ? 0.5 : count / draws)),
      };
    },
  };
}

export function evaluate(config, scenarios = sampleScenarios(config)) {
  const weights = normalize(config.weights);
  const reports = scoreBoth(config.values, weights).map(accumulator);
  for (const [utilities, sampledWeights] of scenarios) {
    scoreBoth(utilities, sampledWeights).forEach((scores, method) => reports[method].add(scores));
  }
  return reports.map(report => report.report(config.names, config.draws));
}
