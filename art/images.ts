/**
 * Makes every picture the site serves, from art/icon.svg and the renders of art/scene.py:
 *
 *   node art/images.ts <folder of renders>
 *
 * The folder holds day-landscape.png, day-portrait.png, day-landscape-close.png,
 * day-portrait-close.png, and the same for evening. Any that are missing are left as they were.
 * Without a folder, only the icons are made.
 */
import { existsSync } from 'node:fs';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import sharp from 'sharp';

const renders = process.argv[2];

if (renders) {
  await mkdir('src/scene', { recursive: true });
  // A little more colour than the render has.
  const grade = {
    day: { brightness: 1.08, saturation: 1.22 },
    evening: { brightness: 1.04, saturation: 1.15 },
  };
  const sizes = {
    landscape: [1600, 2400, 3600, 6000],
    portrait: [900, 1800],
    'landscape-close': [1600, 3000, 4752],
    'portrait-close': [1045, 2090],
  };
  for (const time of ['day', 'evening'] as const) {
    for (const [shape, widths] of Object.entries(sizes)) {
      const source = `${renders}/${time}-${shape}.png`;
      if (!existsSync(source)) continue;
      await Promise.all(
        widths.map((width) =>
          sharp(source)
            .resize({ width })
            .modulate(grade[time])
            .avif({ quality: width > 2000 ? 50 : 58, effort: 6 })
            .toFile(`src/scene/${time}-${shape}-${width}.avif`),
        ),
      );
    }
  }
  // For the few browsers without AVIF.
  if (existsSync(`${renders}/day-landscape.png`)) {
    await sharp(`${renders}/day-landscape.png`)
      .resize({ width: 2400 })
      .modulate(grade.day)
      .jpeg({ quality: 80, mozjpeg: true })
      .toFile('src/scene/day-landscape-2400.jpg');
  }
}

const square = await readFile('art/icon.svg', 'utf8');
// Browser tabs and Android's launcher show the icon as it is, so its corners are rounded here.
const rounded = square
  .replace(
    '</defs>',
    '<clipPath id="tile"><rect width="512" height="512" rx="112" /></clipPath></defs>',
  )
  .replace(/(<\/defs>)([\s\S]*)(<\/svg>)/, '$1<g clip-path="url(#tile)">$2</g>$3');
// Android crops this one to a shape of its own, so the picture keeps to the middle.
const maskable = square.replace('viewBox="0 0 512 512"', 'viewBox="-32 -32 576 576"');

const png = (svg: string, size: number) =>
  sharp(Buffer.from(svg), { density: 288 }).resize(size, size).png({ compressionLevel: 9 });

await writeFile('public/favicon.svg', rounded);
await png(rounded, 96).toFile('public/icon-96.png');
await png(rounded, 192).toFile('public/icon-192.png');
await png(rounded, 512).toFile('public/icon-512.png');
// iOS rounds the corners itself.
await png(square, 180).toFile('public/apple-touch-icon.png');
await png(maskable, 512).flatten({ background: '#2f86c4' }).toFile('public/icon-maskable-512.png');

// An .ico file is a short index followed by PNGs.
const icons = await Promise.all(
  [16, 32, 48].map(async (size) => ({ size, data: await png(rounded, size).toBuffer() })),
);
const index = Buffer.alloc(6 + 16 * icons.length);
index.writeUInt16LE(1, 2);
index.writeUInt16LE(icons.length, 4);
let at = index.length;
icons.forEach(({ size, data }, i) => {
  const entry = 6 + 16 * i;
  index.writeUInt8(size, entry);
  index.writeUInt8(size, entry + 1);
  index.writeUInt16LE(1, entry + 4);
  index.writeUInt16LE(32, entry + 6);
  index.writeUInt32LE(data.length, entry + 8);
  index.writeUInt32LE(at, entry + 12);
  at += data.length;
});
await writeFile('public/favicon.ico', Buffer.concat([index, ...icons.map(({ data }) => data)]));
