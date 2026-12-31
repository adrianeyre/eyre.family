import { readFileSync } from 'node:fs';
import { marked } from 'marked';
import { defineConfig, type Plugin } from 'vite';

// Where the site is published. Everything that needs a full address (the canonical link, link
// previews, the sitemap) gets it from here. Settings → Pages → Custom domain must match.
const SITE_URL = 'https://eyre.family/';

/** CHANGELOG.md as HTML, with its headings moved down to sit under the window's own title. */
function changelog(): string {
  const text = readFileSync('CHANGELOG.md', 'utf8').replace(/^# .*\n/, '');
  if (!text.trim()) return '<p>Nothing has been released yet.</p>';
  const html = marked.parse(text, { async: false });
  return html
    .replace(/<(\/?)h([1-4])/g, (_, end, level) => `<${end}h${level < 3 ? 3 : Number(level) + 1}`)
    .replaceAll(
      /<a (.*?)<\/a>/g,
      '<a target="_blank" rel="noopener" $1<span class="visually-hidden"> (opens in a new tab)</span></a>',
    );
}

function page(): Plugin {
  return {
    name: 'page',
    transformIndexHtml: {
      order: 'pre',
      handler: (html) => {
        const { version } = JSON.parse(readFileSync('package.json', 'utf8'));
        return html
          .replaceAll('%SITE_URL%', SITE_URL)
          .replace('%VERSION%', version)
          .replace('%CHANGELOG%', () => changelog());
      },
    },
    generateBundle() {
      this.emitFile({
        type: 'asset',
        fileName: 'robots.txt',
        source: `User-agent: *\nAllow: /\n\nSitemap: ${SITE_URL}sitemap.xml\n`,
      });
      this.emitFile({
        type: 'asset',
        fileName: 'sitemap.xml',
        source: `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url><loc>${SITE_URL}</loc></url>
</urlset>
`,
      });
    },
  };
}

export default defineConfig({
  // Relative URLs, so the same build works at eyre.family and at adrianeyre.github.io/eyre.family/.
  base: './',
  plugins: [page()],
  // Not Vite's default ports, which other projects use.
  server: { port: 5847, strictPort: true },
  preview: { port: 4847, strictPort: true },
});
