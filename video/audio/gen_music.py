"""Generate an original, gentle editorial soundtrack for the Ketaby tour.

Pure synthesis with numpy — no samples or third-party recordings. The result
is a warm felt-piano / pad groove in D major at 82 BPM, with soft bass, light
percussion and shimmering bells. Usage:
    venv/bin/python video/audio/gen_music.py <seconds> <out.wav>
"""
from __future__ import annotations

import sys
import wave

import numpy as np

SR = 48000
BPM = 82.0
BEAT = 60.0 / BPM
BAR = 4 * BEAT


def midi_freq(note):
    return 440.0 * (2.0 ** ((note - 69) / 12.0))


# 8-bar progression in D major: Dmaj9 | Bm9 | Gmaj9 | A6/9 | F#m7 | Bm7 | Em9 | A7sus4
PROGRESSION = [
    {"chord": [50, 57, 61, 64, 66], "bass": 38, "bell": [78, 81, 76]},
    {"chord": [47, 54, 57, 61, 64], "bass": 35, "bell": [81, 73, 78]},
    {"chord": [43, 50, 55, 59, 66], "bass": 31, "bell": [79, 83, 78]},
    {"chord": [45, 52, 54, 61, 64], "bass": 33, "bell": [81, 76, 73]},
    {"chord": [42, 49, 52, 57, 61], "bass": 30, "bell": [73, 76, 81]},
    {"chord": [47, 54, 57, 62, 66], "bass": 35, "bell": [78, 74, 69]},
    {"chord": [47, 52, 55, 59, 62], "bass": 28, "bell": [76, 79, 74]},
    {"chord": [45, 52, 57, 62, 64], "bass": 33, "bell": [74, 76, 81]},
]

ARP_PATTERNS = [
    [2, 3, 1, 4, 3, 2],
    [1, 3, 2, 4, 2, 3],
    [2, 1, 3, 2, 4, 3],
    [1, 2, 3, 4, 2, 1],
]
ARP_BEATS = [0.5, 1.0, 1.5, 2.5, 3.0, 3.5]


