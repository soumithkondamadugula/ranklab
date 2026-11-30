import {evaluate} from './model.mjs';

self.onmessage = ({data: config}) => {
  try {
    self.postMessage({reports: evaluate(config)});
  } catch (error) {
    self.postMessage({error: error.message});
  }
};
