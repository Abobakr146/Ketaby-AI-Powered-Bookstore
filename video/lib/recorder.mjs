import { chromium } from 'playwright-core';
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

export const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
export const RAW_DIR = path.join(ROOT, 'raw');
export const CLIPS_DIR = path.join(ROOT, 'raw', 'clips');
export const SHOTS_DIR = path.join(ROOT, 'shots');

export const CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
export const FFMPEG = '/Applications/kdenlive.app/Contents/MacOS/ffmpeg';
export const FFPROBE = '/Applications/kdenlive.app/Contents/MacOS/ffprobe';
export const PYTHON = path.resolve(ROOT, '..', 'venv', 'bin', 'python');

export const STORE_URL = 'http://localhost:5174/';
export const ADMIN_URL = 'http://localhost:5175/admin/';
export const API_URL = 'http://localhost:8000';

export const READER_EMAIL = 'nora.hassan@ketaby.demo';
export const READER_PASSWORD = 'Ketaby2026!';
export const ADMIN_EMAIL = 'admin@example.com';
export const ADMIN_PASSWORD = 'KetabyAdmin!2026';

export const BOOK_IDS = {
  circular: '8ea7f542-2f81-4559-b832-46a1ce753bcc',
  fluidPower: '94c80e87-dbab-4857-b8f2-c40029894f2c',
  automotive: '0575a5e8-4b68-4335-bfe8-4e375614341a',
};

export function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

export function ensureDir(dir) {
  fs.mkdirSync(dir, { recursive: true });
}

export async function launchBrowser() {
  return chromium.launch({
    executablePath: CHROME,
    headless: true,
    args: [
      '--no-sandbox',
      '--hide-scrollbars',
      '--force-device-scale-factor=1',
      '--disable-features=Translate,BackForwardCache',
      '--font-render-hinting=none',
      '--disable-lcd-text',
    ],
  });
}

export async function newPage(browser) {
  const context = await browser.newContext({
    viewport: { width: 1920, height: 1080 },
    deviceScaleFactor: 1,
    locale: 'en-US',
    timezoneId: 'UTC',
  });
  const page = await context.newPage();
  page.on('pageerror', (err) => console.error(`[pageerror] ${String(err).slice(0, 300)}`));
  page.on('console', (msg) => {
    if (msg.type() === 'error') {
      const text = msg.text();
      if (!text.includes('401') && !text.includes('Failed to load resource')) {
        console.error(`[console] ${text.slice(0, 300)}`);
      }
    }
  });
  return { context, page };
}

export async function fetchTextFromClipboard() {
  return '';
}

// --- Visual layer -----------------------------------------------------------

const overlaySource = fs.readFileSync(path.join(ROOT, 'lib', 'overlay.js'), 'utf8');

export async function applyZoom(page) {
  await page.evaluate(() => {
    document.documentElement.style.zoom = '1.3333333333';
  });
  await sleep(120);
}

export async function installOverlay(page) {
  await page.evaluate((source) => {
    // eslint-disable-next-line no-new-func
    new Function(source)();
  }, overlaySource);
}

export async function waitForAppReady(page) {
  await page.waitForLoadState('networkidle').catch(() => {});
  await page
    .waitForFunction(
      () => {
        const text = document.body?.innerText || '';
        return !text.includes('Loading the shelves…') && !text.includes('Opening your library');
      },
      { timeout: 12000 }
    )
    .catch(() => {});
  await sleep(500);
}

export async function signInStore(page) {
  const result = await page.evaluate(
    async ([email, password]) => {
      const res = await fetch('/api/auth/signin/', {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password }),
      });
      return { ok: res.ok, status: res.status };
    },
    [READER_EMAIL, READER_PASSWORD]
  );
  if (!result.ok) throw new Error(`Store sign in failed: ${result.status}`);
}

export async function prepareStorePage(page, { skipAuth = false } = {}) {
  await page.goto(STORE_URL, { waitUntil: 'domcontentloaded' });
  await waitForAppReady(page);
  if (!skipAuth) {
    await signInStore(page);
    await page.reload({ waitUntil: 'domcontentloaded' });
    await waitForAppReady(page);
  }
  await applyZoom(page);
  await installOverlay(page);
  await page.evaluate(() => window.scrollTo(0, 0));
  await sleep(250);
}

export async function prepareReaderPage(page, bookId) {
  await page.goto(STORE_URL, { waitUntil: 'domcontentloaded' });
  await waitForAppReady(page);
  await signInStore(page);
  await page.goto(`${STORE_URL}read/${bookId}`, { waitUntil: 'domcontentloaded' });
  await page.waitForSelector('.reader-toolbar', { timeout: 30000 });
  await sleep(2400);
  await applyZoom(page);
  await installOverlay(page);
  await sleep(350);
}

// --- Recorder ---------------------------------------------------------------

export class ClipRecorder {
  constructor(clipId) {
    this.clipId = clipId;
    this.dir = path.join(RAW_DIR, clipId);
    this.frames = [];
    this.cdp = null;
    this.startedAt = 0;
    this.stoppedAt = 0;
    this.running = false;
  }