def smoothstep(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def add(buf, start, sig, gain=1.0, pan=0.0):
    """Mix a mono signal into the stereo buffer with equal-power panning."""
    if sig is None or len(sig) == 0:
        return
    i0 = int(round(start * SR))
    if i0 >= buf.shape[0]:
        return
    if i0 < 0:
        sig = sig[-i0:]
        i0 = 0
    n = min(len(sig), buf.shape[0] - i0)
    if n <= 0:
        return
    p = (np.clip(pan, -1, 1) + 1) * 0.25 * np.pi
    gl, gr = np.cos(p), np.sin(p)
    buf[i0 : i0 + n, 0] += sig[:n] * gain * gl
    buf[i0 : i0 + n, 1] += sig[:n] * gain * gr


def add_stereo(buf, start, sig_l, sig_r, gain=1.0):
    i0 = int(round(start * SR))
    if i0 >= buf.shape[0]:
        return
    if i0 < 0:
        sig_l = sig_l[-i0:]
        sig_r = sig_r[-i0:]
        i0 = 0
    n = min(len(sig_l), buf.shape[0] - i0)
    if n <= 0:
        return
    buf[i0 : i0 + n, 0] += sig_l[:n] * gain
    buf[i0 : i0 + n, 1] += sig_r[:n] * gain


def piano_note(note, length=3.2, vel=0.7, brightness=0.55):
    """Soft felt piano: additive partials with independent decays + hammer."""
    t = np.arange(int(length * SR)) / SR
    f = midi_freq(note)
    sig = np.zeros_like(t)
    # (harmonic ratio, amplitude, decay factor)
    partials = [
        (1.0, 1.0, 0.95),
        (2.0, 0.34 * brightness, 1.45),
        (3.0, 0.14 * brightness, 2.1),
        (4.02, 0.075 * brightness, 2.9),
        (5.99, 0.032 * brightness, 3.9),
        (8.03, 0.014 * brightness, 5.2),
    ]
    for ratio, amp, decay in partials:
        sig += amp * np.sin(2 * np.pi * f * ratio * t + 0.06 * ratio) * np.exp(-t * decay)
    # gentle detuned unison partner
    sig += 0.26 * np.sin(2 * np.pi * f * 1.0022 * t) * np.exp(-t * 1.12)
    # soft hammer transient
    rng = np.random.default_rng(int(note * 31 + 7))
    hammer = rng.normal(0, 1, len(t)) * np.exp(-t / 0.006) * 0.08
    sig += hammer
    env = (1 - np.exp(-t / 0.0045)) * np.exp(-t * 0.42)
    # gentle fade-out at the tail
    tail = smoothstep((t[-1] - t) / 0.15) if length > 0.2 else 1.0
    sig *= env * tail
    sig -= sig.mean()
    peak = np.max(np.abs(sig)) or 1.0
    return sig / peak * 0.34 * vel


def bell_note(note, vel=0.6, length=3.2):
    t = np.arange(int(length * SR)) / SR
    f = midi_freq(note)
    sig = (
        1.0 * np.sin(2 * np.pi * f * t) * np.exp(-t * 1.15)
        + 0.30 * np.sin(2 * np.pi * f * 2.76 * t + 0.4) * np.exp(-t * 2.4)
        + 0.16 * np.sin(2 * np.pi * f * 5.40 * t + 1.1) * np.exp(-t * 4.2)
    )
    env = (1 - np.exp(-t / 0.008)) * np.exp(-t * 0.55)
    sig *= env
    sig *= smoothstep((t[-1] - t) / 0.2)
    peak = np.max(np.abs(sig)) or 1.0
    return sig / peak * 0.22 * vel


def pad_chord(notes, dur, level=0.5):
    """Warm, slow-attack stereo pad built from detuned partials."""
    total = dur + 1.6
    t = np.arange(int(total * SR)) / SR
    left = np.zeros_like(t)
    right = np.zeros_like(t)
    rng = np.random.default_rng(int(sum(notes) * 13 + 3))
    for idx, note in enumerate(notes):
        f = midi_freq(note)
        det_l = 1.0 + (idx - 2) * 0.0009
        det_r = 1.0 - (idx - 2) * 0.0009
        for ratio, amp in ((1.0, 1.0), (2.0, 0.16), (3.0, 0.055), (0.5, 0.25)):
            ph_l = rng.uniform(0, 2 * np.pi)
            ph_r = rng.uniform(0, 2 * np.pi)
            vib = 1 + 0.0015 * np.sin(2 * np.pi * 0.21 * t + idx)
            left += amp * np.sin(2 * np.pi * f * ratio * det_l * t * vib + ph_l)
            right += amp * np.sin(2 * np.pi * f * ratio * det_r * t * vib + ph_r)
    env = smoothstep(t / 0.95) * smoothstep((dur + 1.45 - t) / 1.45)
    env *= 0.85 + 0.15 * np.sin(2 * np.pi * 0.13 * t + 0.6)
    left *= env
    right *= env
    peak = max(np.max(np.abs(left)), np.max(np.abs(right))) or 1.0
    return left / peak * 0.3 * level, right / peak * 0.3 * level


def bass_note(note, dur, gain=1.0):
    t = np.arange(int((dur + 0.4) * SR)) / SR
    f = midi_freq(note)
    sig = (
        np.sin(2 * np.pi * f * t)
        + 0.24 * np.sin(2 * np.pi * 2 * f * t + 0.2) * np.exp(-t * 2.0)
        + 0.08 * np.sin(2 * np.pi * 3 * f * t) * np.exp(-t * 4.0)
    )
    env = smoothstep(t / 0.035) * np.exp(-t * 0.35) * smoothstep((dur + 0.38 - t) / 0.38)
    sig *= env
    peak = np.max(np.abs(sig)) or 1.0
    return sig / peak * 0.36 * gain


def kick(gain=1.0, soft=False):
    t = np.arange(int(0.5 * SR)) / SR
    sweep = 46 + (72 if not soft else 45) * np.exp(-t / 0.035)
    phase = 2 * np.pi * np.cumsum(sweep) / SR
    sig = np.sin(phase) * np.exp(-t / 0.2)
    click = np.exp(-t / 0.004) * 0.15
    sig = (sig + click) * smoothstep((0.49 - t) / 0.1)
    sig /= np.max(np.abs(sig)) or 1.0
    return sig * 0.42 * gain


def shaker(gain=0.5, length=0.075, seed=0):
    rng = np.random.default_rng(seed)
    n = int(length * SR)
    t = np.arange(n) / SR
    noise = rng.normal(0, 1, n)
    # crude high-pass: differentiate twice and smooth a touch
    noise = np.diff(noise, prepend=0)
    noise = np.diff(noise, prepend=0)
    env = (1 - np.exp(-t / 0.003)) * np.exp(-t / 0.022)
    sig = noise * env
    sig /= np.max(np.abs(sig)) or 1.0
    return sig * gain


def rim(gain=0.32, seed=0):
    rng = np.random.default_rng(seed)
    t = np.arange(int(0.22 * SR)) / SR
    tone = np.sin(2 * np.pi * 1780 * t) * np.exp(-t / 0.018) * 0.45
    noise = rng.normal(0, 1, len(t))
    # simple 2-pole band emphasis around 1.5-3k by mixing delayed differences
    noise = np.convolve(noise, [1, -0.85, 0.15], mode="same")
    noise *= np.exp(-t / 0.032)
    sig = (tone + noise * 0.5) * smoothstep((0.21 - t) / 0.05)
    sig /= np.max(np.abs(sig)) or 1.0
    return sig * 0.26 * gain


def build(duration):
    n = int(duration * SR)
    music = np.zeros((n, 2), dtype=np.float64)
    drums = np.zeros((n, 2), dtype=np.float64)

    total_bars = int(np.ceil(duration / BAR)) + 1
    # Pad starts slightly before the first bar so it fades in smoothly.
    for bar in range(total_bars):
        t0 = bar * BAR
        spec = PROGRESSION[bar % 8]
        chord = spec["chord"]
        # ---- pad
        pl, pr = pad_chord(chord, BAR + 0.25, level=0.52 if bar > 1 else 0.42)
        add_stereo(music, t0 - 0.45, pl, pr, gain=1.0)
        # ---- bass
        add(music, t0, bass_note(spec["bass"], BAR * 0.92, gain=0.9 if bar > 0 else 0.45), gain=0.85, pan=0.0)
        if bar >= 2:
            add(music, t0 + 2.5 * BEAT, bass_note(spec["bass"] + 12, BEAT * 0.9, gain=0.32), gain=0.6, pan=0.0)
        # ---- left-hand felt chords (gentle strum)
        for j, note in enumerate(chord[:4]):
            vel = 0.45 + 0.12 * (1 - j / 4) + 0.04 * np.sin(bar * 1.7 + j)
            add(music, t0 + j * 0.03, piano_note(note, length=3.2, vel=vel, brightness=0.45), gain=0.66, pan=-0.16 + j * 0.05)
        if bar % 2 == 1:
            for j, note in enumerate(chord[2:5]):
                add(music, t0 + 2.5 * BEAT + j * 0.025, piano_note(note, length=2.6, vel=0.38, brightness=0.4), gain=0.55, pan=0.12 + 0.4 * j * 0.25)
        # ---- right-hand arpeggio
        pattern = ARP_PATTERNS[(bar // 2) % len(ARP_PATTERNS)]
        for i, beat in enumerate(ARP_BEATS):
            idx = pattern[i] % len(chord)
            note = chord[idx] + 12
            if bar % 8 == 7 and i == 5:
                note += 5  # lift into the next loop
            swing = 0.045 if abs((beat % 1.0) - 0.5) < 0.01 else 0.0
            vel = 0.42 + 0.12 * np.sin(i * 1.3 + bar * 0.7) + (0.08 if i in (2, 4) else 0.0)
            add(
                music,
                t0 + beat * BEAT + swing + 0.01 * np.sin(bar * 2 + i),
                piano_note(note, length=2.4, vel=vel, brightness=0.6),
                gain=0.56,
                pan=-0.32 + 0.16 * i - 0.1 * (bar % 2),
            )
        # ---- soft high bells every other bar
        if bar >= 1 and bar % 2 == 0 or bar % 8 == 5:
            b_notes = spec["bell"]
            for k, (beat, midi_note) in enumerate(((1.5, b_notes[0]), (3.25, b_notes[1]), (2.25, b_notes[2]))):
                v = 0.55 if k < 2 else 0.32
                add(music, t0 + beat * BEAT + 0.02 * k, bell_note(midi_note, vel=v), gain=0.52, pan=(-0.45 if k % 2 == 0 else 0.45))

        # ---- light percussion (enters after the dark opener, via buffer envelope)
        add(drums, t0, kick(gain=0.9 if bar % 2 == 0 else 0.65, soft=bar < 4), gain=0.8, pan=0.0)
        if bar % 4 in (1, 2):
            add(drums, t0 + 2.5 * BEAT, kick(gain=0.55, soft=True), gain=0.75, pan=0.0)
        if bar % 2 == 1:
            add(drums, t0 + 3.75 * BEAT, rim(gain=0.5, seed=bar), gain=0.6, pan=0.18)
        # shaker: swung 8ths, accent on off beats
        for step in range(8):
            beat = step * 0.5 + (0.055 if step % 2 == 1 else 0.0)
            v = 0.50 if step % 2 == 0 else 0.82
            if step in (0, 4) and bar % 2 == 0:
                v *= 0.65
            add(drums, t0 + beat * BEAT, shaker(gain=v, seed=bar * 17 + step), gain=0.52, pan=0.35 * np.sin(step + bar))
        if bar % 4 == 3:
            # gentle open-hat style tail
            add(drums, t0 + 3.5 * BEAT, shaker(gain=0.55, length=0.2, seed=bar + 91), gain=0.42, pan=-0.25)

    # Percussion dynamics: silent during the dark intro, softly enters during the
    # overview, stays mellow, and fades for the end card.
    tt = np.arange(n) / SR
    drum_env = smoothstep((tt - 4.8) / 3.0) * (0.78 + 0.22 * smoothstep((tt - 7.5) / 4.0))
    end_fade = 1.0 - 0.75 * smoothstep((tt - (duration - 10.5)) / 7.5)
    drum_env *= end_fade
    drums[:, 0] *= drum_env
    drums[:, 1] *= drum_env

    # Late fade on the tonal bed to let the final card breathe.
    tonal_fade = 1.0 - 0.72 * smoothstep((tt - (duration - 7.5)) / 6.2)
    music[:, 0] *= tonal_fade
    music[:, 1] *= tonal_fade
    intro_soft = 0.82 + 0.18 * smoothstep(tt / 4.5)
    music[:, 0] *= intro_soft
    music[:, 1] *= intro_soft

    # Very subtle vinyl / room texture.
    rng = np.random.default_rng(2026)
    noise = rng.normal(0, 1, n)
    # smooth to pink-ish via cumulative filter
    b = 0.015
    filtered = np.copy(noise)
    for i in range(1, n):
        filtered[i] = filtered[i - 1] + b * (noise[i] - filtered[i - 1])
    crackle = np.zeros(n)
    clicks = rng.choice(n, size=int(duration * 5.5), replace=False)
    crackle[clicks] = rng.normal(0, 1, len(clicks)) * rng.uniform(0.2, 1.0, len(clicks))
    # short exponential smears for clicks
    kernel = np.exp(-np.arange(200) / 22.0)
    crackle = np.convolve(crackle, kernel, mode="same")
    texture = filtered * 0.02 + crackle * 0.07
    for ch in range(2):
        music[:, ch] += texture * (0.012 if ch == 0 else 0.010)

    mix = music + drums
    # Global gentle fade-in and final fade-out.
    fade_in = smoothstep(tt / 1.1)
    fade_out = 1.0 - smoothstep((tt - (duration - 2.4)) / 2.2)
    mix[:, 0] *= fade_in * fade_out
    mix[:, 1] *= fade_in * fade_out

    # Soft-knee limiter + normalise to a healthy bed level (peak ~ -6 dBFS).
    peak = np.max(np.abs(mix)) or 1.0
    mix = mix / peak
    mix = np.tanh(mix * 1.35) / np.tanh(1.35)
    peak = np.max(np.abs(mix)) or 1.0
    mix = mix / peak * 0.5
    return mix


def write_wav(path, data):
    pcm = np.clip(data, -1.0, 1.0)
    pcm = (pcm * 32767.0).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


if __name__ == "__main__":
    duration = float(sys.argv[1]) if len(sys.argv) > 1 else 210.0
    out = sys.argv[2] if len(sys.argv) > 2 else "music.wav"
    mix = build(duration)
    write_wav(out, mix)
    print(f"wrote {out}: {duration:.1f}s, peak {np.max(np.abs(mix)):.3f}, rms {np.sqrt(np.mean(mix**2)):.4f}")
