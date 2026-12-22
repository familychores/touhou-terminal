"""Original chiptune soundtrack for Touhou Terminal (Touhou-style, all synthesized).

Melodies are written as ``note:steps`` tokens, 16 steps per bar (4 steps = a
quarter note, 1 step = a sixteenth).  ``|`` separates bars for readability.
The table is rendered to WAV by :mod:`game.music`.
"""
from __future__ import annotations

from .music import Track


def _t(key: str, bpm: float, chords: list[str], lead: list[str], *, arp=(0, 1, 2, 1, 2, 3, 2, 1),
       arp_step: int = 2, arp_duty: float = 0.125, arp_vol: float = 0.12,
       bass=((0, 2), (0, 2), (3, 2), (0, 2), (2, 2), (0, 2), (3, 2), (0, 2)),
       lead_duty: float = 0.5, lead2: list[str] | None = None, lead_vol: float = 0.34,
       drums: str = "pop", gain: float = 1.0) -> Track:
    assert len(chords) == len(lead), f"{key}: {len(chords)} chords vs {len(lead)} lead bars"
    if lead2 is not None:
        assert len(lead2) == len(lead), f"{key}: lead2 bar count"
    beat, off, hat, snare = {
        "pop": ("x.......x.......", "....x.......x...", "x.x.x.x.x.x.x.x.", None),
        "drive": ("x.......x...x...", "....x.......x...", "x.x.x.x.x.x.x.x.", None),
        "rush": ("x..x....x...x...", "....x.......x...", "x.x.x.x.x.x.x.x.", None),
        "half": ("x.......x.......", None, "x.x.x.x.x.x.x.x.", None),
    }[drums]
    d: dict[str, str] = {"kick": beat, "hat": hat}
    if snare:
        d["snare"] = snare
    return Track(
        key=key, bpm=bpm, chords=chords,
        lead=" | ".join(lead),
        lead2=" | ".join(lead2) if lead2 else None,
        arp=list(arp) if arp else None, arp_step=arp_step, arp_duty=arp_duty, arp_vol=arp_vol,
        bass=list(bass), lead_duty=lead_duty, lead_vol=lead_vol, drums=d, gain=gain,
    )


_FIFTH = ((0, 4), (0, 4), (2, 4), (0, 4))


TRACKS: dict[str, Track] = {}

# ---------------------------------------------------------------- title theme
TRACKS["title"] = _t(
    "title", 108,
    ["am", "f", "c", "g", "am", "f", "g", "e", "am", "f", "c", "g", "dm", "am", "e", "am"],
    [
        "e5:4 a5:4 g5:2 e5:2 c5:4",
        "f5:4 a5:4 g5:2 f5:2 e5:4",
        "e5:4 g5:2 c6:2 b5:4 g5:4",
        "a5:2 g5:2 d5:4 g5:4 b4:4",
        "e5:4 a5:4 c6:4 b5:4",
        "a5:4 f5:2 a5:2 c6:4 a5:4",
        "b5:4 d6:4 b5:2 g5:2 d5:4",
        "e5:2 g#5:2 b5:4 e6:4 d6:4",
        "c6:4 a5:4 e5:2 a5:2 c6:4",
        "a5:4 f5:4 c6:2 a5:2 f5:4",
        "g5:4 e5:4 c6:4 g5:4",
        "d6:4 b5:4 g5:2 a5:2 b5:4",
        "a5:4 d6:4 f6:4 e6:4",
        "c6:4 a5:2 e5:2 a5:4 c6:4",
        "b5:4 g#5:4 e6:4 d6:2 b5:2",
        "a5:8 r:8",
    ],
    lead_duty=0.25, drums="pop", bass=_FIFTH,
)

