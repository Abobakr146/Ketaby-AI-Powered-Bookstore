import fs from 'node:fs';
import path from 'node:path';
import { ROOT } from '../lib/recorder.mjs';

const timeline = JSON.parse(fs.readFileSync(path.join(ROOT, 'timeline.json'), 'utf8'));

function srtTime(seconds) {
  const ms = Math.max(0, Math.round(seconds * 1000));
  const h = String(Math.floor(ms / 3600000)).padStart(2, '0');
  const m = String(Math.floor((ms % 3600000) / 60000)).padStart(2, '0');
  const s = String(Math.floor((ms % 60000) / 1000)).padStart(2, '0');
  const milli = String(ms % 1000).padStart(3, '0');
  return `${h}:${m}:${s},${milli}`;
}

// Split a narration segment into subtitle-sized cues at sentence boundaries;
// long sentences are broken at commas / em dashes.
function splitCues(text) {
  const sentences = text
    .replace(/\s+/g, ' ')
    .trim()
    .match(/[^.!?]+[.!?]+(?=\s|$)/g) || [text];
  const cues = [];
  for (const sentence of sentences) {
    const clean = sentence.trim();
    if (clean.length <= 92) {
      cues.push(clean);
      continue;
    }
    // Break long sentence around commas or em dashes near the middle.
    const parts = clean.split(/(?<=,)\s+|(?<=—)\s+/);
    let current = '';
    for (const part of parts) {
      const next = current ? `${current} ${part}` : part;
      if (next.length > 92 && current) {
        cues.push(current.trim());
        current = part;
      } else {
        current = next;
      }
    }
    if (current.trim()) cues.push(current.trim());
  }
  return cues;
}

const blocks = [];
let index = 1;
for (const entry of timeline.entries) {
  if (!entry.vo) continue;
  const cues = splitCues(entry.vo.text);
  const totalChars = cues.reduce((sum, cue) => sum + cue.length, 0) || 1;
  let cursor = entry.vo.start;
  for (let i = 0; i < cues.length; i += 1) {
    const portion = cues[i].length / totalChars;
    const span = entry.vo.duration * portion;
    const start = cursor;
    const end = i === cues.length - 1 ? entry.vo.end : cursor + span;
    blocks.push(`${index}\n${srtTime(start)} --> ${srtTime(Math.min(end, entry.vo.end))}\n${cues[i]}\n`);
    index += 1;
    cursor += span;
  }
}

const outFile = path.join(ROOT, 'out', 'ketaby-product-tour.srt');
fs.mkdirSync(path.dirname(outFile), { recursive: true });
fs.writeFileSync(outFile, blocks.join('\n'));
console.log(`Wrote ${outFile} with ${blocks.length} cues`);
