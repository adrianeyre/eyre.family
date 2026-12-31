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
  applyMode();
}

for (const setting of ['mode', 'theme'] as const) {
  const saved = root.dataset[setting];
  const choice = settings.querySelector<HTMLInputElement>(
    `[name="${setting}"][value="${CSS.escape(saved ?? defaults[setting])}"]`,
  );
  if (choice) choice.checked = true;
}
applyMode();

settings.addEventListener('change', ({ target }) => {
  const { name, value } = target as HTMLInputElement;
  save(name as Setting, value);
});
