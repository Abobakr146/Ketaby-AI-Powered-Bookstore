import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import {
  CHROME,
  CLIPS_DIR,
  FFMPEG,
  RAW_DIR,
  ROOT,
  ensureDir,
  launchBrowser,
} from '../lib/recorder.mjs';

const GRAPHICS_DIR = path.join(ROOT, 'graphics');
const SCRIPT = JSON.parse(fs.readFileSync(path.join(ROOT, 'script.json'), 'utf8'));
const FPS = 30;

const CHAPTERS = [
  {
    id: 'ch1',
    number: '01',
    active: 0,
    tag: 'Reading journey',
    title: 'From checkout<br>to <em>reading</em>',
    subtitle: 'Buy in moments. Read in the browser. Pick up right where you left off.',
  },
  {
    id: 'ch2',
    number: '02',
    active: 1,
    tag: 'Recommendations',
    title: 'A shelf that<br><em>knows you</em>',
    subtitle: 'Personalized picks with reasons you can see — tuned by your goals, shelf, and history.',
  },
  {
    id: 'ch3',
    number: '03',
    active: 2,
    tag: 'Semantic search',
    title: 'Search<br><em>by meaning</em>',
    subtitle: 'Natural-language search across the full text of every open-access book.',
  },
  {
    id: 'ch4',
    number: '04',
    active: 3,
    tag: 'Moderation &amp; admin',
    title: 'Trust,<br><em>by design</em>',
    subtitle: 'AI-assisted review moderation and complete operational control in one console.',
  },
];

const STEPS = [
  ['01', 'Reading journey'],
  ['02', 'Recommendations'],
  ['03', 'Semantic search'],
  ['04', 'Moderation &amp; admin'],
];

const GRAPHICS = [
  { id: 'intro', file: 'intro.html', duration: 14.8 },
  ...CHAPTERS.map((c) => ({ id: c.id, file: `${c.id}.html`, duration: 2.5, chapter: c })),
  { id: 'outro', file: 'outro.html', duration: 11.8 },
];

function buildChapters() {
  const template = fs.readFileSync(path.join(GRAPHICS_DIR, 'chapter.template.html'), 'utf8');
  for (const c of CHAPTERS) {
    const steps = STEPS.map(([num, label], i) => {
      const cls = i === c.active ? 'step active' : i < c.active ? 'step done' : 'step';
      return `<div class="${cls}"><div class="bar"><i></i></div><div class="cap"><span class="num">${num}</span><span class="label">${label}</span></div></div>`;
    }).join('\n      ');
    const html = template
      .replaceAll('%%NUMBER%%', c.number)
      .replaceAll('%%TAG%%', c.tag)
      .replaceAll('%%TITLE%%', c.title)
      .replaceAll('%%SUBTITLE%%', c.subtitle)
      .replaceAll('%%ACTIVE%%', String(c.active))
      .replaceAll('%%STEPS%%', steps);
    fs.writeFileSync(path.join(GRAPHICS_DIR, `${c.id}.html`), html);
  }
}

function fileUrl(name) {
  return `file://${path.join(GRAPHICS_DIR, name)}`;
}

async function preparePage(browser, file) {
  const ctx = await browser.newContext({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
  const page = await ctx.newPage();
  page.on('pageerror', (err) => console.error('[graphics pageerror]', String(err).slice(0, 300)));
  await page.goto(fileUrl(file), { waitUntil: 'load' });
  await page.evaluate(async () => {
    const weights = ['400 64px Fraunces', '500 64px Fraunces', '600 64px Fraunces', '400 32px Newsreader', '500 32px Newsreader', '600 24px "DM Sans"', '700 18px "DM Sans"'];
    await Promise.all(weights.map((w) => document.fonts.load(w).catch(() => null)));
    await document.fonts.ready;
    const imgs = [...document.images];
    await Promise.all(
      imgs.map((img) =>
        img.complete && img.naturalWidth > 0
          ? Promise.resolve()
          : new Promise((resolve) => {
              img.onload = resolve;
              img.onerror = resolve;
            })
      )
    );
  });
  await page.waitForTimeout(180);
  return { ctx, page };
}

async function snapOnly(browser) {
  const snaps = [
    { file: 'intro.html', t: 0.9 },
    { file: 'intro.html', t: 3.2 },
    { file: 'intro.html', t: 7.8 },
    { file: 'intro.html', t: 9.9 },
    { file: 'intro.html', t: 12.6 },
    { file: 'ch1.html', t: 1.1 },
    { file: 'ch2.html', t: 1.1 },
    { file: 'ch3.html', t: 1.1 },
    { file: 'ch4.html', t: 1.1 },
    { file: 'outro.html', t: 2.2 },
    { file: 'outro.html', t: 6.6 },
    { file: 'outro.html', t: 9.8 },
  ];
  ensureDir(path.join(ROOT, 'shots'));
  for (const snap of snaps) {
    const { ctx, page } = await preparePage(browser, snap.file);
    await page.evaluate((t) => window.renderAt(t), snap.t);
    await page.waitForTimeout(80);
    const out = path.join(ROOT, 'shots', `gfx-${snap.file.replace('.html', '')}-${String(snap.t).replace('.', '_')}.jpg`);
    await page.screenshot({ path: out, type: 'jpeg', quality: 92 });
    await ctx.close();
    console.log('snap', out);
  }
}

async function renderOne(browser, gfx) {
  const dir = path.join(RAW_DIR, 'graphics', gfx.id);
  fs.rmSync(dir, { recursive: true, force: true });
  ensureDir(dir);
  const { ctx, page } = await preparePage(browser, gfx.file);
  const total = Math.round(gfx.duration * FPS);
  const t0 = Date.now();
  for (let i = 0; i < total; i += 1) {
    const t = i / FPS;
    await page.evaluate((time) => window.renderAt(time), t);
    const out = path.join(dir, `f_${String(i).padStart(5, '0')}.jpg`);
    await page.screenshot({ path: out, type: 'jpeg', quality: 95 });
  }
  await ctx.close();
  // ffmpeg expects sequential files starting at 0; ffmpeg image2 sequence can use start_number 0.
  const outFile = path.join(CLIPS_DIR, `gfx_${gfx.id}.mp4`);
  execFileSync(
    FFMPEG,
    [
      '-y',
      '-hide_banner',
      '-loglevel', 'error',
      '-framerate', String(FPS),
      '-start_number', '0',
      '-i', path.join(dir, 'f_%05d.jpg'),
      '-frames:v', String(total),
      '-vf', 'scale=1920:1080:flags=lanczos,format=yuv420p',
      '-c:v', 'libx264',
      '-preset', 'medium',
      '-crf', '15',
      '-r', String(FPS),
      '-movflags', '+faststart',
      '-an',
      outFile,
    ],
    { stdio: 'pipe' }
  );
  console.log(`✓ gfx_${gfx.id}: ${total} frames, ${gfx.duration}s (${((Date.now() - t0) / 1000).toFixed(1)}s render)`);
}

async function main() {
  buildChapters();
  const browser = await launchBrowser();
  try {
    if (process.argv.includes('--snap')) {
      await snapOnly(browser);
      return;
    }
    const onlyArg = process.argv.find((a) => a.startsWith('--only='));
    const only = onlyArg ? onlyArg.split('=')[1].split(',') : null;
    ensureDir(CLIPS_DIR);
    for (const gfx of GRAPHICS) {
      if (only && !only.includes(gfx.id)) continue;
      await renderOne(browser, gfx);
    }
  } finally {
    await browser.close();
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