# --------------------------------------------------------------- stage themes
TRACKS["stage1"] = _t(
    "stage1", 136,
    ["am", "f", "g", "c", "am", "f", "g", "e", "f", "g", "em", "am", "f", "g", "e", "am"],
    [
        "a5:2 c6:2 e6:2 c6:2 d6:2 c6:2 a5:4",
        "f5:2 a5:2 c6:2 a5:2 g5:2 a5:2 f5:4",
        "g5:2 b5:2 d6:2 b5:2 e6:2 d6:2 b5:4",
        "c6:2 e6:2 g6:2 e6:2 c6:4 r:4",
        "e6:2 c6:2 a5:2 c6:2 e6:2 d6:2 c6:4",
        "f6:2 c6:2 a5:2 c6:2 f6:2 e6:2 c6:4",
        "d6:2 b5:2 g5:2 b5:2 d6:2 e6:2 d6:4",
        "b5:2 g#5:2 e5:2 g#5:2 b5:4 e6:2 r:2",
        "c6:2 f6:2 e6:2 c6:2 a5:4 c6:4",
        "b5:2 d6:2 c6:2 b5:2 g5:4 b5:4",
        "g5:2 b5:2 e6:2 b5:2 g6:2 e6:2 b5:4",
        "a5:4 c6:2 e6:2 a6:4 e6:4",
        "a5:2 c6:2 f6:2 c6:2 e6:2 c6:2 a5:4",
        "b5:2 d6:2 g6:2 d6:2 b5:2 g5:2 b5:4",
        "e6:2 b5:2 g#5:2 b5:2 e6:2 d6:2 b5:4",
        "a5:4 e5:4 a5:4 r:4",
    ],
    lead_duty=0.5, drums="pop",
)

TRACKS["stage2"] = _t(
    "stage2", 146,
    ["d", "bm", "g", "a", "d", "bm", "em", "a", "bm", "g", "d", "a", "bm", "g", "a", "d"],
    [
        "d5:2 f#5:2 a5:2 f#5:2 d6:4 a5:4",
        "b5:2 f#5:2 d5:2 f#5:2 b5:2 a5:2 f#5:4",
        "g5:2 b5:2 d6:2 b5:2 a5:2 b5:2 g5:4",
        "a5:2 c#6:2 e6:2 c#6:2 a5:4 r:4",
        "f#5:2 a5:2 d6:2 a5:2 f#6:2 e6:2 d6:4",
        "d6:2 b5:2 f#5:2 b5:2 d6:2 c#6:2 b5:4",
        "e5:2 g5:2 b5:2 g5:2 e6:2 d6:2 b5:4",
        "c#6:2 a5:2 e5:2 a5:2 c#6:4 e6:4",
        "b5:2 d6:2 f#6:2 d6:2 b5:2 a5:2 b5:4",
        "g5:2 b5:2 d6:2 b5:2 g6:2 d6:2 b5:4",
        "a5:2 d6:2 f#6:2 d6:2 a5:2 f#5:2 a5:4",
        "e5:2 a5:2 c#6:2 a5:2 e6:2 c#6:2 a5:4",
        "d6:2 b5:2 f#5:2 b5:2 d6:2 b5:2 f#5:4",
        "b5:2 g5:2 d5:2 g5:2 b5:2 d6:2 b5:4",
        "c#6:2 a5:2 e5:2 a5:2 c#6:2 e6:2 c#6:4",
        "d6:4 a5:4 d5:4 r:4",
    ],
    lead_duty=0.25, drums="pop",
    lead2=[
        "f#5:2 f#5:2 a5:2 a5:2 b5:2 b5:2 a5:4",
        "d5:2 d5:2 f#5:2 f#5:2 g5:2 g5:2 f#5:4",
        "b5:2 b5:2 d6:2 d6:2 c#6:2 c#6:2 b5:4",
        "e5:2 e5:2 a5:2 a5:2 c#6:4 e6:4",
        "d5:2 d5:2 f#5:2 f#5:2 a5:2 a5:2 f#5:4",
        "b5:2 b5:2 d6:2 d6:2 b5:2 b5:2 d6:4",
        "g5:2 g5:2 b5:2 b5:2 g5:2 g5:2 b5:4",
        "a5:2 a5:2 c#6:2 c#6:2 e5:4 a5:4",
        "f#5:2 f#5:2 b5:2 b5:2 d6:2 d6:2 b5:4",
        "d6:2 d6:2 b5:2 b5:2 g5:2 g5:2 b5:4",
        "f#5:2 f#5:2 a5:2 a5:2 d5:2 d5:2 f#5:4",
        "a5:2 a5:2 c#6:2 c#6:2 e6:2 e6:2 c#6:4",
        "b5:2 b5:2 d6:2 d6:2 b5:2 b5:2 d6:4",
        "g5:2 g5:2 b5:2 b5:2 d6:2 d6:2 b5:4",
        "a5:2 a5:2 c#6:2 c#6:2 e6:2 e6:2 a5:4",
        "f#5:4 a5:4 f#5:4 r:4",
    ],
)

