import {readFileSync} from 'node:fs';
import {evaluate, sampleScenarios} from '../../demo/model.mjs';

const {mode, config, scenarios} = JSON.parse(readFileSync(0, 'utf-8'));
const result = mode === 'samples' ? [...sampleScenarios(config)] : evaluate(config, scenarios ?? undefined);
process.stdout.write(JSON.stringify(result));
