# Testing

[Back to the README](../README.md)

```sh
pnpm run check                             # everything
pnpm run test                              # only the browser tests
pnpm run test --project=chromium           # in one browser
pnpm run test --project=chromium --headed  # and watch it
```

The tests build the site and test the result, in Chromium, Firefox and WebKit. They are in
`tests/home.spec.ts`, and check that:

- the links go where they should, and say that they open a new tab
- the metadata is there, and every icon and file that it names exists
- each window opens and closes with the keyboard and the mouse, and gives the focus back
- [axe](https://github.com/dequelabs/axe-core) finds no accessibility problems, in every theme and
  mode, with each window open
- the site follows the device's mode until one is chosen, and remembers the choice
- the page fits screens from 320 pixels wide, and one zoomed to 400%
- the heading and introduction have enough contrast with the part of the picture behind them. Axe
  cannot tell, so the test measures the pixels.
