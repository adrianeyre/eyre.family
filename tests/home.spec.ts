import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';
import sharp from 'sharp';

const dialogs = [
  { button: 'Settings', title: 'Settings' },
  { button: /^Version: \d+\.\d+\.\d+/, title: 'Changelog' },
  { button: 'Privacy Policy', title: 'Privacy Policy' },
  { button: 'Terms and Conditions', title: 'Terms and Conditions' },
  { button: 'Cookie Policy', title: 'Cookie Policy' },
  { button: 'Accessibility', title: 'Accessibility' },
];

async function problems(page: Page) {
  const { violations } = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'])
    .analyze();
  return violations.map(({ id, nodes }) => `${id}: ${nodes.map((n) => n.html).join('\n')}`);
}

function luminance(colour: number[]) {
  const [r, g, b] = colour.map((c) =>
    c / 255 <= 0.04045 ? c / 255 / 12.92 : ((c / 255 + 0.055) / 1.055) ** 2.4,
  );
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(a: number[], b: number[]) {
  const [dark, light] = [luminance(a), luminance(b)].sort((x, y) => x - y);
  return (light + 0.05) / (dark + 0.05);
}

const overflow = (page: Page) =>
  page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);

test('introduces the family and links to each of them', async ({ page }) => {
  await page.goto('/');

  await expect(page.getByRole('heading', { level: 1 })).toHaveText('The Eyre Family');
  await expect(page.getByRole('link', { name: 'Adrian Eyre' })).toContainText('adrian.eyre.family');
  for (const [name, href] of [
    ['Adrian Eyre', 'https://adrianeyre.co.uk'],
    ['Martyn Eyre', 'https://martyn.eyre.family'],
    ['Website design', 'https://github.com/adrianeyre/eyre.family'],
  ] as const) {
    const link = page.getByRole('link', { name });
    await expect(link).toHaveAttribute('href', href);
    await expect(link).toHaveAttribute('target', '_blank');
    await expect(link).toHaveAccessibleName(/opens in a new tab/);
  }
});

test('tells search engines and link previews about itself', async ({ page, request }) => {
  await page.goto('/');
  const content = (selector: string) => page.locator(selector).getAttribute('content');

  expect((await page.title()).length).toBeLessThanOrEqual(60);
  const description = (await content('meta[name="description"]'))!;
  expect(description.length).toBeGreaterThan(70);
  expect(description.length).toBeLessThanOrEqual(160);

  const site = (await page.locator('link[rel="canonical"]').getAttribute('href'))!;
  expect(site).toMatch(/^https:\/\/.+\/$/);
  expect(await content('meta[property="og:url"]')).toBe(site);
  const share = (await content('meta[property="og:image"]'))!;
  expect(share.startsWith(site)).toBe(true);
  JSON.parse((await page.locator('script[type="application/ld+json"]').textContent())!);

  const icons = await page
    .locator('link[rel="icon"], link[rel="apple-touch-icon"], link[rel="manifest"]')
    .evaluateAll((links) => links.map((link) => (link as HTMLLinkElement).href));
  const manifest = await (await request.get('/site.webmanifest')).json();
  for (const url of [
    ...icons,
    ...manifest.icons.map(({ src }: { src: string }) => `/${src}`),
    share.replace(site, '/'),
    '/robots.txt',
    '/sitemap.xml',
  ]) {
    const response = await request.get(url);
    expect(response.ok(), url).toBe(true);
    // The preview server answers a missing file with the page itself.
    expect(response.headers()['content-type'], url).not.toContain('text/html');
  }
});

for (const { button, title } of dialogs) {
  test(`opens and closes ${title}`, async ({ page }) => {
    await page.goto('/');
    const opener = page.getByRole('button', { name: button });
    const dialog = page.getByRole('dialog', { name: title });

    await opener.focus();
    await page.keyboard.press('Enter');
    await expect(dialog).toBeVisible();
    expect(await problems(page)).toEqual([]);

    await page.keyboard.press('Escape');
    await expect(dialog).toBeHidden();
    await expect(opener).toBeFocused();

    await opener.click();
    await dialog.getByRole('button', { name: 'Close', exact: true }).click();
    await expect(dialog).toBeHidden();
  });
}

for (const mode of ['Light', 'Dark']) {
  for (const theme of ['Meadow', 'Coast', 'Heather']) {
    test(`has no accessibility problems in ${theme}, ${mode.toLowerCase()}`, async ({ page }) => {
      await page.goto('/');
      await page.getByRole('button', { name: 'Settings' }).click();
      await page.getByRole('radio', { name: mode }).check();
      await page.getByRole('radio', { name: theme }).check();
      expect(await problems(page)).toEqual([]);
      await page.keyboard.press('Escape');
      expect(await problems(page)).toEqual([]);
    });
  }
}

