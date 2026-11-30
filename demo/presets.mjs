export const presets = [
  {
    title: 'Sponsorship selection',
    prompt: 'Which organization should we approach first for an education-event partnership?',
    names: ['Education company', 'Local technology firm', 'Community foundation', 'Regional retailer'],
    criteria: ['Mission alignment', 'Outreach accessibility', 'Capacity to support'],
    values: [[0.95, 0.40, 0.80], [0.76, 0.82, 0.65], [0.85, 0.75, 0.52], [0.35, 0.90, 0.90]],
    weights: [0.50, 0.25, 0.25],
  },
  {
    title: 'Startup evaluation',
    prompt: 'Which early-stage startup deserves a closer look from an investment team?',
    names: ['Gridline Energy', 'Relay Health', 'Fieldwork AI', 'Harbor Materials'],
    criteria: ['Market demand', 'Team execution', 'Differentiation', 'Capital efficiency'],
    values: [[0.91, 0.65, 0.80, 0.49], [0.84, 0.78, 0.71, 0.66], [0.72, 0.86, 0.69, 0.85], [0.69, 0.70, 0.92, 0.62]],
    weights: [0.40, 0.25, 0.20, 0.15],
  },
  {
    title: 'Business prioritization',
    prompt: 'Which initiative should a small product team prioritize this quarter?',
    names: ['Improve onboarding', 'Build integrations', 'Automate support', 'Launch referral program'],
    criteria: ['Customer impact', 'Ease of delivery', 'Strategic fit'],
    values: [[0.91, 0.64, 0.79], [0.84, 0.46, 0.94], [0.67, 0.92, 0.71], [0.73, 0.77, 0.75]],
    weights: [0.45, 0.30, 0.25],
  },
];
