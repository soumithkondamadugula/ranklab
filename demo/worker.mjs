import {evaluate} from './model.mjs';

self.onmessage = ({data: {config, revision}}) => {
  try {
    self.postMessage({revision, reports: evaluate(config)});
  } catch (error) {
    self.postMessage({revision, error: error.message});
  }
};
