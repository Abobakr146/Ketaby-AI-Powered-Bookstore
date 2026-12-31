# Ketaby product tour video

The 3:27 narrated product tour at the repository root:

- `../ketaby-product-tour.mp4` — 1920×1080, 30 fps, H.264 + AAC, chapters embedded, −16 LUFS
- `../ketaby-product-tour.srt` — optional English subtitles
- `../ketaby-product-tour-poster.jpg` — poster frame

It walks through four chapters in one continuous story:

1. **From checkout to reading** — Discover → book page → bag with `FOLIO10` → checkout → library → in-browser PDF reader (fit page, page jump, full-text search, bookmarks, synced progress).
2. **A shelf that knows you** — the “Recommended for you” shelf, changing reading preferences, live re-ranking, and the “Why it's recommended” explanation.
3. **Search by meaning** — natural-language semantic search powered by pgvector + MiniLM embeddings.
4. **Trust, by design** — a reader review screened and published by the AI moderation pipeline, then the staff console: dashboard, pending-review rejection with the AI note, order fulfilment, and the catalog.

Everything on screen is the real local app; no UI is mocked.

## Rebuilding

Prerequisites: the local web app on `:5174`, Django API on `:8000`, React admin on `:5175`, and the services running against the demo database. From the repo root:

```bash
# 1. Reset/re-seed demo reader, admin password, orders, progress and queue
venv/bin/python video/scripts/seed_demo.py

# 2. Record every UI clip with the custom cursor / callout layer
#    (also encodes raw/clips/*.mp4; rebuilds motion graphics separately)
cd video
node scripts/capture.mjs --seed

# 3. Render the motion-graphics sequences (intro, four chapter cards, outro)
node scripts/render_graphics.mjs

# 4. Compute the edit timeline (crossfade durations + VO placement)
node scripts/build_timeline.mjs

# 5. Synthesize the original music bed and mix it under the voiceover
#    (uses /tmp/ketaby-tts only for the one-off voice generation already in audio/vo/)
../venv/bin/python audio/gen_music.py 208.0 audio/music.wav
../venv/bin/python audio/mix.py
/Applications/kdenlive.app/Contents/MacOS/ffmpeg -y -hide_banner -loglevel error \
  -i audio/mix_raw.wav -af "loudnorm=I=-16:TP=-1.5:LRA=10" -ar 48000 -ac 2 audio/mix_wav.wav

# 6. Build captions and encode the final master
node scripts/build_srt.mjs
node scripts/assemble.mjs
```

`assemble.mjs` only needs `raw/clips/*.mp4`, `timeline.json` and `audio/mix_wav.wav`, so the video can be re-edited/re-encoded quickly after the first capture.

## Layout

| Path | Purpose |
| --- | --- |
| `script.json` | Narration lines, chapter cards, voice settings |
| `audio/vo/` | Edge-TTS narration (`en-US-AvaMultilingualNeural`, +10%) |
| `audio/gen_music.py` | Original numpy-synthesized score (felt piano, pads, light percussion) |
| `audio/mix.py` | Voice clean-up, ducking envelope, and final mix |
| `graphics/` | Seekable HTML motion-graphics pages (`renderAt(t)`) + book covers |
| `scripts/capture.mjs` | Playwright + CDP screencast runner for all UI clips |
| `scripts/seed_demo.py` | Local demo data: Nora Hassan, orders, reader progress, pending spam review |
| `scripts/assemble.mjs` | FFmpeg xfade chain, audio mux, chapter metadata, final H.264/AAC encode |
| `timeline.json` | Generated edit decision list (starts, ends, crossfades, VO offsets) |
| `raw/clips/` | Encoded silent clip sources (kept so the master can be rebuilt) |

### Demo account

- Reader: `nora.hassan@ketaby.demo` / `Ketaby2026!`
- Admin: `admin@example.com` / `KetabyAdmin!2026`

`seed_demo.py` is idempotent and only touches local development data. The capture run warms the moderation models before recording so the “Submitting…” state stays short; the warm-up review is deleted immediately.

### Dependencies used locally

- `playwright-core` 1.63 (`video/node_modules`)
- Google Chrome at `/Applications/Google Chrome.app`
- FFmpeg/FFprobe from `/Applications/kdenlive.app/Contents/MacOS/`
- `edge-tts` in `/tmp/ketaby-tts` (only needed to regenerate narration)
- `venv` (numpy) for the music/mix scripts
