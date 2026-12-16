import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { defineConfig, devices } from '@playwright/test';

const here = path.dirname(fileURLToPath(import.meta.url));
if (!process.env.PLAYWRIGHT_BROWSERS_PATH) {
  process.env.PLAYWRIGHT_BROWSERS_PATH = path.resolve(here, '../.cache/ms-playwright');
}

export default defineConfig({
  globalSetup: './e2e/setup.ts',
  testDir: './e2e',
  timeout: 60_000,
  expect: { timeout: 10_000 },
  // Different specs share the same demo accounts, inventory and SQLite store.
  workers: 1,
  fullyParallel: false,
  retries: 0,
  use: {
    baseURL: 'http://127.0.0.1:15197',
    trace: 'on-first-retry',
  },
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
  ],
});
