"""Original chiptune soundtrack, sound effects and audio playback.

Everything is synthesized with the standard library only (pulse, triangle and
noise voices rendered into 16-bit mono WAV files) and cached on disk.  Tracks
are original compositions in the Touhou style; no copyrighted music is used.

Players can also drop their own legally obtained tracks into
``~/.config/touhou-terminal/music/`` (or ``$TOUHOU_MUSIC_DIR``, or
``--music-dir PATH``).  Files are matched by name to a track slot: the 13
built-in track keys, plus virtual boss slots for each heroine (``cirno``,
``meiling``, ``remilia``, ``patchouli``, ``sakuya``; Flandre uses ``final``).
Friendly aliases include the official Touhou 6 theme titles (e.g.
``beloved_tomboyish_girl``, ``septette_for_the_dead_princess``,
``un_owen_was_her``).  Custom files always override the built-in synthesized
track for that slot.  Nothing copyrighted is bundled.

Playback uses the first available player: ffplay, pw-play or paplay.  When no
player or audio device exists, the game simply runs silently.
"""
from __future__ import annotations

import array
import math
import os
import queue
import re
import shutil
import subprocess
import threading
import time
import wave
from dataclasses import dataclass, field
from pathlib import Path

SR = 22050
_TBL = 256
_PHASE = 65536.0  # one full cycle of the wavetable phase accumulator


# --------------------------------------------------------------------------
# Wavetables and note helpers
# --------------------------------------------------------------------------
def _pulse_table(duty: float) -> list[float]:
    n = int(round(_TBL * duty))
    return [1.0 if i < n else -1.0 for i in range(_TBL)]


def _tri_table() -> list[float]:
    return [4.0 * abs((i + 0.5) / _TBL - 0.5) - 1.0 for i in range(_TBL)]


_TRI = _tri_table()
_PULSE = {0.125: _pulse_table(0.125), 0.25: _pulse_table(0.25), 0.5: _pulse_table(0.5)}
_PULSE_FOR_DUTY = {0.125: _PULSE[0.125], 0.25: _PULSE[0.25]}

_NOTE_OFFSETS = {"c": 0, "d": 2, "e": 4, "f": 5, "g": 7, "a": 9, "b": 11}


def note_midi(name: str) -> int:
    """'a4' -> 69, 'c#5' -> 73, 'bb3' -> 58."""
    s = name.strip().lower()
    if not s or s[0] not in _NOTE_OFFSETS:
        raise ValueError(f"bad note: {name!r}")
    semi = _NOTE_OFFSETS[s[0]]
    i = 1
    while i < len(s) and s[i] in "#b":
        semi += 1 if s[i] == "#" else -1
        i += 1
    octave = int(s[i:])
    return 12 * (octave + 1) + semi


_CHORD_QUALITIES = {
    "": (0, 4, 7),
    "m": (0, 3, 7),
    "7": (0, 4, 7, 10),
    "m7": (0, 3, 7, 10),
    "maj7": (0, 4, 7, 11),
    "dim": (0, 3, 6),
    "sus4": (0, 5, 7),
    "5": (0, 7),
}


def chord_tones(name: str) -> tuple[int, list[int]]:
    """Return (root_midi_in_octave_3, intervals) for a chord symbol."""
    s = name.strip().lower()
    if not s or s[0] not in _NOTE_OFFSETS:
        raise ValueError(f"bad chord: {name!r}")
    i = 1
    while i < len(s) and s[i] in "#b":
        i += 1
    root = note_midi(s[:i] + "3")
    suffix = s[i:]
    if suffix not in _CHORD_QUALITIES:
        raise ValueError(f"bad chord quality: {name!r}")
    return root, list(_CHORD_QUALITIES[suffix])


def parse_melody(src: str, bars: int, steps_per_bar: int = 16) -> list[tuple[int, int, int | None]]:
    """Parse ``"a4:2 c5:2 r:4 | ..."`` into (start_step, dur_steps, midi|None)."""
    events: list[tuple[int, int, int | None]] = []
    pos = 0
    for tok in src.replace("|", " ").split():
        name, _, dur_s = tok.partition(":")
        if not dur_s:
            raise ValueError(f"missing duration in token {tok!r}")
        dur = int(dur_s)
        if dur <= 0:
            raise ValueError(f"bad duration in token {tok!r}")
        midi = None if name.lower() in ("r", "-") else note_midi(name)
        events.append((pos, dur, midi))
        pos += dur
    want = bars * steps_per_bar
    if pos != want:
        raise ValueError(f"melody is {pos} steps long, expected {want}")
    return events


