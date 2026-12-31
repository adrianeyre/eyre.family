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
    page
      .locator('.scene img')
      .first()
      .first()
      .evaluate((img) => (img as HTMLImageElement).currentSrc);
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
    .poll(() =>
      page
        .locator('.scene img')
        .first()
        .evaluate((img) => (img as HTMLImageElement).currentSrc),
    )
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

/** Where the walls and chimneys of the cottage are on the screen, once the view has moved in. */
const cottage = (page: Page) =>
  page.locator('.view').evaluate((view) => {
    const { left, top, width } = view.getBoundingClientRect();
    // Its edges in the picture, in the picture's own pixels.
    const [wide, west, east, chimneys, step] =
      innerWidth > innerHeight ? [6000, 3022, 3450, 1683, 2035] : [1800, 778, 1228, 1937, 2305];
    const pixel = width / wide;
    return {
      left: left + west * pixel,
      right: left + east * pixel,
      top: top + chimneys * pixel,
      bottom: top + step * pixel,
    };
  });

test('ends with the words in the first third and the cottage in the rest', async ({ page }) => {
  for (const [width, height] of [
    [1280, 680],
    [1440, 780],
    [1440, 900],
    [1728, 960],
    [1920, 950],
    [2560, 1300],
  ] as const) {
    await page.setViewportSize({ width, height });
    await page.goto('/');
    const size = `at ${width}×${height}`;
    const house = await cottage(page);
    const hero = (await page.locator('.hero').boundingBox())!;
    expect(house.left, size).toBeGreaterThan(width * 0.36);
    expect(house.right, size).toBeLessThanOrEqual(width);
    expect((house.left + house.right) / 2 / width, size).toBeCloseTo(2 / 3, 1);
    expect(house.bottom - house.top, size).toBeGreaterThan(hero.height * 0.65);
    expect(house.top, size).toBeGreaterThanOrEqual(0);
    expect(house.bottom, size).toBeLessThan(hero.height);
    for (const name of ['h1 span', '.intro p', '.signpost ul']) {
      const right = await page.locator(name).evaluate((element) => {
        const range = document.createRange();
        range.selectNodeContents(element);
        return range.getBoundingClientRect().right;
      });
      expect(right, `${name} ${size}`).toBeLessThan(Math.min(house.left, width * 0.38));
    }
  }
});

test('stacks the title, the cottage and the signpost on a phone', async ({ page }) => {
  for (const [width, height] of [
    [360, 740],
    [390, 844],
    [430, 932],
    [768, 1024],
  ] as const) {
    await page.setViewportSize({ width, height });
    await page.goto('/');
    const size = `at ${width}×${height}`;
    const house = await cottage(page);
    const third = (await page.locator('.hero').boundingBox())!.height / 3;
    const intro = (await page.locator('.intro').boundingBox())!;
    const sign = (await page.locator('.signpost ul').boundingBox())!;
    expect(intro.y + intro.height, size).toBeLessThan(third);
    expect(house.top, size).toBeGreaterThan(third * 0.9);
    expect(house.bottom, size).toBeLessThan(third * 2.1);
    expect(house.left, size).toBeGreaterThan(0);
    expect(house.right, size).toBeLessThan(width);
    expect(sign.y, size).toBeGreaterThan(third * 2);
  }
});

test('starts with the whole view, and moves in on the cottage', async ({ page }) => {
  const view = page.locator('.view');
  const zoom = () => view.evaluate((v) => new DOMMatrix(getComputedStyle(v).transform).a);

  await page.goto('/');
  expect(await zoom(), 'with reduced motion').toBe(1);

  await page.emulateMedia({ reducedMotion: 'no-preference' });
  await page.reload();
  const start = await view.evaluate((v) => {
    const [approach] = v.getAnimations();
    approach.pause();
    approach.currentTime = 0;
    const { left, top, right, bottom, width } = v.getBoundingClientRect();
    const hero = document.querySelector('.hero')!.getBoundingClientRect();
    const lasts = Number(approach.effect!.getComputedTiming().endTime);
    approach.play();
    return {
      covers: left <= 0.5 && top <= 0.5 && right >= hero.right - 0.5 && bottom >= hero.bottom - 0.5,
      closer: v.clientWidth / width,
      lasts,
    };
  });
  expect(start.covers).toBe(true);
  expect(start.closer).toBeGreaterThan(3);
  expect(start.lasts).toBeLessThanOrEqual(5000);
  await expect.poll(zoom, { timeout: 8000 }).toBe(1);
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
        .locator('.scene')
        .evaluate((scene) =>
          Promise.all(
            [...scene.querySelectorAll('img')].map((img) => img.decode().catch(() => {})),
          ),
        );
      const colour = await page
        .locator('.intro')
        .evaluate((intro) => getComputedStyle(intro).color.match(/\d+/g)!.map(Number));
      await page.addStyleTag({ content: '.intro, .settings-button { opacity: 0 }' });
      if (zoom === 'start') {
        // The haze that is behind the words at the end is not there yet.
        await page.emulateMedia({ colorScheme: mode, reducedMotion: 'no-preference' });
        await page.evaluate(() => {
          for (const animation of document.getAnimations()) {
            const { target, pseudoElement } = animation.effect as KeyframeEffect;
            if (target!.matches('.view') || pseudoElement === '::after') {
              animation.pause();
              animation.currentTime = 0;
            } else animation.finish();
          }
        });
      }

      for (const [words, least] of [
        ['h1', 3],
        ['.intro p', 4.5],
      ] as const) {
        // Where the words are, rather than their box, which is as wide as the page.
        const clip = await page.locator(words).evaluate((element) => {
          const range = document.createRange();
          const text = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
          const lines: DOMRect[] = [];
          while (text.nextNode()) {
            range.selectNodeContents(text.currentNode);
            lines.push(...range.getClientRects());
          }
          const x = Math.min(...lines.map(({ left }) => left));
          const y = Math.min(...lines.map(({ top }) => top));
          return {
            x,
            y,
            width: Math.max(...lines.map(({ right }) => right)) - x,
            height: Math.max(...lines.map(({ bottom }) => bottom)) - y,
          };
        });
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