  async start(page) {
    fs.rmSync(this.dir, { recursive: true, force: true });
    ensureDir(this.dir);
    this.cdp = await page.context().newCDPSession(page);
    this.startedAt = performance.now();
    this.running = true;
    this.cdp.on('Page.screencastFrame', async (event) => {
      if (!this.running) return;
      const now = (performance.now() - this.startedAt) / 1000;
      const index = this.frames.length;
      const file = `f_${String(index).padStart(5, '0')}.jpg`;
      fs.writeFileSync(path.join(this.dir, file), Buffer.from(event.data, 'base64'));
      this.frames.push({ file, t: now });
      try {
        await this.cdp.send('Page.screencastFrameAck', { sessionId: event.sessionId });
      } catch {
        // session may have closed
      }
    });
    await this.cdp.send('Page.startScreencast', {
      format: 'jpeg',
      quality: 93,
      maxWidth: 1920,
      maxHeight: 1080,
      everyNthFrame: 1,
    });
    await sleep(180);
    return this;
  }

  async stop(tailHoldMs = 350) {
    await sleep(tailHoldMs);
    this.running = false;
    const now = (performance.now() - this.startedAt) / 1000;
    this.stoppedAt = now;
    try {
      await this.cdp.send('Page.stopScreencast');
      await this.cdp.detach();
    } catch {
      // ignore
    }
    if (this.frames.length === 0) throw new Error(`No frames captured for ${this.clipId}`);
    const first = this.frames[0].t;
    const last = this.frames[this.frames.length - 1].t;
    const duration = Math.max(0.1, this.stoppedAt - first);
    const meta = {
      clip: this.clipId,
      frames: this.frames,
      firstT: first,
      lastT: last,
      stopT: this.stoppedAt,
      duration,
    };
    fs.writeFileSync(path.join(this.dir, 'meta.json'), JSON.stringify(meta, null, 2));
    return meta;
  }
}

export function encodeFrames(dir, outFile, { fps = 30, crf = 15 } = {}) {
  const metaPath = path.join(dir, 'meta.json');
  const meta = fs.existsSync(metaPath)
    ? JSON.parse(fs.readFileSync(metaPath, 'utf8'))
    : null;
  let frames;
  let lastDuration;
  if (meta) {
    const first = meta.frames[0].t;
    frames = meta.frames.map((frame, index) => {
      const nextT =
        index + 1 < meta.frames.length ? meta.frames[index + 1].t : meta.stopT;
      const duration = Math.max(0.008, nextT - frame.t);
      return { file: frame.file, duration, t: frame.t - first };
    });
    // The final frame is held until the recorder stopped (plus a tiny floor).
    const lastT = Math.max(0.08, meta.stopT - first);
    frames[frames.length - 1].t = Math.min(frames[frames.length - 1].t, lastT - 0.08);
  } else {
    const files = fs
      .readdirSync(dir)
      .filter((f) => /^f_\d+\.jpg$/.test(f))
      .sort();
    frames = files.map((file) => ({ file, duration: 1 / fps }));
    lastDuration = 1 / fps;
  }
  const fpsNum = fps;
  const lastT = frames.length ? frames[frames.length - 1].t + frames[frames.length - 1].duration : 1;
  const totalFrames = Math.max(1, Math.round(lastT * fpsNum));
  const seqDir = path.join(dir, '_seq');
  fs.rmSync(seqDir, { recursive: true, force: true });
  ensureDir(seqDir);
  let cursor = 0;
  for (let k = 0; k < totalFrames; k += 1) {
    const t = k / fpsNum;
    while (cursor + 1 < frames.length && frames[cursor + 1].t <= t + 1e-6) cursor += 1;
    const src = path.resolve(dir, frames[cursor].file);
    fs.symlinkSync(src, path.join(seqDir, `seq_${String(k + 1).padStart(6, '0')}.jpg`));
  }
  ensureDir(path.dirname(outFile));
  execFileSync(
    FFMPEG,
    [
      '-y',
      '-hide_banner',
      '-loglevel', 'error',
      '-framerate', String(fpsNum),
      '-i', path.join(seqDir, 'seq_%06d.jpg'),
      '-vf', `scale=1920:1080:flags=lanczos,format=yuv420p`,
      '-r', String(fpsNum),
      '-c:v', 'libx264',
      '-preset', 'medium',
      '-crf', String(crf),
      '-movflags', '+faststart',
      '-an',
      outFile,
    ],
    { stdio: 'pipe' }
  );
  const duration = Number(
    execFileSync(FFPROBE, [
      '-v', 'error',
      '-show_entries', 'format=duration',
      '-of', 'default=nk=1:nw=1',
      outFile,
    ])
      .toString()
      .trim()
  );
  return { outFile, duration };
}

export function probeDuration(file) {
  return Number(
    execFileSync(FFPROBE, [
      '-v', 'error',
      '-show_entries', 'format=duration',
      '-of', 'default=nk=1:nw=1',
      file,
    ])
      .toString()
      .trim()
  );
}

export function seedDemo() {
  execFileSync(PYTHON, [path.join(ROOT, 'scripts', 'seed_demo.py')], {
    cwd: path.resolve(ROOT, '..'),
    stdio: 'pipe',
  });
}
