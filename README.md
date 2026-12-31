# The Eyre Family

The home page of the Eyre family, at [eyre.family](https://eyre.family): a cottage at the end of a
winding lane, and a signpost to each member of the family's own website.

![The home page by day: the heading and a signpost to Adrian's and Martyn's websites on the left, and a whitewashed cottage filling the rest](docs/images/home-day.jpg)

It is one static page, built with [Vite](https://vite.dev) and TypeScript and published to GitHub
Pages. It has a light and a dark mode, three colour themes, and is built to meet WCAG 2.2 at
Level AA.

## Quick start

You need [Node.js](https://nodejs.org) 26.15.1 or later and [pnpm](https://pnpm.io) 12.

```sh
git clone https://github.com/adrianeyre/eyre.family.git
cd eyre.family
pnpm install
pnpm run dev
```

Then open <http://localhost:5847>. [Getting started](docs/getting-started.md) has the rest.

## Documentation

| Guide                                      | What is in it                                            |
| ------------------------------------------ | -------------------------------------------------------- |
| [Getting started](docs/getting-started.md) | Installing, running, building, and every command         |
| [Editing the site](docs/editing.md)        | Where things are, adding someone, themes and policies    |
| [Design](docs/design.md)                   | The rules behind the layout, colour and motion           |
| [Testing](docs/testing.md)                 | What is checked, and how to run it                       |
| [Accessibility](docs/accessibility.md)     | How the page meets WCAG 2.2 AA, and what to keep in mind |
| [Search and sharing](docs/seo.md)          | Metadata, link previews, the sitemap and icons           |
| [CI and releases](docs/ci-and-releases.md) | The workflows, versions, the changelog and the domain    |
| [Pictures](docs/pictures.md)               | The 3D countryside, and how to render it again           |

## Screenshots

|                                  Evening, in dark mode                                  |                                Settings                                 |
| :-------------------------------------------------------------------------------------: | :---------------------------------------------------------------------: |
| ![The home page in the evening, with lit cottage windows](docs/images/home-evening.jpg) | ![The settings window: mode and colour theme](docs/images/settings.jpg) |

|                       On a phone                       |                            On a phone, evening                            |                         The changelog                         |
| :----------------------------------------------------: | :-----------------------------------------------------------------------: | :-----------------------------------------------------------: |
| ![The home page on a phone](docs/images/phone-day.jpg) | ![The home page on a phone in the evening](docs/images/phone-evening.jpg) | ![The changelog window on a phone](docs/images/changelog.jpg) |
