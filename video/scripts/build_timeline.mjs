import fs from 'node:fs';
import path from 'node:path';
import { CLIPS_DIR, FFMPEG, RAW_DIR, ROOT, ensureDir, probeDuration } from '../lib/recorder.mjs';

const SCRIPT = JSON.parse(fs.readFileSync(path.join(ROOT, 'script.json'), 'utf8'));
const VO = Object.fromEntries(
  SCRIPT.segments.map((segment) => [
    segment.id,
    { id: segment.id, file: path.join(ROOT, 'audio', 'vo', `${segment.id}.mp3`), duration: probeDuration(path.join(ROOT, 'audio', 'vo', `${segment.id}.mp3`)), text: segment.text },
  ])
);

// Timeline sequence. `fade` is the crossfade duration to the following item.
const SEQUENCE = [
  { id: 'intro', file: 'gfx_intro.mp4', gfx: true, fade: 0.65, vo: 'intro', voOffset: 0.55 },
  { id: 'ch1', file: 'gfx_ch1.mp4', gfx: true, fade: 0.45 },
  { id: 's1_discover', file: 's1_discover.mp4', fade: 0.30, vo: 's1_discover' },
  { id: 's1_book', file: 's1_book.mp4', fade: 0.35, vo: 's1_book' },
  { id: 's1_buy', file: 's1_buy.mp4', fade: 0.35, vo: 's1_buy' },
  { id: 's1_checkout', file: 's1_checkout.mp4', fade: 0.40, vo: 's1_checkout' },
  { id: 's1_library', file: 's1_library.mp4', fade: 0.35, vo: 's1_library' },
  { id: 's1_reader', file: 's1_reader.mp4', fade: 0.40, vo: 's1_reader' },
  { id: 's1_resume', file: 's1_resume.mp4', fade: 0.45, vo: 's1_resume' },
  { id: 'ch2', file: 'gfx_ch2.mp4', gfx: true, fade: 0.45 },
  { id: 's2_shelf', file: 's2_shelf.mp4', fade: 0.35, vo: 's2_shelf' },
  { id: 's2_prefs', file: 's2_prefs.mp4', fade: 0.35, vo: 's2_prefs' },
  { id: 's2_rerank', file: 's2_rerank.mp4', fade: 0.35, vo: 's2_rerank' },
  { id: 's2_why', file: 's2_why.mp4', fade: 0.45, vo: 's2_why' },
  { id: 'ch3', file: 'gfx_ch3.mp4', gfx: true, fade: 0.45 },
  { id: 's3_search', file: 's3_search.mp4', fade: 0.30, vo: 's3_search' },
  { id: 's3_results', file: 's3_results.mp4', fade: 0.45, vo: 's3_results' },
  { id: 'ch4', file: 'gfx_ch4.mp4', gfx: true, fade: 0.45 },
  { id: 's4_write', file: 's4_write.mp4', fade: 0.30, vo: 's4_write' },
  { id: 's4_publish', file: 's4_publish.mp4', fade: 0.45, vo: 's4_publish' },
  { id: 's4_admin', file: 's4_admin.mp4', fade: 0.40, vo: 's4_admin' },
  { id: 's4_moderation', file: 's4_moderation.mp4', fade: 0.40, vo: 's4_moderation' },
  { id: 's4_orders', file: 's4_orders.mp4', fade: 0.65, vo: 's4_orders' },
  { id: 'outro', file: 'gfx_outro.mp4', gfx: true, fade: 0, vo: 'outro', voOffset: 0.50 },
];

function round(n, d = 3) {
  return Math.round(n * 10 ** d) / 10 ** d;
}

function main() {
  const entries = [];
  let cursor = 0;
  const markers = [];
  for (let i = 0; i < SEQUENCE.length; i += 1) {
    const item = SEQUENCE[i];
    const filePath = path.join(CLIPS_DIR, item.file);
    if (!fs.existsSync(filePath)) throw new Error(`Missing clip ${filePath}`);
    const duration = probeDuration(filePath);
    const start = cursor;
    const end = start + duration;
    const voInfo = item.vo ? VO[item.vo] : null;
    const voOffset = item.vo ? (item.voOffset ?? 0.24) : null;
    entries.push({
      index: i,
      id: item.id,
      kind: item.gfx ? 'graphic' : 'ui',
      file: filePath,
      start: round(start),
      end: round(end),
      duration: round(duration),
      fadeOut: item.fade,
      vo: voInfo
        ? {
            id: voInfo.id,
            file: voInfo.file,
            offset: voOffset,
            start: round(start + voOffset),
            duration: round(voInfo.duration),
            end: round(start + voOffset + voInfo.duration),
            text: voInfo.text,
          }
        : null,
    });
    if (item.gfx && item.id !== 'intro' && item.id !== 'outro') {
      const labels = { ch1: '01 · From checkout to reading', ch2: '02 · A shelf that knows you', ch3: '03 · Search by meaning', ch4: '04 · Trust, by design' };
      markers.push({ time: round(start), title: labels[item.id] });
    }
    cursor = end - item.fade;
  }
  const timeline = {
    duration: round(cursor, 3),
    fps: 30,
    entries,
    chapters: [
      { time: 0, title: 'Intro' },
      ...markers,
      { time: round(entries.find((e) => e.id === 'outro').start), title: 'Outro' },
    ],
  };
  const outPath = path.join(ROOT, 'timeline.json');
  fs.writeFileSync(outPath, JSON.stringify(timeline, null, 2));
  console.log(`Timeline: ${entries.length} clips, ${timeline.duration}s (${Math.floor(timeline.duration / 60)}:${String(Math.round(timeline.duration % 60)).padStart(2, '0')})`);
  for (const e of entries) {
    console.log(
      `${String(e.index).padStart(2, '0')} ${e.id.padEnd(13)} start ${String(e.start).padStart(7)} end ${String(e.end).padStart(7)} dur ${String(e.duration).padStart(6)} fade ${e.fadeOut}${e.vo ? ` | VO ${e.vo.offset}→${(e.vo.offset + e.vo.duration).toFixed(2)}` : ''}`
    );
  }
}

main();
