# Search and sharing

[Back to the README](../README.md)

- **The address** is `SITE_URL` in `vite.config.ts`. The canonical link, link previews, structured
  data, `robots.txt` and `sitemap.xml` all use it.
- **Title and description** are in `index.html`. The tests keep the title within 60 characters and
  the description within 160, so that search engines can show them whole.
- **Structured data** describes the website and the page, and mentions Adrian and Martyn.
  Adrian has the same identifier there as on adrianeyre.co.uk.
- **Link previews** use `public/share.jpg`, 1200 by 630 pixels. [Pictures](pictures.md) says how to
  make it again.

## Icons

| File                    | Used by                                              |
| ----------------------- | ---------------------------------------------------- |
| `favicon.svg`           | Current desktop browsers                             |
| `favicon.ico`           | Older browsers and tools: 16, 32 and 48 pixels       |
| `icon-96.png`           | Browsers without SVG icons, and search results       |
| `apple-touch-icon.png`  | iPhone and iPad home screens                         |
| `icon-192.png`, `-512`  | Android and desktop shortcuts, through the manifest  |
| `icon-maskable-512.png` | Android launchers that crop icons to their own shape |

They are all drawn from `art/icon.svg`.