TRACKS["stage3"] = _t(
    "stage3", 152,
    ["em", "c", "d", "bm", "em", "c", "a", "b", "em", "g", "d", "a", "em", "c", "b", "em"],
    [
        "e5:2 g5:2 b5:2 e6:2 d6:2 b5:2 g5:4",
        "c6:2 g5:2 e5:2 g5:2 c6:2 b5:2 g5:4",
        "d6:2 a5:2 f#5:2 a5:2 d6:2 c6:2 a5:4",
        "b5:2 f#5:2 d5:2 f#5:2 b5:4 r:4",
        "e6:2 b5:2 g5:2 b5:2 e6:2 d6:2 b5:4",
        "c6:2 g5:2 e5:2 c6:2 e6:2 c6:2 g5:4",
        "a5:2 c6:2 e6:2 c6:2 a5:2 e5:2 a5:4",
        "b5:2 d#6:2 f#6:2 d#6:2 b5:4 r:4",
        "b5:2 e6:2 g6:2 e6:2 d6:2 b5:2 g5:4",
        "g5:2 b5:2 d6:2 b5:2 g6:2 d6:2 b5:4",
        "a5:2 d6:2 f#6:2 d6:2 a6:2 f#6:2 d6:4",
        "a5:2 c6:2 e6:2 c6:2 a5:2 e5:2 a5:4",
        "e6:2 b5:2 g5:2 b5:2 e6:2 d6:2 b5:4",
        "c6:2 g5:2 e5:2 g5:2 c6:2 b5:2 g5:4",
        "b5:2 f#5:2 d#5:2 f#5:2 b5:2 a5:2 f#5:4",
        "e6:4 b5:4 e5:4 r:4",
    ],
    lead_duty=0.5, drums="drive",
)

TRACKS["stage4"] = _t(
    "stage4", 134,
    ["dm", "bb", "f", "c", "dm", "gm", "bb", "a", "dm", "f", "bb", "a", "gm", "dm", "a", "dm"],
    [
        "d5:4 f5:2 a5:2 d6:4 c6:2 a5:2",
        "bb5:4 d6:2 f6:2 e6:4 d6:4",
        "c6:4 a5:2 c6:2 f6:4 e6:2 c6:2",
        "e6:4 c6:4 g5:4 r:4",
        "d6:2 a5:2 f5:2 a5:2 d6:2 e6:2 f6:4",
        "g6:2 d6:2 bb5:2 d6:2 g6:2 f6:2 d6:4",
        "bb5:2 d6:2 f6:2 d6:2 bb5:2 a5:2 bb5:4",
        "a5:2 c#6:2 e6:2 c#6:2 a5:4 r:4",
        "f6:2 d6:2 a5:2 d6:2 f6:2 e6:2 d6:4",
        "c6:2 a5:2 f5:2 a5:2 c6:2 d6:2 c6:4",
        "d6:2 bb5:2 f5:2 bb5:2 d6:2 c6:2 bb5:4",
        "a5:2 c#6:2 e6:2 c#6:2 a5:2 e5:2 a5:4",
        "bb5:2 d6:2 g6:2 d6:2 bb5:2 g5:2 bb5:4",
        "a5:2 d6:2 f6:2 d6:2 a5:2 f5:2 a5:4",
        "e5:2 a5:2 c#6:2 a5:2 e6:2 d6:2 c#6:4",
        "d6:4 a5:4 d5:4 r:4",
    ],
    lead_duty=0.25, drums="pop",
)

