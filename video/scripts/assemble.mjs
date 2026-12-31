import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { FFMPEG, FFPROBE, ROOT, ensureDir } from '../lib/recorder.mjs';

const OUT_DIR = path.join(ROOT, 'out');
const TIMELINE = JSON.parse(fs.readFileSync(path.join(ROOT, 'timeline.json'), 'utf8'));
const AUDIO = path.join(ROOT, 'audio', 'mix_wav.wav');

function buildChaptersFile() {
  const lines = [';FFMETADATA1', 'title=Ketaby — Product Tour', 'artist=Ketaby', 'comment=From checkout to reading, recommendations, semantic search, and trusted administration.'];
  const chapters = TIMELINE.chapters;
  for (let i = 0; i < chapters.length; i += 1) {
    const start = Math.round(chapters[i].time * 1000);
    const end = Math.round((i + 1 < chapters.length ? chapters[i + 1].time : TIMELINE.duration) * 1000);
    lines.push('[CHAPTER]', 'TIMEBASE=1/1000', `START=${start}`, `END=${end}`, `title=${chapters[i].title}`);
  }
  const file = path.join(OUT_DIR, 'chapters.ffmeta');
  fs.writeFileSync(file, `${lines.join('\n')}\n`);
  return file;
}

function main() {
  ensureDir(OUT_DIR);
  const chaptersFile = buildChaptersFile();
  const entries = TIMELINE.entries;
  const inputs = [];
  for (const e of entries) inputs.push('-i', e.file);
  inputs.push('-i', AUDIO);
  inputs.push('-i', chaptersFile);

  const filters = [];
  entries.forEach((e, i) => {
    filters.push(`[${i}:v]fps=30,format=yuv420p,settb=AVTB,setpts=PTS-STARTPTS[v${i}]`);
  });
  let current = 'v0';
  for (let i = 0; i < entries.length - 1; i += 1) {
    const fade = entries[i].fadeOut;
    const next = `vx${i + 1}`;
    const offset = entries[i + 1].start.toFixed(3);
    filters.push(`[${current}][v${i + 1}]xfade=transition=fade:duration=${fade}:offset=${offset}[${next}]`);
    current = next;
  }
  const total = TIMELINE.duration;
  filters.push(
    `[${current}]fade=t=in:st=0:d=0.45,fade=t=out:st=${(total - 0.85).toFixed(3)}:d=0.85,format=yuv420p[vout]`
  );
  const audioIndex = entries.length;
  const metaIndex = entries.length + 1;
  const outFile = path.join(OUT_DIR, 'ketaby-product-tour.mp4');

  const args = [
    '-y',
    '-hide_banner',
    '-loglevel', 'error',
    '-stats',
    ...inputs,
    '-filter_complex', filters.join(';'),
    '-map', '[vout]',
    '-map', `${audioIndex}:a`,
    '-map_chapters', String(metaIndex),
    '-c:v', 'libx264',
    '-preset', 'medium',
    '-crf', '17',
    '-profile:v', 'high',
    '-level', '4.1',
    '-pix_fmt', 'yuv420p',
    '-r', '30',
    '-g', '60',
    '-c:a', 'aac',
    '-b:a', '256k',
    '-ar', '48000',
    '-ac', '2',
    '-movflags', '+faststart',
    '-shortest',
    outFile,
  ];
  console.log('Encoding final video with ffmpeg…');
  execFileSync(FFMPEG, args, { stdio: 'inherit' });
  const stat = fs.statSync(outFile);
  console.log(`\nWrote ${outFile} (${(stat.size / (1024 * 1024)).toFixed(1)} MB)`);
  const probe = execFileSync(FFPROBE, ['-v', 'error', '-show_entries', 'format=duration,size,bit_rate', '-of', 'default=nw=1', outFile]).toString();
  console.log(probe.trim());
}

main();
