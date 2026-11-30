import {defineConfig} from '@playwright/test';

const production = process.env.RANKLAB_TEST_URL;
const baseURL = production || 'http://127.0.0.1:8766';
const python = process.env.RANKLAB_PYTHON || 'python';
const chromiumExecutable = process.env.RANKLAB_CHROMIUM_EXECUTABLE;

export default defineConfig({
  testDir: './tests/e2e',
  testMatch: production ? 'smoke.spec.mjs' : '*.spec.mjs',
  timeout: 45_000,
  workers: 1,
  forbidOnly: !!process.env.CI,
  reporter: 'list',
  use: {baseURL, trace: 'retain-on-failure', screenshot: 'only-on-failure'},
  projects: ['chromium', 'firefox', 'webkit'].map(browserName => ({
    name: browserName,
    use: {
      browserName,
      ...(browserName === 'chromium' && chromiumExecutable
        ? {launchOptions: {executablePath: chromiumExecutable, args: ['--disable-dev-shm-usage']}}
        : {}),
    },
  })),
  webServer: production ? undefined : {
    command: '"' + python + '" -m http.server 8766 --bind 127.0.0.1 --directory demo',
    url: baseURL,
    reuseExistingServer: false,
  },
});