test('follows the device until a mode is chosen, and remembers the choice', async ({ page }) => {
  const picture = () =>
    page.locator('.scene img').evaluate((img) => (img as HTMLImageElement).currentSrc);
  const settings = page.getByRole('button', { name: 'Settings' });

  await page.emulateMedia({ colorScheme: 'dark' });
  await page.goto('/');
  await expect.poll(picture).toContain('evening');
  await page.emulateMedia({ colorScheme: 'light' });
  await expect.poll(picture).toContain('day');

  await settings.click();
  await expect(page.getByRole('radio', { name: 'System' })).toBeChecked();
  await page.getByRole('radio', { name: 'Dark' }).check();
  await page.getByRole('radio', { name: 'Coast' }).check();
  await expect.poll(picture).toContain('evening');

  await page.reload();
  await expect.poll(picture).toContain('evening');
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'coast');
  await settings.click();
  await expect(page.getByRole('radio', { name: 'Dark' })).toBeChecked();
  await expect(page.getByRole('radio', { name: 'Coast' })).toBeChecked();

  await page.getByRole('radio', { name: 'System' }).check();
  await expect.poll(picture).toContain('day');
});

test('changes the picture in view of the settings, with motion', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'light', reducedMotion: 'no-preference' });
  await page.goto('/');
  await page.getByRole('button', { name: 'Settings' }).click();
  await page.getByRole('radio', { name: 'Dark' }).check();
  await page.getByRole('radio', { name: 'Heather' }).check();
  await expect(page.locator('html')).toHaveAttribute('data-mode', 'dark');
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'heather');
  await expect
    .poll(() => page.locator('.scene img').evaluate((img) => (img as HTMLImageElement).currentSrc))
    .toContain('evening');

  // The window leaves the heading and the signpost uncovered.
  const settings = (await page.getByRole('dialog').boundingBox())!;
  for (const name of ['.intro p', '.signpost']) {
    const box = (await page.locator(name).boundingBox())!;
    expect(box.x + box.width, name).toBeLessThanOrEqual(settings.x);
  }

  await page.keyboard.press('Escape');
  await expect(page.getByRole('dialog')).toBeHidden();
});

for (const [width, height] of [
  [320, 568],
  [320, 256], // 1280×1024, zoomed to 400%
  [375, 812],
  [667, 375],
  [768, 1024],
  [1440, 900],
] as const) {
  test(`fits a ${width}×${height} screen`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await page.goto('/');
    expect(await overflow(page)).toBe(0);

    const box = async (name: string) => (await page.locator(name).boundingBox())!;
    const [heading, intro, cog, sign] = [
      await box('h1 '),
      await box('.intro'),
      await box('.settings-button'),
      await box('.signpost ul'),
    ];
    expect(sign.y).toBeGreaterThanOrEqual(intro.y + intro.height);
    expect(sign.x + sign.width).toBeLessThanOrEqual(width);

    // The words of the heading, rather than its box, stop short of the settings button.
    const words = await page.locator('h1').evaluate((h1) => {
      const range = document.createRange();
      range.selectNodeContents(h1);
      return Math.max(...[...range.getClientRects()].map(({ right }) => right).filter(Boolean));
    });
    const text = await page.locator('h1').evaluate((h1) => {
      const range = document.createRange();
      range.selectNodeContents(h1.firstChild!);
      return range.getBoundingClientRect().right;
    });
    expect(Math.min(words, text)).toBeLessThanOrEqual(cog.x);
    expect(heading.x).toBeGreaterThanOrEqual(0);

    for (const control of await page
      .locator('main a, main button, footer a, footer button')
      .all()) {
      const size = (await control.boundingBox())!;
      expect(Math.min(size.width, size.height)).toBeGreaterThanOrEqual(24);
    }

    await page.getByRole('button', { name: 'Cookie Policy' }).click();
    await expect(page.getByRole('dialog')).toBeVisible();
    expect(await overflow(page)).toBe(0);
  });
}

// Browser windows at common sizes. The lane and the sheep are along the foot of the picture.
test('keeps the lane, the sheep and the cottage in view', async ({ page }) => {
  for (const [width, height] of [
    [390, 844],
    [1280, 680],
    [1440, 780],
    [1728, 960],
    [1920, 950],
    [2560, 1300],
  ] as const) {
    await page.setViewportSize({ width, height });
    await page.goto('/');
    const { field, cottage } = await page.locator('.scene img').evaluate(async (element) => {
      const img = element as HTMLImageElement;
      await img.decode();
      const { offsetWidth: width, offsetHeight: height } = img;
      const cover = Math.max(width / img.naturalWidth, height / img.naturalHeight);
      const [wide, tall] = [img.naturalWidth * cover, img.naturalHeight * cover];
      const style = getComputedStyle(img);
      const numbers = (value: string) => value.match(/[\d.]+/g)!.map(Number);
      const [x, y] = numbers(style.objectPosition);
      const [originX, originY] = numbers(style.transformOrigin);
      const [closer] = numbers(style.transform);

      // Where the front door and the cottage's left wall are in the picture, and so on the screen.
      const [wall, door] = wide > tall ? [0.504, 0.745] : [0.43, 0.63];
      const onScreen = (at: number, size: number, box: number, position: number, origin: number) =>
        origin + (at * size - ((size - box) * position) / 100 - origin) * closer;
      const below = height - onScreen(door, tall, height, y, originY);
      return { field: below / height, cottage: onScreen(wall, wide, width, x, originX) };
    });
    expect(field, `below the front door at ${width}×${height}`).toBeGreaterThan(0.2);
    if (width > height) {
      const sign = (await page.locator('.signpost ul').boundingBox())!;
      expect(cottage, `the cottage at ${width}×${height}`).toBeGreaterThan(width / 2);
      expect(sign.x + sign.width, `the signpost at ${width}×${height}`).toBeLessThan(cottage);
    }
  }
});

