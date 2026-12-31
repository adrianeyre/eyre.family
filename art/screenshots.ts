/**
 * Photographs the page, for link previews and the README. Run it while `pnpm run preview` is
 * running.
 */
import { chromium, type Page } from '@playwright/test';

const browser = await chromium.launch();

async function photograph(
  path: string,
  [width, height]: [number, number],
  colorScheme: 'light' | 'dark',
  prepare?: (page: Page) => Promise<unknown>,
  deviceScaleFactor = 2,
) {
  const page = await browser.newPage({
    viewport: { width, height },
    colorScheme,
    deviceScaleFactor,
    reducedMotion: 'reduce',
  });
  await page.goto('http://localhost:4847/', { waitUntil: 'networkidle' });
  await page.evaluate(() => document.fonts.ready);
  await prepare?.(page);
  await page.screenshot({ path, type: 'jpeg', quality: 85 });
  await page.close();
}

const open = (name: string | RegExp) => (page: Page) => page.getByRole('button', { name }).click();

await photograph(
  'public/share.jpg',
  [1200, 630],
  'light',
  (page) => page.addStyleTag({ content: 'footer, .settings-button { display: none !important }' }),
  1,
);
await photograph('docs/images/home-day.jpg', [1280, 800], 'light');
await photograph('docs/images/home-evening.jpg', [1280, 800], 'dark');
await photograph('docs/images/settings.jpg', [1280, 800], 'light', open('Settings'));
await photograph('docs/images/phone-day.jpg', [390, 844], 'light');
await photograph('docs/images/phone-evening.jpg', [390, 844], 'dark');
await photograph('docs/images/changelog.jpg', [390, 844], 'light', open(/^Version/));
await browser.close();