# --------------------------------------------------------------------------
# Track data + renderer
# --------------------------------------------------------------------------
@dataclass
class Track:
    key: str
    bpm: float
    chords: list[str]                     # one chord symbol per bar
    lead: str                             # melody tokens, 16 steps per bar
    arp: list[int] | None = None          # indices into extended chord tones
    arp_step: int = 2                     # steps per arpeggio note (2 = 8ths, 1 = 16ths)
    arp_duty: float = 0.25
    arp_vol: float = 0.17
    arp_gate: float = 0.85
    bass: list[tuple[int, int]] | None = None  # (tone_index, dur_steps) per bar
    bass_wave: str = "tri"
    bass_vol: float = 0.36
    lead_duty: float = 0.5
    lead_vol: float = 0.36
    lead_gate: float = 0.9
    lead2: str | None = None              # optional harmony voice
    drums: dict[str, str] = field(default_factory=dict)
    gain: float = 1.0

    @property
    def bars(self) -> int:
        return len(self.chords)

    @property
    def steps(self) -> int:
        return self.bars * 16

    @property
    def step_sec(self) -> float:
        return 60.0 / self.bpm / 4.0


def _extend(tones: list[int]) -> list[int]:
    root, iv = tones
    base = [root + x for x in iv[:3]]
    ext = base + [base[0] + 12, base[1] + 12, base[2] + 12, base[0] + 24]
    return ext


def _add_pulse(out: list[float], events: list[tuple[float, float, int | None, float]],
               table: list[float], vol: float, gate: float = 1.0, release: float = 0.012) -> None:
    n = len(out)
    rel = max(1, int(release * SR))
    for t0, dur, midi, vel in events:
        if midi is None or dur <= 0:
            continue
        i0 = int(t0 * SR)
        i1 = min(n, int((t0 + dur * gate) * SR))
        if i0 >= n or i1 <= i0 + 4:
            continue
        length = i1 - i0
        inc = int(2.0 ** ((midi - 69) / 12.0) * 440.0 * (_PHASE / SR))
        amp = vol * vel
        ph = 0
        rel_start = length - rel
        for k in range(length):
            env = 1.0
            if k < 2:
                env = k * 0.5
            elif k > rel_start:
                env = (length - k) / rel
            out[i0 + k] += table[(ph >> 8) & 255] * (amp * env)
            ph += inc


def _add_bass(out: list[float], events: list[tuple[float, float, int, float]],
              wave_kind: str, vol: float, gate: float = 0.94) -> None:
    table = _TRI if wave_kind == "tri" else _PULSE[0.5]
    _add_pulse(out, [(t, d, m, v) for t, d, m, v in events], table, vol, gate=gate, release=0.02)


def _noise_burst(out: list[float], i0: int, dur: float, vol: float, decay: float,
                 lfsr: int = 0xACE1, hold: int = 1, start: float = 0.0) -> None:
    n = len(out)
    length = min(int(dur * SR), n - i0)
    if length <= 0:
        return
    s = 1.0
    for k in range(length):
        if k % hold == 0:
            bit = ((lfsr >> 0) ^ (lfsr >> 2) ^ (lfsr >> 3) ^ (lfsr >> 5)) & 1
            lfsr = (lfsr >> 1) | (bit << 15)
            s = 1.0 if (lfsr & 1) else -1.0
        x = (k + int(start * SR)) / max(1, length)
        out[i0 + k] += s * vol * (1.0 - x) ** decay


def _drum_hits(steps: int, step_sec: float, pattern: str) -> list[tuple[int, float]]:
    """Return (sample_index, velocity) hits for a drum pattern string."""
    hits: list[tuple[int, float]] = []
    if not pattern:
        return hits
    for st in range(steps):
        ch = pattern[st % len(pattern)]
        if ch in "xX":
            hits.append((int(st * step_sec * SR), 1.0))
        elif ch == "o":
            hits.append((int(st * step_sec * SR), 0.6))
    return hits


def _add_kick(out: list[float], hits: list[tuple[int, float]], vol: float = 0.62) -> None:
    n = len(out)
    length = int(0.115 * SR)
    for i0, vel in hits:
        if i0 >= n:
            continue
        ph = 0.0
        for k in range(min(length, n - i0)):
            x = k / length
            freq = 44.0 + 150.0 * (1.0 - x) ** 2.2
            ph += freq * (_PHASE / SR)
            env = (1.0 - x) ** 1.3
            out[i0 + k] += _TRI[int(ph) & 255] * (vol * vel * env)


def _add_snare(out: list[float], hits: list[tuple[int, float]], vol: float = 0.36) -> None:
    n = len(out)
    length = int(0.16 * SR)
    for i0, vel in hits:
        if i0 >= n:
            continue
        _noise_burst(out, i0, 0.16, vol * vel, 2.2, hold=1)
        ph = 0.0
        for k in range(min(length, n - i0)):
            x = k / length
            ph += (190.0 - 70.0 * x) * (_PHASE / SR)
            out[i0 + k] += _TRI[int(ph) & 255] * (vol * vel * 0.6 * (1.0 - x) ** 2.5)


def _add_hat(out: list[float], hits: list[tuple[int, float]], vol: float = 0.13,
             length: float = 0.035) -> None:
    for i0, vel in hits:
        _noise_burst(out, i0, length, vol * vel, 3.0, hold=1)