test('starts with the whole view, and moves in on the cottage', async ({ page }) => {
  const zoom = () =>
    page.locator('.scene img').evaluate((img) => new DOMMatrix(getComputedStyle(img).transform).a);

  await page.goto('/');
  expect(await zoom(), 'with reduced motion').toBeCloseTo(1.35);

  await page.emulateMedia({ reducedMotion: 'no-preference' });
  await page.reload();
  expect(await zoom()).toBeLessThan(1.2);
  const lasts = await page.locator('.scene img').evaluate((img) => {
    const [approach] = img.getAnimations();
    return Number(approach.effect!.getComputedTiming().endTime);
  });
  expect(lasts).toBeLessThanOrEqual(5000);
  await expect.poll(zoom, { timeout: 8000 }).toBeCloseTo(1.35);
});

test('has Adrian on the left of the post and Martyn on the right', async ({ page }) => {
  for (const width of [360, 1440]) {
    await page.setViewportSize({ width, height: 800 });
    await page.goto('/');
    const adrian = (await page.getByRole('link', { name: 'Adrian Eyre' }).boundingBox())!;
    const martyn = (await page.getByRole('link', { name: 'Martyn Eyre' }).boundingBox())!;
    expect(adrian.x + adrian.width).toBeLessThan(martyn.x);
    expect(martyn.x + martyn.width).toBeLessThanOrEqual(width);
    expect(adrian.y).toBeCloseTo(martyn.y, 0);
  }
});

// axe cannot tell what is behind text that lies over a picture, so this measures it.
for (const [mode, zoom] of [
  ['light', 'end'],
  ['dark', 'end'],
  ['light', 'start'],
  ['dark', 'start'],
] as const) {
  test(`keeps the words readable over the ${mode} picture, at the ${zoom} of the zoom`, async ({
    page,
  }) => {
    await page.emulateMedia({ colorScheme: mode });
    for (const [width, height] of [
      [320, 568],
      [375, 812],
      [667, 375],
      [844, 390],
      [768, 1024],
      [1366, 768],
      [1440, 900],
      [1920, 600],
      [1920, 1080],
      [2560, 1080],
      [3440, 1440],
    ] as const) {
      await page.setViewportSize({ width, height });
      await page.goto('/');
      await page
        .locator('.scene img')
        .evaluate((img) => (img as HTMLImageElement).decode().catch(() => {}));
      const colour = await page
        .locator('.intro')
        .evaluate((intro) => getComputedStyle(intro).color.match(/\d+/g)!.map(Number));
      await page.addStyleTag({ content: '.intro, .settings-button { opacity: 0 }' });
      if (zoom === 'start') {
        await page.addStyleTag({ content: '.scene img { transform: none !important }' });
      }

      for (const [words, least] of [
        ['h1', 3],
        ['.intro p', 4.5],
      ] as const) {
        const clip = (await page.locator(words).boundingBox())!;
        const { data, info } = await sharp(await page.screenshot({ clip }))
          .removeAlpha()
          .raw()
          .toBuffer({ resolveWithObject: true });
        let worst = Infinity;
        for (let i = 0; i < data.length; i += info.channels) {
          worst = Math.min(worst, contrast(colour, [data[i], data[i + 1], data[i + 2]]));
        }
        expect(worst, `${words} at ${width}×${height}`).toBeGreaterThan(least);
      }
    }
  });
}

test('copes with the text spacing that WCAG 1.4.12 asks for', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 568 });
  await page.goto('/');
  await page.addStyleTag({
    content: `* { line-height: 1.5 !important; letter-spacing: 0.12em !important; word-spacing: 0.16em !important; }
      p { margin-bottom: 2em !important; }`,
  });
  expect(await overflow(page)).toBe(0);
  const intro = (await page.locator('.intro').boundingBox())!;
  const sign = (await page.locator('.signpost ul').boundingBox())!;
  expect(sign.y).toBeGreaterThanOrEqual(intro.y + intro.height);
});