TRACKS["stage5"] = _t(
    "stage5", 158,
    ["am", "g", "f", "e", "am", "g", "f", "e", "f", "g", "c", "am", "f", "g", "e", "e"],
    [
        "a5:2 e6:2 a5:2 c6:2 b5:2 e6:2 c6:4",
        "g5:2 d6:2 g5:2 b5:2 a5:2 d6:2 b5:4",
        "f5:2 c6:2 f5:2 a5:2 g5:2 c6:2 a5:4",
        "e5:2 b5:2 e5:2 g#5:2 b5:4 e6:4",
        "a5:2 c6:2 e6:2 c6:2 a5:2 c6:2 e6:4",
        "g5:2 b5:2 d6:2 b5:2 g5:2 b5:2 d6:4",
        "f5:2 a5:2 c6:2 a5:2 f5:2 a5:2 c6:4",
        "e5:2 g#5:2 b5:2 g#5:2 e6:4 r:4",
        "c6:2 a5:2 f5:2 a5:2 c6:2 d6:2 c6:4",
        "b5:2 g5:2 d5:2 g5:2 b5:2 c6:2 b5:4",
        "c6:2 g5:2 e5:2 g5:2 c6:2 e6:2 g6:4",
        "a5:2 e6:2 c6:2 a5:2 e5:4 a5:4",
        "a5:2 c6:2 f6:2 c6:2 a5:2 f5:2 a5:4",
        "g5:2 b5:2 d6:2 b5:2 g5:2 e5:2 g5:4",
        "g#5:2 b5:2 e6:2 b5:2 g#5:2 e5:2 g#5:4",
        "e6:2 b5:2 g#5:2 e5:2 e6:4 r:4",
    ],
    lead_duty=0.25, drums="drive",
    bass=((0, 2), (3, 2), (0, 2), (3, 2), (2, 2), (3, 2), (0, 2), (3, 2)),
    arp=(0, 1, 2, 3, 2, 1, 2, 3),
)

TRACKS["stage6"] = _t(
    "stage6", 170,
    ["dm", "a", "dm", "a", "bb", "f", "g", "a", "dm", "c", "bb", "a", "gm", "dm", "a", "dm"],
    [
        "d5:2 f5:2 a5:2 d6:2 c6:2 a5:2 f5:2 a5:2",
        "e5:2 a5:2 c#6:2 e6:2 d6:2 c#6:2 a5:2 e5:2",
        "d5:2 f5:2 a5:2 d6:2 f6:2 e6:2 d6:2 a5:2",
        "c#6:2 a5:2 e5:2 a5:2 c#6:4 e6:4",
        "bb5:2 d6:2 f6:2 d6:2 bb5:2 f5:2 bb5:2 d6:2",
        "c6:2 f6:2 a6:2 f6:2 c6:2 a5:2 f5:2 a5:2",
        "b5:2 d6:2 g6:2 d6:2 b5:2 g5:2 b5:2 d6:2",
        "a5:2 c#6:2 e6:2 c#6:2 a5:4 r:4",
        "d6:2 a5:2 f5:2 a5:2 d6:2 c6:2 a5:2 f5:2",
        "c6:2 g5:2 e5:2 g5:2 c6:2 bb5:2 g5:2 e5:2",
        "bb5:2 f5:2 d5:2 f5:2 bb5:2 a5:2 f5:2 d5:2",
        "a5:2 c#6:2 e6:2 a6:2 e6:2 c#6:2 a5:2 e5:2",
        "g5:2 bb5:2 d6:2 g6:2 f6:2 d6:2 bb5:2 g5:2",
        "a5:2 d6:2 f6:2 a6:2 f6:2 d6:2 a5:2 f5:2",
        "e5:2 a5:2 c#6:2 e6:2 a6:2 e6:2 c#6:2 a5:2",
        "d6:4 a5:4 d5:8",
    ],
    lead_duty=0.25, drums="rush",
    lead2=[
        "a4:2 a4:2 d5:2 d5:2 f5:2 f5:2 d5:2 d5:2",
        "a4:2 a4:2 c#5:2 c#5:2 e5:2 e5:2 c#5:2 c#5:2",
        "a4:2 a4:2 d5:2 d5:2 a5:2 a5:2 f5:2 f5:2",
        "e5:2 e5:2 c#5:2 c#5:2 a4:4 a4:4",
        "d5:2 d5:2 bb4:2 bb4:2 d5:2 d5:2 f5:2 f5:2",
        "a4:2 a4:2 c5:2 c5:2 f5:2 f5:2 c5:2 c5:2",
        "g4:2 g4:2 b4:2 b4:2 d5:2 d5:2 g5:2 g5:2",
        "e5:2 e5:2 a5:2 a5:2 c#5:4 e5:4",
        "f5:2 f5:2 a5:2 a5:2 f5:2 f5:2 d5:2 d5:2",
        "e5:2 e5:2 g5:2 g5:2 e5:2 e5:2 c5:2 c5:2",
        "d5:2 d5:2 f5:2 f5:2 d5:2 d5:2 bb4:2 bb4:2",
        "c#5:2 c#5:2 e5:2 e5:2 a5:2 a5:2 e5:2 e5:2",
        "bb4:2 bb4:2 d5:2 d5:2 g5:2 g5:2 d5:2 d5:2",
        "a4:2 a4:2 d5:2 d5:2 f5:2 f5:2 d5:2 d5:2",
        "e5:2 e5:2 a5:2 a5:2 c#6:2 c#6:2 a5:2 a5:2",
        "d5:4 f5:4 a4:8",
    ],
)