def render_track(track: Track) -> array.array:
    """Synthesize a whole track into signed 16-bit mono PCM samples."""
    steps = track.steps
    step_sec = track.step_sec
    total_sec = steps * step_sec
    n = max(1, int(total_sec * SR))
    out = [0.0] * n
    tones_by_bar: list[list[int]] = []
    for cname in track.chords:
        tones_by_bar.append(_extend(chord_tones(cname)))

    # lead voices
    lead_events = [(s * step_sec, d * step_sec, m, 1.0) for s, d, m in parse_melody(track.lead, track.bars)]
    _add_pulse(out, lead_events, _PULSE_FOR_DUTY.get(track.lead_duty, _PULSE[0.5]),
               track.lead_vol, gate=track.lead_gate)
    if track.lead2:
        _add_pulse(out, [(s * step_sec, d * step_sec, m, 0.8) for s, d, m in parse_melody(track.lead2, track.bars)],
                   _PULSE[0.125], track.lead_vol * 0.55, gate=0.85)

    # arpeggio
    if track.arp:
        arp_events = []
        astep = max(1, track.arp_step)
        for bar in range(track.bars):
            tones = tones_by_bar[bar]
            pat = track.arp
            for st in range(0, 16, astep):
                for rep in range(0, astep):
                    idx_step = st + rep
                    if rep > 0:
                        break
                    idx = pat[(idx_step // astep) % len(pat)]
                    midi = tones[idx % len(tones)] + 12
                    arp_events.append(((bar * 16 + st) * step_sec, astep * step_sec, midi, 1.0))
        _add_pulse(out, arp_events, _PULSE_FOR_DUTY.get(track.arp_duty, _PULSE[0.25]),
                   track.arp_vol, gate=track.arp_gate, release=0.008)

    # bass
    if track.bass:
        bass_events = []
        for bar in range(track.bars):
            tones = tones_by_bar[bar]
            pos = 0
            for tone_idx, dur in track.bass:
                midi = tones[tone_idx % len(tones)] - 12
                bass_events.append(((bar * 16 + pos) * step_sec, dur * step_sec, midi, 1.0))
                pos += dur
        _add_bass(out, bass_events, track.bass_wave, track.bass_vol)

    # drums
    if track.drums:
        for name, pat in track.drums.items():
            hits = _drum_hits(steps, step_sec, pat)
            if name == "kick":
                _add_kick(out, hits)
            elif name == "snare":
                _add_snare(out, hits)
            elif name == "hat":
                _add_hat(out, hits, vol=0.12, length=0.03)
            elif name == "ohat":
                _add_hat(out, hits, vol=0.16, length=0.11)

    return _finish(out, peak=min(0.92, 0.86 * track.gain), fade=0.004)


def _finish(out: list[float], peak: float = 0.85, fade: float = 0.003) -> array.array:
    n = len(out)
    f = min(n // 2, int(fade * SR))
    for k in range(f):
        g = k / f
        out[k] *= g
        out[n - 1 - k] *= g
    top = 0.0
    for v in out:
        a = v if v >= 0 else -v
        if a > top:
            top = a
    scale = (peak / top) if top > peak else 1.0
    data = array.array("h", bytes(2 * n))
    for i, v in enumerate(out):
        x = int(v * scale * 32767.0 + (0.5 if v >= 0 else -0.5))
        if x > 32767:
            x = 32767
        elif x < -32768:
            x = -32768
        data[i] = x
    return data


# --------------------------------------------------------------------------
# Sound effects
# --------------------------------------------------------------------------
def _sfx_buf(sec: float) -> list[float]:
    return [0.0] * int(sec * SR)


def _tone(out: list[float], t0: float, dur: float, f0: float, f1: float | None = None,
          duty: float = 0.5, vol: float = 0.4, decay: float = 0.0, attack: float = 0.002,
          gate: float = 1.0) -> None:
    table = _PULSE_FOR_DUTY.get(duty, _PULSE[0.5])
    n = len(out)
    i0 = int(t0 * SR)
    i1 = min(n, int((t0 + dur * gate) * SR))
    if i1 <= i0:
        return
    length = i1 - i0
    f_end = f0 if f1 is None else f1
    ph = 0.0
    a = max(1, int(attack * SR))
    for k in range(length):
        x = k / max(1, length - 1)
        f = f0 + (f_end - f0) * x
        ph += f * (_PHASE / SR)
        env = (1.0 - x) ** decay if decay else 1.0
        if k < a:
            env *= k / a
        out[i0 + k] += table[int(ph) >> 8 & 255] * (vol * env)


def _sfx_noise(out: list[float], t0: float, dur: float, vol: float = 0.4,
               decay: float = 1.6, hold: int = 1, seed: int = 0xACE1) -> None:
    _noise_burst(out, int(t0 * SR), dur, vol, decay, lfsr=seed, hold=hold)


def _sfx_menu_move() -> array.array:
    o = _sfx_buf(0.06)
    _tone(o, 0.0, 0.05, 1040, decay=1.0, duty=0.5, vol=0.28, gate=0.8)
    return _finish(o, 0.55)


def _sfx_menu_ok() -> array.array:
    o = _sfx_buf(0.14)
    _tone(o, 0.0, 0.055, 880, duty=0.25, vol=0.32, gate=0.9)
    _tone(o, 0.05, 0.085, 1320, duty=0.25, vol=0.32, gate=0.9)
    return _finish(o, 0.6)


def _sfx_menu_back() -> array.array:
    o = _sfx_buf(0.14)
    _tone(o, 0.0, 0.055, 660, duty=0.25, vol=0.3, gate=0.9)
    _tone(o, 0.05, 0.08, 440, duty=0.25, vol=0.3, gate=0.9)
    return _finish(o, 0.55)


def _sfx_enemy_die() -> array.array:
    o = _sfx_buf(0.16)
    _sfx_noise(o, 0.0, 0.12, vol=0.3, decay=2.2)
    _tone(o, 0.0, 0.13, 760, 230, duty=0.5, vol=0.26, decay=1.3)
    return _finish(o, 0.62)


def _sfx_midboss_die() -> array.array:
    o = _sfx_buf(0.6)
    _sfx_noise(o, 0.0, 0.55, vol=0.5, decay=1.5)
    _sfx_noise(o, 0.08, 0.3, vol=0.3, decay=2.0, seed=0x1234)
    _tone(o, 0.0, 0.5, 330, 65, duty=0.5, vol=0.34, decay=1.1)
    _tone(o, 0.04, 0.2, 660, 220, duty=0.25, vol=0.2, decay=1.2)
    return _finish(o, 0.72)


def _sfx_boss_die() -> array.array:
    o = _sfx_buf(1.1)
    _sfx_noise(o, 0.0, 1.05, vol=0.5, decay=1.2)
    _sfx_noise(o, 0.18, 0.5, vol=0.42, decay=1.6, seed=0x4567)
    _sfx_noise(o, 0.42, 0.5, vol=0.36, decay=1.8, seed=0x89AB)
    _tone(o, 0.0, 0.95, 240, 42, duty=0.5, vol=0.4, decay=0.9)
    _tone(o, 0.15, 0.5, 720, 140, duty=0.25, vol=0.22, decay=1.1)
    return _finish(o, 0.78)


def _sfx_player_hit() -> array.array:
    o = _sfx_buf(0.48)
    _sfx_noise(o, 0.0, 0.42, vol=0.5, decay=1.9)
    _tone(o, 0.0, 0.44, 540, 70, duty=0.5, vol=0.4, decay=1.0)
    _tone(o, 0.0, 0.25, 1080, 140, duty=0.5, vol=0.16, decay=1.4)
    return _finish(o, 0.72)


def _sfx_bomb() -> array.array:
    o = _sfx_buf(0.8)
    _sfx_noise(o, 0.0, 0.75, vol=0.42, decay=1.4, seed=0x7777)
    _tone(o, 0.0, 0.7, 170, 880, duty=0.25, vol=0.34, decay=1.2)
    _tone(o, 0.0, 0.6, 82, 38, duty=0.5, vol=0.46, decay=1.0)
    _tone(o, 0.12, 0.5, 1320, 2640, duty=0.125, vol=0.18, decay=1.6)
    return _finish(o, 0.76)


def _sfx_item() -> array.array:
    o = _sfx_buf(0.055)
    _tone(o, 0.0, 0.05, 1560, 1900, duty=0.25, vol=0.24, decay=1.2, gate=0.85)
    return _finish(o, 0.5)


def _sfx_power() -> array.array:
    o = _sfx_buf(0.26)
    for i, f in enumerate((660, 880, 1320, 1760)):
        _tone(o, i * 0.05, 0.07, f, duty=0.25, vol=0.32, decay=0.8, gate=0.95)
    return _finish(o, 0.65)


def _sfx_phase_start() -> array.array:
    o = _sfx_buf(0.16)
    _tone(o, 0.0, 0.14, 520, 760, duty=0.25, vol=0.3, decay=1.0)
    _sfx_noise(o, 0.0, 0.08, vol=0.14, decay=2.2)
    return _finish(o, 0.55)


def _sfx_spell_start() -> array.array:
    o = _sfx_buf(0.5)
    _tone(o, 0.0, 0.42, 320, 1280, duty=0.25, vol=0.32, decay=1.0)
    _sfx_noise(o, 0.08, 0.38, vol=0.2, decay=2.4, seed=0x2468)
    _tone(o, 0.3, 0.16, 1280, duty=0.125, vol=0.22, decay=0.5)
    return _finish(o, 0.66)


def _sfx_spell_capture() -> array.array:
    o = _sfx_buf(0.62)
    for i, f in enumerate((1047, 1319, 1568, 2093)):
        if i < 3:
            _tone(o, i * 0.075, 0.09, f, duty=0.25, vol=0.32, decay=0.6, gate=0.95)
        else:
            _tone(o, i * 0.075, 0.3, f, duty=0.25, vol=0.32, decay=1.0)
            _tone(o, i * 0.075, 0.3, f / 2, duty=0.5, vol=0.2, decay=1.2)
    _sfx_noise(o, 0.22, 0.32, vol=0.14, decay=2.4, seed=0x1357)
    return _finish(o, 0.7)


def _sfx_spell_fail() -> array.array:
    o = _sfx_buf(0.4)
    for i, f in enumerate((392, 330, 262)):
        _tone(o, i * 0.085, 0.1, f, duty=0.5, vol=0.3, decay=1.0, gate=0.95)
    return _finish(o, 0.58)


def _sfx_timeout() -> array.array:
    o = _sfx_buf(0.42)
    _tone(o, 0.0, 0.4, 700, 220, duty=0.5, vol=0.3, decay=1.0)
    _sfx_noise(o, 0.0, 0.2, vol=0.16, decay=2.2, seed=0x0F0F)
    return _finish(o, 0.58)


def _sfx_skill_orb() -> array.array:
    o = _sfx_buf(0.3)
    _tone(o, 0.0, 0.14, 880, 1320, duty=0.25, vol=0.3, decay=0.8)
    _tone(o, 0.1, 0.18, 1320, 1760, duty=0.125, vol=0.24, decay=0.8)
    _sfx_noise(o, 0.0, 0.2, vol=0.12, decay=2.5, seed=0x3333)
    return _finish(o, 0.62)


def _sfx_skill_spark() -> array.array:
    o = _sfx_buf(0.55)
    _tone(o, 0.0, 0.5, 220, 1800, duty=0.25, vol=0.34, decay=1.2)
    _tone(o, 0.0, 0.45, 110, 900, duty=0.5, vol=0.28, decay=1.0)
    _sfx_noise(o, 0.0, 0.5, vol=0.22, decay=1.8, seed=0x5555)
    return _finish(o, 0.7)


def _sfx_skill_timestop() -> array.array:
    o = _sfx_buf(0.65)
    _tone(o, 0.0, 0.6, 1500, 170, duty=0.125, vol=0.3, decay=1.0)
    _sfx_noise(o, 0.0, 0.55, vol=0.14, decay=2.6, hold=4, seed=0x9999)
    _tone(o, 0.35, 0.25, 300, 200, duty=0.5, vol=0.24, decay=0.6)
    return _finish(o, 0.66)


def _sfx_skill_slash() -> array.array:
    o = _sfx_buf(0.3)
    _sfx_noise(o, 0.0, 0.24, vol=0.4, decay=2.4, hold=1, seed=0xAAAA)
    _tone(o, 0.0, 0.24, 1700, 320, duty=0.25, vol=0.3, decay=1.4)
    return _finish(o, 0.66)


def _sfx_stage_clear() -> array.array:
    o = _sfx_buf(1.6)
    seq = ((0.0, 0.11, 784), (0.11, 0.11, 1047), (0.22, 0.11, 1319), (0.33, 0.2, 1568),
           (0.55, 0.11, 1319), (0.66, 0.11, 1568), (0.77, 0.6, 2093))
    for t0, dur, f in seq:
        _tone(o, t0, dur, f, duty=0.25, vol=0.34, decay=0.5, gate=0.92)
        _tone(o, t0, dur, f / 2.0, duty=0.5, vol=0.2, decay=0.7, gate=0.92)
    _tone(o, 0.77, 0.6, 1047, duty=0.25, vol=0.2, decay=0.8)
    _sfx_noise(o, 0.77, 0.5, vol=0.12, decay=2.6, seed=0xBEEF)
    return _finish(o, 0.74)


def _sfx_gameover() -> array.array:
    o = _sfx_buf(1.25)
    for i, f in enumerate((440, 349, 294, 220)):
        _tone(o, i * 0.26, 0.3, f, duty=0.25, vol=0.32, decay=0.9, gate=0.95)
        _tone(o, i * 0.26, 0.3, f / 2, duty=0.5, vol=0.22, decay=1.2, gate=0.95)
    return _finish(o, 0.62)


SFX_BUILDERS = {
    "menu_move": _sfx_menu_move,
    "menu_ok": _sfx_menu_ok,
    "menu_back": _sfx_menu_back,
    "enemy_die": _sfx_enemy_die,
    "midboss_die": _sfx_midboss_die,
    "boss_die": _sfx_boss_die,
    "player_hit": _sfx_player_hit,
    "bomb": _sfx_bomb,
    "item": _sfx_item,
    "power": _sfx_power,
    "phase_start": _sfx_phase_start,
    "spell_start": _sfx_spell_start,
    "spell_capture": _sfx_spell_capture,
    "spell_fail": _sfx_spell_fail,
    "timeout": _sfx_timeout,
    "skill_orb": _sfx_skill_orb,
    "skill_spark": _sfx_skill_spark,
    "skill_timestop": _sfx_skill_timestop,
    "skill_slash": _sfx_skill_slash,
    "stage_clear": _sfx_stage_clear,
    "gameover": _sfx_gameover,
}


# --------------------------------------------------------------------------
# WAV cache
# --------------------------------------------------------------------------
def cache_root() -> Path:
    base = os.environ.get("XDG_CACHE_HOME")
    root = Path(base) if base else Path.home() / ".cache"
    return root / "touhou-terminal"


def _write_wav_atomic(path: Path, samples: array.array) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    with wave.open(str(tmp), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(samples.tobytes())
    os.replace(tmp, path)


def track_path(key: str, cache_dir: Path | None = None) -> Path:
    return (cache_dir or cache_root()) / "music" / f"{key}.wav"


def sfx_path(name: str, cache_dir: Path | None = None) -> Path:
    return (cache_dir or cache_root()) / "sfx" / f"{name}.wav"


def ensure_track(key: str, cache_dir: Path | None = None) -> Path:
    """Return the cached WAV for a music track, synthesizing it if needed."""
    from .soundtrack import TRACKS
    if key not in TRACKS:
        raise KeyError(f"unknown track: {key!r}")
    path = track_path(key, cache_dir)
    if path.exists() and path.stat().st_size > 2000:
        return path
    _write_wav_atomic(path, render_track(TRACKS[key]))
    return path


# --------------------------------------------------------------------------
# Custom (local) music files
# --------------------------------------------------------------------------
CUSTOM_MUSIC_EXTS = (".mp3", ".flac", ".ogg", ".opus", ".wav", ".m4a", ".aac")

# Virtual boss slots: every heroine gets her own slot so each one can have
# her own theme file.  Without a custom file a slot falls back to one of the
# built-in synthesized boss tracks.
TRACK_FALLBACK: dict[str, str] = {
    "cirno": "boss1",
    "meiling": "boss1",
    "remilia": "boss2",
    "patchouli": "boss2",
    "sakuya": "boss3",
}

# Friendly file names that map onto a track slot.  Matching normalises names
# to lowercase letters/digits (CJK letters are kept) and ignores leading track
# numbers like "06. ".  The key itself (e.g. stage6.mp3) always has priority;
# among aliases the extension order in CUSTOM_MUSIC_EXTS decides.
TRACK_ALIASES: dict[str, tuple[str, ...]] = {
    "title": ("titletheme", "menu", "menutheme",
              "adreammorescarletthanred", "scarletdream", "赤より紅い夢"),
    # Stage themes: name the file after the stage key or the stage's girl.
    "stage1": ("stage1theme", "cirno", "asoulasredasagroundcherry", "groundcherry",
               "hoozuki", "ほおずきみたいに紅い魂"),
    "stage2": ("stage2theme", "meiling", "lunateelf", "lunate", "ルーネイトエルフ"),
    "stage3": ("stage3theme", "remilia", "shanghaialiceofmeiji17", "shanghaialice",
               "shanghaialicemeiji17", "meiji17", "明治十七年の上海アリス"),
    "stage4": ("stage4theme", "patchouli", "voilethemagiclibrary", "voile",
               "magiclibrary", "ヴワル魔法図書館"),
    "stage5": ("stage5theme", "sakuya", "maidandthepocketwatchofblood",
               "maidandthepocketwatch", "maidbloodclock", "pocketwatch",
               "メイドと血の懐中時計"),
    "stage6": ("stage6theme", "flandre", "flandrescarlet", "unowen", "unowenwasher",
               "owen", "centennial", "centennialfestival",
               "thecentennialfestivalformagicalgirls", "centennialfestivalformagicalgirls",
               "magicalgirls", "魔法少女達の百年祭"),
    # Boss themes: one slot per girl (EoSD girls each have their own).
    "cirno": ("boss1", "boss1theme", "belovedtomboyishgirl", "tomboyishgirl",
              "otenba", "otenbakomusume", "おてんば恋娘"),
    "meiling": ("boss1", "boss1theme", "hongmeiling", "shanghaiteahouse",
                "shanghaiteahousechinesetea", "chinesetea", "上海紅茶館", "上海紅茶館chinesetea"),
    "remilia": ("boss2", "boss2theme", "remiliascarlet", "scarlet",
                "septetteforthedeadprincess", "septette", "deadprincess",
                "亡き王女の為のセプテット"),
    "patchouli": ("boss2", "boss2theme", "patchouliknowledge", "library",
                  "lockedgirl", "lockedgirlthesecretroom", "thegirlssecretroom",
                  "lockedgirlthegirlssecretroom", "thesecretroom", "ラクトガール",
                  "ラクトガール少女密室"),
    "sakuya": ("boss3", "boss3theme", "sakuyasizayoi", "clocktower",
               "lunarclock", "lunarclocklunadial", "lunadial", "floweringnight",
               "月時計", "月時計ルナダイアル"),
    "final": ("finalboss", "finaltheme", "flandre", "flandrescarlet", "unowen",
              "unowenwasher", "unowenwasherher", "owen", "u.n. owen was her?",
              "U.N.オーエンは彼女なのか"),
    "ending": ("endingtheme", "staffroll", "credits",
               "eternitymoretransientthanscarlet", "crimsonbelvedere",
               "crimsonbelvedereeasterndream", "easterndream",
               "紅より儚い永遠", "紅楼", "紅楼easterndream"),
    "gameover": ("gameovertheme", "gameovertune"),
}

_TRACK_NUM_RE = re.compile(r"^\s*\d{1,3}\s*[\s._\-)\]]+\s*")


def custom_music_dir() -> Path:
    """Folder scanned for the player's own music files."""
    env = os.environ.get("TOUHOU_MUSIC_DIR")
    if env:
        return Path(env).expanduser()
    base = os.environ.get("XDG_CONFIG_HOME")
    root = Path(base) if base else Path.home() / ".config"
    return root / "touhou-terminal" / "music"


def _norm_name(text: str) -> str:
    """Normalise a file stem or alias: drop a leading track number and all
    punctuation/spaces, lowercase the rest (CJK characters are kept)."""
    text = _TRACK_NUM_RE.sub("", text, count=1)
    return "".join(ch for ch in text.lower() if ch.isalnum())


def track_names(key: str) -> tuple[str, ...]:
    """All normalised file stems accepted for ``key`` (key itself first)."""
    from .soundtrack import TRACKS
    if key not in TRACKS and key not in TRACK_ALIASES:
        raise KeyError(f"unknown track: {key!r}")
    names: list[str] = []
    for name in (key, *TRACK_ALIASES.get(key, ())):
        norm = _norm_name(name)
        if norm and norm not in names:
            names.append(norm)
    return tuple(names)


def resolve_custom_track(key: str, music_dir: Path | None = None) -> Path | None:
    """Return a local audio file overriding ``key``, or ``None``.

    Files in ``music_dir`` (default :func:`custom_music_dir`) are matched by
    normalised stem against :func:`track_names`.  A file named exactly after
    the slot (``stage6.mp3``, ``remilia.mp3``) wins over alias matches; among
    matches of the same tier the first extension in :data:`CUSTOM_MUSIC_EXTS`
    wins.
    """
    names = track_names(key)
    folder = Path(music_dir).expanduser() if music_dir is not None else custom_music_dir()
    try:
        entries = sorted(folder.iterdir(), key=lambda p: p.name.lower())
    except OSError:
        return None
    index: dict[str, tuple[int, Path]] = {}
    for entry in entries:
        try:
            if not entry.is_file():
                continue
        except OSError:
            continue
        ext = entry.suffix.lower()
        if ext not in CUSTOM_MUSIC_EXTS:
            continue
        norm = _norm_name(entry.stem)
        rank = CUSTOM_MUSIC_EXTS.index(ext)
        current = index.get(norm)
        if current is None or rank < current[0]:
            index[norm] = (rank, entry)
    direct = index.get(names[0])
    if direct is not None:
        return direct[1]
    aliases = set(names[1:])
    best: tuple[int, str, Path] | None = None
    for norm, (rank, entry) in index.items():
        if norm not in aliases:
            continue
        cand = (rank, entry.name.lower(), entry)
        if best is None or cand[:2] < best[:2]:
            best = cand
    return best[2] if best is not None else None


def track_source(key: str, cache_dir: Path | None = None,
                 music_dir: Path | None = None) -> Path:
    """Path of the audio file to play for ``key``: custom file or built-in WAV."""
    custom = resolve_custom_track(key, music_dir)
    if custom is not None:
        return custom
    return ensure_track(TRACK_FALLBACK.get(key, key), cache_dir)


def ensure_sfx(name: str, cache_dir: Path | None = None) -> Path:
    """Return the cached WAV for a sound effect, synthesizing it if needed."""
    if name not in SFX_BUILDERS:
        raise KeyError(f"unknown sfx: {name!r}")
    path = sfx_path(name, cache_dir)
    if path.exists() and path.stat().st_size > 200:
        return path
    _write_wav_atomic(path, SFX_BUILDERS[name]())
    return path


# --------------------------------------------------------------------------
# Playback
# --------------------------------------------------------------------------
def detect_player() -> str | None:
    env = os.environ.get("TOUHOU_AUDIO_PLAYER")
    if env:
        return env if shutil.which(env) or os.path.exists(env) else None
    for exe in ("ffplay", "pw-play", "paplay"):
        found = shutil.which(exe)
        if found:
            return found
    return None


class Audio:
    """Background music + one-shot sound effects through an external player.

    All methods are safe to call from the main thread; playback happens in
    daemon threads.  When no player is available (or the device fails), the
    audio simply switches itself off.
    """

    def __init__(self, music: bool = True, sfx: bool = True,
                 cache_dir: Path | None = None, player: str | None = None,
                 music_dir: Path | None = None) -> None:
        self._cache_dir = cache_dir
        self._music_dir = Path(music_dir).expanduser() if music_dir is not None else None
        self._player = player if player is not None else detect_player()
        self._music_on = bool(music) and bool(self._player)
        self._sfx_on = bool(sfx) and bool(self._player)
        self._muted = False
        self._want: str | None = None
        self._stop = False
        self._failed_music = False
        self._lock = threading.Lock()
        self._cv = threading.Condition(self._lock)
        self._music_thread: threading.Thread | None = None
        self._sfx_thread: threading.Thread | None = None
        self._sfx_q: queue.Queue = queue.Queue(maxsize=12)
        self._sfx_proc: subprocess.Popen | None = None

    # -- info ---------------------------------------------------------------
    @property
    def player(self) -> str | None:
        return self._player

    @property
    def music_enabled(self) -> bool:
        return self._music_on and not self._failed_music and self._player is not None

    @property
    def sfx_enabled(self) -> bool:
        return self._sfx_on and not self._failed_music

    @property
    def muted(self) -> bool:
        return self._muted

    @property
    def current_track(self) -> str | None:
        """The track that has been requested most recently (None = silent)."""
        return self._want

    # -- commands -----------------------------------------------------------
    def play_music(self, key: str | None) -> None:
        with self._cv:
            if key == self._want:
                return
            self._want = key
            self._cv.notify_all()
        if key is not None:
            self._ensure_music_thread()

    def sfx(self, name: str) -> None:
        if not self._sfx_on or self._muted:
            return
        try:
            self._sfx_q.put_nowait(name)
        except queue.Full:
            pass
        self._ensure_sfx_thread()

    def set_muted(self, muted: bool) -> None:
        with self._cv:
            self._muted = bool(muted)
            self._cv.notify_all()

    def toggle_mute(self) -> bool:
        self.set_muted(not self._muted)
        return self._muted

    def shutdown(self) -> None:
        with self._cv:
            self._stop = True
            self._cv.notify_all()
        try:
            self._sfx_q.put_nowait(None)
        except queue.Full:
            pass
        proc = self._sfx_proc
        if proc is not None:
            self._kill(proc)
        for th in (self._music_thread, self._sfx_thread):
            if th is not None and th.is_alive():
                th.join(timeout=1.5)

    # -- internals ----------------------------------------------------------
    @staticmethod
    def _kill(proc: subprocess.Popen) -> None:
        try:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=0.4)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=0.4)
        except Exception:
            pass

    def _cmd(self, path: Path, volume: float = 1.0) -> list[str]:
        exe = os.path.basename(self._player or "")
        if exe.startswith("ffplay"):
            cmd = [self._player, "-nodisp", "-autoexit", "-loglevel", "quiet"]
            if volume < 0.999:
                cmd += ["-volume", str(max(1, int(round(volume * 100))))]
            cmd.append(str(path))
            return cmd
        if exe.startswith("pw-play"):
            cmd = [self._player]
            if volume < 0.999:
                cmd.append(f"--volume={volume:.2f}")
            cmd.append(str(path))
            return cmd
        if exe.startswith("paplay"):
            cmd = [self._player]
            if volume < 0.999:
                cmd.append(f"--volume={int(round(volume * 65536))}")
            cmd.append(str(path))
            return cmd
        return [self._player, str(path)]

    def _ensure_music_thread(self) -> None:
        with self._cv:
            if self._music_thread is not None or not self._music_on or self._stop:
                return
            self._music_thread = threading.Thread(target=self._music_loop, name="touhou-music", daemon=True)
            self._music_thread.start()

    def _ensure_sfx_thread(self) -> None:
        with self._cv:
            if self._sfx_thread is not None or not self._sfx_on or self._stop:
                return
            self._sfx_thread = threading.Thread(target=self._sfx_loop, name="touhou-sfx", daemon=True)
            self._sfx_thread.start()

    def _music_loop(self) -> None:
        proc: subprocess.Popen | None = None
        playing: str | None = None
        started = 0.0
        try:
            while True:
                with self._cv:
                    if self._stop:
                        break
                    want = None if (self._muted or self._failed_music) else self._want
                    if proc is not None and (want != playing or proc.poll() is not None):
                        self._kill(proc)
                        proc = None
                        playing = None
                    if want is None or want == playing:
                        self._cv.wait(0.05)
                        continue
                try:
                    path = track_source(want, self._cache_dir, self._music_dir)
                except Exception:
                    with self._cv:
                        self._failed_music = True
                    continue
                with self._cv:
                    if self._stop or self._muted or self._failed_music or self._want != want:
                        continue
                    try:
                        proc = subprocess.Popen(
                            self._cmd(path, 0.72), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, start_new_session=True,
                        )
                    except Exception:
                        self._failed_music = True
                        proc = None
                        continue
                    playing = want
                    started = time.monotonic()
                while True:
                    time.sleep(0.03)
                    rc = proc.poll()
                    with self._cv:
                        if self._stop or self._muted or self._want != playing or self._failed_music:
                            break
                    if rc is not None:
                        if rc != 0 and time.monotonic() - started < 0.8:
                            with self._cv:
                                self._failed_music = True
                        else:
                            # natural end of the loop: start it again
                            with self._cv:
                                if not self._stop and not self._muted and self._want == playing:
                                    playing = None
                                    proc = None
                        break
        finally:
            if proc is not None:
                self._kill(proc)

    def _sfx_loop(self) -> None:
        while True:
            try:
                name = self._sfx_q.get(timeout=0.2)
            except queue.Empty:
                with self._cv:
                    if self._stop:
                        return
                continue
            if name is None:
                return
            if self._muted or self._stop:
                continue
            try:
                path = ensure_sfx(name, self._cache_dir)
                proc = subprocess.Popen(
                    self._cmd(path, 0.85), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL, start_new_session=True,
                )
            except Exception:
                continue
            self._sfx_proc = proc
            try:
                proc.wait(timeout=4.0)
            except subprocess.TimeoutExpired:
                self._kill(proc)
            except Exception:
                pass
            finally:
                if self._sfx_proc is proc:
                    self._sfx_proc = None
