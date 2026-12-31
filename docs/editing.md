# Editing the site

[Back to the README](../README.md)

## Where things are

| Path             | What it is                                                    |
| ---------------- | ------------------------------------------------------------- |
| `index.html`     | The page, its metadata, and the windows that the footer opens |
| `src/style.css`  | Every style, with the colours at the top                      |
| `src/main.ts`    | The settings: saving them, and applying them                  |
| `src/scene/`     | The pictures of the countryside                               |
| `public/`        | Icons, the web manifest and the picture for link previews     |
| `vite.config.ts` | The build, the site's address, the ports, and the changelog   |
| `tests/`         | The browser tests                                             |
| `art/`           | What the pictures and icons are made from                     |

## Add someone to the signpost

Copy the `<li>` inside `<nav class="signpost">` in `index.html`, and change the address and the
words. Arms point left and right in turn, so a third goes on the left, below Adrian's. Keep `target="_blank"`, and the hidden words "(opens in a
new tab)" that go with it.

## Colours and themes

There are three themes: Meadow, Coast and Heather. Each is a short list of colours at the top of
`src/style.css`, given as `light-dark(light, dark)`. To add one:

1. Copy a `:root[data-theme='…']` block and change its colours.
2. Copy a choice in the settings window in `index.html`, and add its `.swatch-…` colour.
3. Add its name to the themes in `tests/home.spec.ts`, which then checks its contrast.

## The windows

Each window is a `<dialog>` in `index.html`. The buttons open and close them with `command` and
`commandfor`, so they need no JavaScript. If you change what the site stores or loads, update the
privacy and cookie policies, and their dates.

The changelog window is filled in from `CHANGELOG.md` when the site is built.
