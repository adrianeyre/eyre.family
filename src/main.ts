const root = document.documentElement;
const settings = document.querySelector<HTMLElement>('#settings-form')!;
const defaults = { mode: 'system', theme: 'meadow' };
type Setting = keyof typeof defaults;

/** The picture and the browser's own colours follow the device unless a mode has been chosen. */
const byMode = [
  ...document.querySelectorAll<HTMLSourceElement | HTMLMetaElement>(
    'source[data-mode], meta[name="theme-color"]',
  ),
].map((element) => ({ element, media: element.media }));

function applyMode() {
  const { mode } = root.dataset;
  for (const { element, media } of byMode) {
    element.media =
      mode === 'light' || mode === 'dark'
        ? media.replace(/\(prefers-color-scheme: (\w+)\)/, (_, when) =>
            when === mode ? 'all' : 'not all',
          )
        : media;
  }
}

function save(setting: Setting, value: string) {
  if (value === defaults[setting]) delete root.dataset[setting];
  else root.dataset[setting] = value;
  try {
    if (value === defaults[setting]) localStorage.removeItem(`eyre-family:${setting}`);
    else localStorage.setItem(`eyre-family:${setting}`, value);
  } catch {
    // Storage is blocked, so the choice lasts until the page is closed.
  }
}

for (const setting of ['mode', 'theme'] as const) {
  const saved = root.dataset[setting];
  const choice = settings.querySelector<HTMLInputElement>(
    `[name="${setting}"][value="${CSS.escape(saved ?? defaults[setting])}"]`,
  );
  if (choice) choice.checked = true;
}
applyMode();

/** Fetches the other time of day before it is asked for, so that it can fade in whole. */
function fetchOtherPicture() {
  const source = [...document.querySelectorAll<HTMLSourceElement>('.scene source')].find(
    ({ dataset, media }) =>
      Boolean(dataset.mode) === !isEvening() &&
      matchMedia(media.replace(/\(prefers-color-scheme: \w+\)/, 'all').replace('not all', 'all'))
        .matches,
  );
  if (!source) return;
  const picture = new Image();
  picture.sizes = source.sizes;
  picture.srcset = source.srcset;
}

const picture = document.querySelector<HTMLImageElement>('.scene img')!;
void picture.decode().finally(() => picture.classList.add('near'));
const isEvening = () => picture.currentSrc.includes('evening');
const calm = matchMedia('(prefers-reduced-motion: reduce)');

document
  .querySelector('.settings-button')!
  .addEventListener('click', fetchOtherPicture, { once: true });

settings.addEventListener('change', ({ target }) => {
  const { name, value } = target as HTMLInputElement;
  const apply = () => {
    save(name as Setting, value);
    applyMode();
  };
  if (calm.matches || !document.startViewTransition) return apply();

  root.style.setProperty('--change', name === 'mode' ? '700ms' : '200ms');
  document.startViewTransition(async () => {
    apply();
    // The page holds still until the picture is ready, so never for long.
    await Promise.race([
      picture.decode().catch(() => {}),
      new Promise((done) => setTimeout(done, 300)),
    ]);
  });
});