# ---------------------------------------------------------------- boss themes
TRACKS["boss1"] = _t(
    "boss1", 166,
    ["am", "f", "g", "e", "am", "f", "g", "e", "f", "g", "am", "am", "f", "g", "e", "e"],
    [
        "a5:2 e6:2 a5:2 c6:2 e6:2 d6:2 c6:2 b5:2",
        "c6:2 a5:2 f5:2 a5:2 c6:2 b5:2 a5:4",
        "b5:2 d6:2 g5:2 b5:2 d6:2 e6:2 d6:2 b5:2",
        "e6:2 b5:2 g#5:2 b5:2 e6:4 d6:4",
        "a5:2 c6:2 e6:2 a6:2 g6:2 e6:2 c6:2 e6:2",
        "f6:2 c6:2 a5:2 c6:2 f6:2 e6:2 c6:2 a5:2",
        "g6:2 d6:2 b5:2 d6:2 g6:2 f6:2 d6:2 b5:2",
        "e6:2 b5:2 g#5:2 b5:2 e6:2 d6:2 b5:2 g#5:2",
        "a5:2 c6:2 f6:2 c6:2 a6:2 f6:2 c6:2 a5:2",
        "b5:2 d6:2 g6:2 d6:2 b6:2 g6:2 d6:2 b5:2",
        "c6:2 e6:2 a6:2 e6:2 c6:2 e6:2 a5:4",
        "a5:2 c6:2 e6:2 a6:2 e6:4 c6:4",
        "f6:2 c6:2 a5:2 c6:2 f6:2 g6:2 a6:4",
        "g6:2 d6:2 b5:2 d6:2 g6:2 a6:2 b6:4",
        "g#6:2 e6:2 b5:2 e6:2 g#6:2 b6:2 g#6:4",
        "e6:2 b5:2 g#5:2 e5:2 e6:4 r:4",
    ],
    lead_duty=0.5, drums="drive",
)

TRACKS["boss2"] = _t(
    "boss2", 174,
    ["dm", "bb", "c", "a", "dm", "bb", "g", "a", "dm", "c", "bb", "a", "bb", "c", "d", "a"],
    [
        "d6:2 a5:2 f5:2 a5:2 d6:2 e6:2 f6:4",
        "f6:2 d6:2 bb5:2 d6:2 f6:2 e6:2 d6:4",
        "e6:2 c6:2 g5:2 c6:2 e6:2 d6:2 c6:4",
        "e6:2 c#6:2 a5:2 c#6:2 e6:4 r:4",
        "a6:2 f6:2 d6:2 f6:2 a6:2 g6:2 f6:2 d6:2",
        "bb5:2 d6:2 f6:2 bb6:2 a6:2 f6:2 d6:2 bb5:2",
        "g5:2 bb5:2 d6:2 g6:2 f6:2 d6:2 bb5:2 g5:2",
        "a5:2 c#6:2 e6:2 a6:2 e6:4 c#6:4",
        "d6:2 a5:2 f5:2 a5:2 d6:2 f6:2 e6:2 d6:2",
        "c6:2 g5:2 e5:2 g5:2 c6:2 e6:2 d6:2 c6:2",
        "bb5:2 f5:2 d5:2 f5:2 bb5:2 d6:2 c6:2 bb5:2",
        "a5:2 c#6:2 e6:2 c#6:2 a6:4 e6:4",
        "bb5:2 d6:2 f6:2 d6:2 bb6:2 f6:2 d6:2 bb5:2",
        "c6:2 e6:2 g6:2 e6:2 c6:2 e6:2 g6:4",
        "d6:2 f#6:2 a6:2 f#6:2 d6:2 e6:2 f#6:4",
        "e6:2 a5:2 c#6:2 e6:2 a6:4 r:4",
    ],
    lead_duty=0.25, drums="drive",
    bass=((0, 2), (3, 2), (0, 2), (3, 2), (2, 2), (3, 2), (0, 2), (3, 2)),
)

