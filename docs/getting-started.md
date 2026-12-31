# Getting started

[Back to the README](../README.md)

## What you need

| Tool                          | Version          | Where it is set                    |
| ----------------------------- | ---------------- | ---------------------------------- |
| [Node.js](https://nodejs.org) | 26.15.1 or later | `.nvmrc`                           |
| [pnpm](https://pnpm.io)       | 12.31.0          | `packageManager` in `package.json` |

With [nvm](https://github.com/nvm-sh/nvm), `nvm install` reads `.nvmrc`. If you have any recent
pnpm, it switches to the right version by itself.

## Set up

```sh
git clone https://github.com/adrianeyre/eyre.family.git
cd eyre.family
pnpm install
pnpm exec playwright install   # the browsers, needed only for the tests
```

There are no environment variables or secrets.

## Run it

```sh
pnpm run dev
```

The site is at <http://localhost:5847>, and reloads as you edit. To see it as it will be published:

```sh
pnpm run build
pnpm run preview
```

That one is at <http://localhost:4847>. Both ports are set in `vite.config.ts`, away from Vite's
defaults. If a port is taken, the server stops and says so.

## Every command

| Command                 | What it does                                               |
| ----------------------- | ---------------------------------------------------------- |
| `pnpm run dev`          | Serves the site, reloading as you edit                     |
| `pnpm run build`        | Builds the site into `dist/`                               |
| `pnpm run preview`      | Serves what was built                                      |
| `pnpm run check`        | Everything that CI checks, one after another               |
| `pnpm run format`       | Formats every file with Prettier                           |
| `pnpm run format:check` | Checks the formatting                                      |
| `pnpm run lint`         | Checks the HTML with html-validate, the CSS with stylelint |
| `pnpm run typecheck`    | Checks the types                                           |
| `pnpm run test`         | Tests the built site in three browsers                     |

## If something goes wrong

- **Firefox will not start in the tests on a Mac.** This has been seen with "Could not find profile
  folder". Run `pnpm run test --project=chromium --project=webkit`, and let CI test Firefox.
- **A test needs a browser that is missing.** Run `pnpm exec playwright install` again. Each version
  of Playwright has its own browsers.
