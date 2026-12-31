import { defineConfig, devices } from '@playwright/test';

const url = 'http://localhost:4847';

export default defineConfig({
  testDir: 'tests',
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [['github'], ['html', { open: 'never' }]] : 'list',
  use: { baseURL: url, trace: 'on-first-retry', contextOptions: { reducedMotion: 'reduce' } },
  // CI runs each of these in a job of its own.
  projects: [
    { name: 'chromium', use: devices['Desktop Chrome'] },
    { name: 'firefox', use: devices['Desktop Firefox'] },
    { name: 'webkit', use: devices['Desktop Safari'] },
  ],
  webServer: {
    command: 'pnpm run build && pnpm run preview',
    url,
    reuseExistingServer: !process.env.CI,
  },
});