TRACKS["boss3"] = _t(
    "boss3", 180,
    ["em", "c", "d", "b", "em", "c", "d", "b", "am", "em", "c", "d", "em", "g", "a", "b"],
    [
        "e6:2 b5:2 g5:2 b5:2 e6:2 d6:2 b5:2 g5:2",
        "c6:2 g5:2 e5:2 g5:2 c6:2 b5:2 g5:2 e5:2",
        "d6:2 a5:2 f#5:2 a5:2 d6:2 c6:2 a5:2 f#5:2",
        "b5:2 f#5:2 d#5:2 f#5:2 b5:2 a5:2 f#5:2 d#5:2",
        "e6:2 b5:2 g5:2 b5:2 e6:2 f#6:2 g6:4",
        "c6:2 e6:2 g6:2 e6:2 c6:2 b5:2 g5:4",
        "d6:2 f#6:2 a6:2 f#6:2 d6:2 e6:2 d6:4",
        "b5:2 d#6:2 f#6:2 d#6:2 b6:4 r:4",
        "a5:2 c6:2 e6:2 c6:2 a6:2 e6:2 c6:2 a5:2",
        "g5:2 b5:2 e6:2 b5:2 g6:2 e6:2 b5:2 g5:2",
        "g5:2 c6:2 e6:2 c6:2 g6:2 e6:2 c6:2 g5:2",
        "a5:2 d6:2 f#6:2 d6:2 a6:2 f#6:2 d6:2 a5:2",
        "e6:2 b5:2 g5:2 b5:2 e6:2 g6:2 b6:2 g6:2",
        "d6:2 b5:2 g5:2 b5:2 d6:2 g6:2 b6:2 g6:2",
        "c#6:2 a5:2 e5:2 a5:2 c#6:2 e6:2 a6:2 e6:2",
        "b5:2 d#6:2 f#6:2 b6:2 b5:4 r:4",
    ],
    lead_duty=0.25, drums="rush",
    bass=((0, 2), (3, 2), (0, 2), (3, 2), (2, 2), (3, 2), (0, 2), (3, 2)),
)

