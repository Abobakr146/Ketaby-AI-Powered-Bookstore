"""Assemble the voiceover bed, duck the music under narration, and mix.

Reads video/timeline.json and audio/music.wav; writes audio/mix_raw.wav.
Usage: venv/bin/python video/audio/mix.py
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys
import wave

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
SR = 48000
FFMPEG = "/Applications/kdenlive.app/Contents/MacOS/ffmpeg"


def decode_mp3(path):
    cmd = [FFMPEG, "-hide_banner", "-loglevel", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"]
    raw = subprocess.check_output(cmd)
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


def read_wav(path):
    with wave.open(str(path), "rb") as wf:
        ch = wf.getnchannels()
        assert wf.getframerate() == SR, f"expected {SR}, got {wf.getframerate()}"
        data = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float64) / 32768.0
        data = data.reshape(-1, ch)
        return data


def process_voice(x):
    """Light clean-up for neural TTS: remove rumble, gentle compression, presence."""
    # First-order DC blocker / high-pass around 70 Hz.
    fc = 70.0
    r = 1.0 - 2.0 * np.pi * fc / SR
    hp = np.empty_like(x)
    prev_x = 0.0
    prev_y = 0.0
    for i in range(len(x)):
        y = r * (prev_y + x[i] - prev_x)
        hp[i] = y
        prev_x = x[i]
        prev_y = y
    x = hp
    # Soft presence boost with a simple high-shelf approximation: add a small
    # fraction of the signal's short-term high-passed component.
    smooth = np.copy(x)
    a = 0.25
    for i in range(1, len(x)):
        smooth[i] = smooth[i - 1] + a * (x[i] - smooth[i - 1])
    presence = x - smooth
    x = x + 0.16 * presence
    # Envelope-following compressor (2.4:1, gentle knee).
    absx = np.abs(x)
    env = np.copy(absx)
    att = np.exp(-1.0 / (0.008 * SR))
    rel = np.exp(-1.0 / (0.14 * SR))
    e = 0.0
    for i in range(len(absx)):
        v = absx[i]
        if v > e:
            e = att * e + (1 - att) * v
        else:
            e = rel * e + (1 - rel) * v
        env[i] = e
    thresh = 0.085
    ratio = 2.4
    gain = np.where(env > thresh, (env / thresh) ** (1.0 / ratio - 1.0), 1.0)
    x = x * gain * 1.65
    # Clip protection on sibilant peaks.
    peak = np.max(np.abs(x)) or 1.0
    if peak > 0.94:
        x = np.tanh(x / peak * 1.2) / np.tanh(1.2) * 0.94
    return x


def active_rms(x, floor=0.004):
    mask = np.abs(x) > floor
    if not np.any(mask):
        return 0.0
    return float(np.sqrt(np.mean(x[mask] ** 2)))


def main():
    timeline = json.loads((ROOT / "timeline.json").read_text())
    total = float(timeline["duration"])
    n = int(np.ceil((total + 0.5) * SR))
    voice = np.zeros(n, dtype=np.float64)
    intervals = []
    for entry in timeline["entries"]:
        vo = entry.get("vo")
        if not vo:
            continue
        raw = decode_mp3(vo["file"])
        x = process_voice(raw)
        rms = active_rms(x)
        # Even out source levels around a comfortable speech RMS.
        target_rms = 0.105
        x *= target_rms / max(rms, 1e-6)
        peak = np.max(np.abs(x)) or 1.0
        if peak > 0.93:
            x = np.tanh(x / peak * 1.15) / np.tanh(1.15) * 0.93
        i0 = int(round(vo["start"] * SR))
        i1 = min(n, i0 + len(x))
        voice[i0:i1] += x[: i1 - i0]
        intervals.append((vo["start"], vo["start"] + len(raw) / SR, active_rms(x)))
    print(f"voice segments: {len(intervals)}, first at {intervals[0][0]:.2f}s, last ends {max(i[1] for i in intervals):.2f}s")

    music = read_wav(ROOT / "audio" / "music.wav")
    if len(music) < n:
        music = np.vstack([music, np.zeros((n - len(music), 2))])
    music = music[:n]

    # Ducking envelope: lower under voice, let the bed breathe in the gaps.
    duck = np.zeros(n, dtype=np.float64)
    for start, end, _ in intervals:
        a = max(0, int((start - 0.12) * SR))
        b = min(n, int((end + 0.18) * SR))
        duck[a:b] = 1.0
    # Smooth the rectangular ducking mask with a Hann kernel (~0.45 s).
    klen = int(0.45 * SR) | 1
    win = np.hanning(klen + 2)[1:-1]
    win /= win.sum()
    # pad to avoid wrap-around
    pad = klen
    duck_s = np.convolve(np.pad(duck, (pad, pad), mode="edge"), win, mode="same")[pad:-pad]
    duck_s = np.clip(duck_s, 0.0, 1.0)
    gap_gain = 0.50
    under_gain = 0.145
    gain = gap_gain - (gap_gain - under_gain) * duck_s
    # Nice swells at the start/end.
    tt = np.arange(n) / SR
    gain *= np.clip(tt / 1.0, 0.0, 1.0)
    gain *= np.clip((total - tt) / 1.8, 0.0, 1.0)
    music_bed = music * gain[:, None]

    # A tiny bit of stereo width from a 9 ms Haas reflection on voice keeps
    # the narration centred while feeling less dry on headphones.
    delay = int(0.011 * SR)
    voice_l = voice.copy()
    voice_r = voice.copy()
    voice_r[delay:] += 0.08 * voice[:-delay]
    voice_l[:] = 0.985 * voice_l
    voice_st = np.stack([voice_l, voice_r], axis=1)
    # gentle 12 kHz roll-off above voice using a small boxcar? (skip: TTS is band-limited)

    mix = voice_st + music_bed
    # Final safety soft limiter, leave headroom for loudnorm.
    peak = np.max(np.abs(mix)) or 1.0
    print(f"raw mix peak {peak:.3f}, voice rms(active) {active_rms(voice):.3f}, music bed rms {np.sqrt(np.mean(music_bed**2)):.3f}")
    if peak > 0.95:
        mix = mix * (0.95 / peak)
    out = ROOT / "audio" / "mix_raw.wav"
    pcm = np.clip(mix, -1.0, 1.0)
    pcm = (pcm * 32767.0).astype(np.int16)
    with wave.open(str(out), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    print("wrote", out, f"({len(mix)/SR:.2f}s)")


if __name__ == "__main__":
    main()