TRACKS["final"] = _t(
    "final", 184,
    ["dm", "c", "bb", "a", "dm", "c", "bb", "a", "gm", "dm", "bb", "a", "gm", "c", "dm", "a"],
    [
        "d6:2 f6:2 a6:2 f6:2 d6:2 e6:2 f6:2 d6:2",
        "c6:2 e6:2 g6:2 e6:2 c6:2 d6:2 e6:2 c6:2",
        "bb5:2 d6:2 f6:2 d6:2 bb6:2 f6:2 d6:2 bb5:2",
        "a5:2 c#6:2 e6:2 c#6:2 a6:4 e6:4",
        "d6:2 a5:2 d6:2 f6:2 a6:2 g6:2 f6:2 d6:2",
        "c6:2 g5:2 c6:2 e6:2 g6:2 f6:2 e6:2 c6:2",
        "bb5:2 f5:2 bb5:2 d6:2 f6:2 e6:2 d6:2 bb5:2",
        "a5:2 c#6:2 e6:2 a6:2 g6:2 e6:2 c#6:2 a5:2",
        "g5:2 bb5:2 d6:2 g6:2 f6:2 d6:2 bb5:2 g5:2",
        "a5:2 d6:2 f6:2 a6:2 g6:2 f6:2 d6:2 a5:2",
        "bb5:2 d6:2 f6:2 bb6:2 a6:2 f6:2 d6:2 bb5:2",
        "a5:2 c#6:2 e6:2 a6:2 e6:2 c#6:2 a5:2 e5:2",
        "bb5:2 d6:2 g6:2 bb6:2 a6:2 g6:2 d6:2 bb5:2",
        "c6:2 e6:2 g6:2 c7:2 bb6:2 g6:2 e6:2 c6:2",
        "d6:2 f6:2 a6:2 d7:2 c7:2 a6:2 f6:2 d6:2",
        "e6:2 a5:2 c#6:2 e6:2 a6:4 r:4",
    ],
    lead_duty=0.25, drums="rush",
    bass=((0, 2), (0, 2), (3, 2), (0, 2), (2, 2), (0, 2), (3, 2), (2, 2)),
    lead2=[
        "a4:2 a4:2 d5:2 d5:2 f5:2 f5:2 d5:2 d5:2",
        "g4:2 g4:2 c5:2 c5:2 e5:2 e5:2 c5:2 c5:2",
        "bb4:2 bb4:2 d5:2 d5:2 f5:2 f5:2 d5:2 d5:2",
        "a4:2 a4:2 c#5:2 c#5:2 e5:2 e5:2 c#5:2 c#5:2",
        "a4:2 a4:2 d5:2 d5:2 f5:2 f5:2 a5:2 a5:2",
        "g4:2 g4:2 c5:2 c5:2 e5:2 e5:2 g5:2 g5:2",
        "bb4:2 bb4:2 d5:2 d5:2 f5:2 f5:2 bb5:2 bb5:2",
        "a4:2 a4:2 c#5:2 c#5:2 e5:2 e5:2 a5:2 a5:2",
        "g4:2 g4:2 bb4:2 bb4:2 d5:2 d5:2 g5:2 g5:2",
        "a4:2 a4:2 d5:2 d5:2 f5:2 f5:2 a5:2 a5:2",
        "bb4:2 bb4:2 d5:2 d5:2 f5:2 f5:2 bb5:2 bb5:2",
        "c#5:2 c#5:2 e5:2 e5:2 a5:2 a5:2 e5:2 e5:2",
        "g5:2 g5:2 d5:2 d5:2 bb4:2 bb4:2 g4:2 g4:2",
        "c5:2 c5:2 e5:2 e5:2 g5:2 g5:2 c6:2 c6:2",
        "d5:2 d5:2 f5:2 f5:2 a5:2 a5:2 d6:2 d6:2",
        "a4:2 a4:2 c#5:2 c#5:2 e5:2 e5:2 a5:2 a5:2",
    ],
)

# ---------------------------------------------------------- ending / game over
TRACKS["ending"] = _t(
    "ending", 96,
    ["f", "c", "dm", "bb", "f", "c", "bb", "c", "dm", "bb", "f", "c"],
    [
        "a5:4 c6:4 f6:4 e6:2 c6:2",
        "g5:4 c6:4 e6:4 d6:2 c6:2",
        "f5:4 a5:4 d6:4 c6:2 a5:2",
        "bb5:4 d6:4 f6:4 d6:4",
        "c6:4 a5:4 f5:4 a5:4",
        "e6:4 c6:4 g5:4 c6:4",
        "d6:4 bb5:4 f5:4 bb5:4",
        "c6:4 e6:4 g6:4 e6:4",
        "f6:4 d6:4 a5:4 d6:4",
        "f6:4 d6:4 bb5:4 d6:4",
        "c6:4 a5:4 f5:4 a5:4",
        "g5:4 e5:4 c6:4 r:4",
    ],
    lead_duty=0.5, drums="half", bass=_FIFTH,
    arp=(0, 1, 2, 3, 2, 1, 2, 1), arp_vol=0.13,
)

TRACKS["gameover"] = _t(
    "gameover", 80,
    ["am", "f", "dm", "e", "am", "f", "e", "am"],
    [
        "a5:4 e5:4 c6:4 b5:4",
        "a5:4 f5:4 c6:4 a5:4",
        "f5:4 d5:4 a5:4 f5:4",
        "e5:4 g#5:4 b5:4 e6:4",
        "e6:4 c6:4 a5:4 e5:4",
        "f5:4 a5:4 c6:4 f6:4",
        "e6:4 b5:4 g#5:4 e5:4",
        "a5:8 r:8",
    ],
    lead_duty=0.5, drums="half", bass=_FIFTH,
    arp=(0, 1, 2, 1, 0, 1, 2, 1), arp_vol=0.1,
)

__all__ = ["TRACKS"]
