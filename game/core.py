"""Core visual primitives: packed RGB colours, pixel font and pixel-art sprites."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Sequence


# --------------------------------------------------------------------------
# Colours (packed 0xRRGGBB integers)
# --------------------------------------------------------------------------
def hx(s: str) -> int:
    return int(s.lstrip("#"), 16)


def clamp(v: float) -> int:
    return 0 if v < 0 else 255 if v > 255 else int(v)


def to_rgb(c: int) -> tuple[int, int, int]:
    return (c >> 16) & 255, (c >> 8) & 255, c & 255


def from_rgb(r: int, g: int, b: int) -> int:
    return (clamp(r) << 16) | (clamp(g) << 8) | clamp(b)


def lerp(a: int, b: int, t: float) -> int:
    if t <= 0:
        return a
    if t >= 1:
        return b
    ar, ag, ab = (a >> 16) & 255, (a >> 8) & 255, a & 255
    br, bg, bb = (b >> 16) & 255, (b >> 8) & 255, b & 255
    return (
        (int(ar + (br - ar) * t) << 16)
        | (int(ag + (bg - ag) * t) << 8)
        | int(ab + (bb - ab) * t)
    )


def add(a: int, b: int) -> int:
    r = ((a >> 16) & 255) + ((b >> 16) & 255)
    g = ((a >> 8) & 255) + ((b >> 8) & 255)
    bl = (a & 255) + (b & 255)
    return (min(255, r) << 16) | (min(255, g) << 8) | min(255, bl)


def scale(c: int, k: float) -> int:
    return (
        (clamp(((c >> 16) & 255) * k) << 16)
        | (clamp(((c >> 8) & 255) * k) << 8)
        | clamp((c & 255) * k)
    )


def mix(a: int, b: int, t: float) -> int:
    return lerp(a, b, t)


# Global UI palette
BG = hx("#070612")
PANEL = hx("#0D0B1F")
PANEL_HI = hx("#171433")
BORDER = hx("#2C2760")
TEXT = hx("#ECE9FF")
DIM = hx("#8A84BC")
FAINT = hx("#4A457A")
GOLD = hx("#FFD166")
RED = hx("#FF3D5A")
PINK = hx("#FF7BC8")
CYAN = hx("#66E0FF")
GREEN = hx("#6BF0A0")
ORANGE = hx("#FF9B4D")
PURPLE = hx("#B08CFF")
WHITE = hx("#FFFFFF")
BLACK = hx("#000000")


# --------------------------------------------------------------------------
# 5x7 pixel font (for the big logo and pixel-art headings)
# --------------------------------------------------------------------------
_FONT_ROWS: dict[str, str] = {
    "A": ".###.#...##...#######...##...##...#",
    "B": "####.#...##...#####.#...##...#####.",
    "C": ".###.#...##....#....#....#...#.###.",
    "D": "####.#...##...##...##...##...#####.",
    "E": "######....#....####.#....#....#####",
    "F": "######....#....####.#....#....#....",
    "G": ".###.#...##....#.####...##...#.###.",
    "H": "#...##...##...#######...##...##...#",
    "I": "#####..#....#....#....#....#..#####",
    "J": "..###...#....#....#....#.#..#..##..",
    "K": "#...##..#.#.#..##...#.#..#..#.#...#",
    "L": "#....#....#....#....#....#....#####",
    "M": "#...###.###.#.##.#.##...##...##...#",
    "N": "#...###..##.#.##..###...##...##...#",
    "O": ".###.#...##...##...##...##...#.###.",
    "P": "####.#...##...#####.#....#....#....",
    "Q": ".###.#...##...##...##.#.##..#..##.#",
    "R": "####.#...##...#####.#.#..#..#.#...#",
    "S": ".#####....#.....###.....#....#####.",
    "T": "#####..#....#....#....#....#....#..",
    "U": "#...##...##...##...##...##...#.###.",
    "V": "#...##...##...##...##...#.#.#...#..",
    "W": "#...##...##...##.#.##.#.###.###...#",
    "X": "#...##...#.#.#...#...#.#.#...##...#",
    "Y": "#...##...#.#.#...#....#....#....#..",
    "Z": "#####....#...#...#...#...#....#####",
    "0": ".###.#...##..###.#.###..##...#.###.",
    "1": "..#...##....#....#....#....#...###.",
    "2": ".###.#...#....#...#...#...#...#####",
    "3": "####.....#....#..###.....#....####.",
    "4": "...#...##..#.#.#..####...#....#....",
    "5": "######....#....####.....##...#.###.",
    "6": ".###.#....#....####.#...##...#.###.",
    "7": "#####....#...#...#....#....#....#..",
    "8": ".###.#...##...#.###.#...##...#.###.",
    "9": ".###.#...##...#.####....#....#.###.",
    ".": "..........................##...##..",
    ",": "...............#..##...#...#.......",
    "!": "..#....#....#....#....#.........#..",
    "?": ".###.#...#....#...#...#.........#..",
    ":": "..........#....#...........#....#..",
    "-": "...............#####...............",
    "+": ".......#....#..#####..#....#.......",
    "/": "....#...#...#...#...#...#....#.....",
    "'": "..#....#....#......................",
    "(": "...#...#...#....#....#....#....#...",
    ")": ".#.....#.....#....#....#....#...#..",
    "&": ".##..#..#.#.#...#.#.#.##..#..##.#..",
    "*": ".......#..#####..###...#.#.........",
    " ": "...................................",
}
_FONT: dict[str, list[str]] = {}
for _ch, _flat in _FONT_ROWS.items():
    _flat = _flat.ljust(35, ".")
    _FONT[_ch] = [_flat[i * 5:(i + 1) * 5] for i in range(7)]


def text_width(text: str, scale: int = 1, spacing: int = 1) -> int:
    return len(text) * (5 * scale + spacing) - spacing if text else 0


def draw_pixel_text(
    scr,
    x: int,
    y: int,
    text: str,
    color: int | Sequence[int],
    scale: int = 1,
    spacing: int = 1,
    shadow: int | None = None,
) -> None:
    """Draw blocky 5x7 pixel text.  ``color`` may be a list of per-row colours."""
    cx = x
    for ch in text.upper():
        glyph = _FONT.get(ch, _FONT["?"])
        for row, line in enumerate(glyph):
            if isinstance(color, (list, tuple)):
                c = color[min(row, len(color) - 1)]
            else:
                c = color
            for col, bit in enumerate(line):
                if bit != "#":
                    continue
                px = cx + col * scale
                py = y + row * scale
                if shadow is not None:
                    scr.fill_rect(px + scale, py + scale, scale, scale, shadow)
                    scr.fill_rect(px + 2, py + 2, scale, scale, shadow)
                scr.fill_rect(px, py, scale, scale, c)
        cx += 5 * scale + spacing


def draw_pixel_text_outline(
    scr,
    x: int,
    y: int,
    text: str,
    color: int | Sequence[int],
    outline: int,
    scale: int = 1,
    spacing: int = 1,
) -> None:
    for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, -1), (-1, 1), (1, 1)):
        draw_pixel_text(scr, x + ox, y + oy, text, outline, scale, spacing)
    draw_pixel_text(scr, x, y, text, color, scale, spacing)


# --------------------------------------------------------------------------
# Sprites
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class Sprite:
    w: int
    h: int
    pixels: tuple[tuple[int, int, int] | None, ...]  # row-major, (dx, dy, colour) or None

    @classmethod
    def from_art(cls, rows: Sequence[str], palette: dict[str, int]) -> "Sprite":
        pixels: list[tuple[int, int, int] | None] = []
        w = max(len(r) for r in rows)
        for y, row in enumerate(rows):
            for x in range(w):
                ch = row[x] if x < len(row) else "."
                col = palette.get(ch) if ch != "." else None
                pixels.append((x, y, col) if col is not None else None)
        return cls(w, len(rows), tuple(pixels))

    def recolor(self, mapping: dict[int, int]) -> "Sprite":
        return Sprite(
            self.w,
            self.h,
            tuple(None if p is None else (p[0], p[1], mapping.get(p[2], p[2])) for p in self.pixels),
        )

    def scaled(self, k: int) -> "Sprite":
        if k <= 1:
            return self
        pixels: list[tuple[int, int, int] | None] = []
        for y in range(self.h * k):
            for x in range(self.w * k):
                src = self.pixels[(y // k) * self.w + (x // k)]
                pixels.append(None if src is None else (x, y, src[2]))
        return Sprite(self.w * k, self.h * k, tuple(pixels))

    def draw(self, scr, x: float, y: float, flash: float = 0.0, alpha: float = 1.0, tint: int | None = None) -> None:
        ix, iy = int(round(x)), int(round(y))
        for p in self.pixels:
            if p is None:
                continue
            dx, dy, col = p
            if flash > 0:
                col = lerp(col, 0xFFFFFF, min(1.0, flash))
            if tint is not None:
                col = lerp(col, tint, 0.45)
            if alpha >= 1.0:
                scr.set(ix + dx, iy + dy, col)
            else:
                scr.add(ix + dx, iy + dy, col, alpha)

    def draw_centered(self, scr, cx: float, cy: float, **kw) -> None:
        self.draw(scr, cx - self.w / 2 + 0.5, cy - self.h / 2 + 0.5, **kw)


# ---- Player: Reimu-like shrine maiden (back view, facing up) ---------------
PLAYER_ART = [
    "....r.r....",
    "...rrrrr...",
    "..rrhhhrr..",
    ".hhhhhhhhh.",
    ".hhhHHHhhh.",
    ".hhhhhhhhh.",
    ".hhhhhhhhh.",
    "..rwwwwwr..",
    ".rRrwwwrRr.",
    ".r.rwwwr.r.",
    "..rwwwwwr..",
    "..rrwwwrr..",
    "...ww.ww...",
    "...w...w...",
]
_PLAYER_PAL = {
    "h": hx("#3A2238"),
    "H": hx("#7B4066"),
    "r": hx("#E23B57"),
    "R": hx("#FF7188"),
    "w": hx("#F7F2FF"),
    "W": hx("#C7BEE6"),
    "s": hx("#FFD8B5"),
}
REIMU = Sprite.from_art(PLAYER_ART, _PLAYER_PAL)
# Marisa (black dress, blonde) and Sakuya (blue maid, silver hair): recolours
# of the same back-view shrine-maiden silhouette.
MARISA = REIMU.recolor({
    _PLAYER_PAL["h"]: hx("#E8C45C"), _PLAYER_PAL["H"]: hx("#FFF0A8"),
    _PLAYER_PAL["r"]: hx("#2A2238"), _PLAYER_PAL["R"]: hx("#6A5A8C"),
})
SAKUYA_PLAYER = REIMU.recolor({
    _PLAYER_PAL["h"]: hx("#BFD0E8"), _PLAYER_PAL["H"]: hx("#F2F7FF"),
    _PLAYER_PAL["r"]: hx("#3350C8"), _PLAYER_PAL["R"]: hx("#7F9BFF"),
})

# ---- Small fairy (palette-driven) ------------------------------------------
_FAIRY_ART = [
    "w.......w",
    "ww.....ww",
    "www.h.www",
    "..hhhhh..",
    ".hhssshh.",
    "..ddddd..",
    ".ddDdDdd.",
    "..ddddd..",
    "...d.d...",
]


def make_fairy(hair: int, dress: int, dress_hi: int, wing: int, wing_hi: int | None = None) -> Sprite:
    pal = {
        "h": hair,
        "s": hx("#FFE2C8"),
        "d": dress,
        "D": dress_hi,
        "w": wing,
    }
    return Sprite.from_art(_FAIRY_ART, pal)


FAIRY_BLUE = make_fairy(hx("#8FD3FF"), hx("#3D7BFF"), hx("#9CC8FF"), hx("#3FA9E8"))
FAIRY_RED = make_fairy(hx("#FF9AA8"), hx("#E23B57"), hx("#FFB0BB"), hx("#D64C6B"))
FAIRY_GREEN = make_fairy(hx("#A6F2B8"), hx("#2FA866"), hx("#C4FFD2"), hx("#3FCB82"))
FAIRY_PURPLE = make_fairy(hx("#C9B0FF"), hx("#7A4FE0"), hx("#E2D2FF"), hx("#9B6BFF"))
FAIRY_YELLOW = make_fairy(hx("#FFE79A"), hx("#D9A93A"), hx("#FFF3C2"), hx("#F2C24E"))
FAIRY_ICE = make_fairy(hx("#C9F2FF"), hx("#5FBBFF"), hx("#E8FAFF"), hx("#9BE6FF"))

# ---- Bosses ----------------------------------------------------------------
CIRNO_ART = [
    "i.....c.....i",
    "ii...ccc...ii",
    "iii.cchcc.iii",
    ".iicchhhciii.",
    "..ichhHhhci..",
    "...chhhhhc...",
    "...chssshc...",
    "..cchssshcc..",
    "..cbbbbbbbc..",
    ".cbbBbbbbBbc.",
    ".cbbBbbbbBbc.",
    "..cbbbbbbbc..",
    "..wbbbbbbbw..",
    "..w.wwwww.w..",
    "....w...w....",
]
_CIRNO_PAL = {
    "i": hx("#9BE6FF"),
    "c": hx("#47B8FF"),
    "h": hx("#7FD0FF"),
    "H": hx("#D4F4FF"),
    "s": hx("#FFE3C8"),
    "b": hx("#2F6BFF"),
    "B": hx("#9CC8FF"),
    "w": hx("#EFFAFF"),
}
CIRNO = Sprite.from_art(CIRNO_ART, _CIRNO_PAL)
CIRNO_SHOT = hx("#6FE3FF")

MEILING_ART = [
    ".....ggg.....",
    "....gGGGg....",
    "..rrrgggrrr..",
    ".rrrrrrrrrrr.",
    "..rhhhhhhhr..",
    "..rhhHHHhhr..",
    "..rhhhhhhhr..",
    "..rhssssshr..",
    "..rhs.s.shr..",
    ".ggggggggggg.",
    "ggGggGggGggGg",
    "ggggggggggggg",
    ".gwwwwwwwwwg.",
    ".gwwwwwwwwwg.",
    "..ggg...ggg..",
]
_MEILING_PAL = {
    "g": hx("#2F9E62"),
    "G": hx("#8BF0B0"),
    "r": hx("#D94A4A"),
    "h": hx("#F28080"),
    "H": hx("#FFC2C2"),
    "s": hx("#FFE3C8"),
    "w": hx("#FFF3D6"),
}
MEILING = Sprite.from_art(MEILING_ART, _MEILING_PAL)
MEILING_SHOT = hx("#FFD166")

REMILIA_ART = [
    "k.....r.....k",
    "kk...rrr...kk",
    "kkk.rrhhr.kkk",
    ".kkrhhHhhrkk.",
    "..khhhhhhhk..",
    "...hhsshhh...",
    "...hsssssh...",
    "..rrhssshrr..",
    "..rrrrrrrrr..",
    ".rrRrrrrrRrr.",
    ".rrRrrrrrRrr.",
    "..rrrrrrrrr..",
    "..wrrrrrrrw..",
    "..w.wwwww.w..",
    "....w...w....",
]
_REMILIA_PAL = {
    "k": hx("#3A2440"),
    "r": hx("#D9264A"),
    "R": hx("#FF6B86"),
    "h": hx("#B9A8E8"),
    "H": hx("#EFE6FF"),
    "s": hx("#FFE0C8"),
    "w": hx("#F2E6FF"),
}
REMILIA = Sprite.from_art(REMILIA_ART, _REMILIA_PAL)
REMILIA_SHOT = hx("#FF4D6D")

PATCHOULI_ART = [
    ".....hhhh....",
    "...hhHHHHhh..",
    "..hHHppppHHh.",
    "..hpppppppph.",
    "..hpppPPppph.",
    "..pphssssspp.",
    "...phsssssp..",
    "...ppssssspp.",
    "..rppppppppr.",
    ".rrvvvVvvvrr.",
    ".rvvvVvvvVvvr",
    ".rvvvvvvvvvvr",
    "..rvvvgvvvvr.",
    "..rvvvvvvvvr.",
    "...rrr..rrr..",
]
_PATCHOULI_PAL = {
    "h": hx("#5A3E9E"), "H": hx("#9A7BE8"),
    "p": hx("#7A4FC8"), "P": hx("#C9A8FF"),
    "s": hx("#FFE2CC"), "r": hx("#E86BB0"),
    "v": hx("#4A2E8A"), "V": hx("#8A6BE0"), "g": hx("#FFD166"),
}
PATCHOULI = Sprite.from_art(PATCHOULI_ART, _PATCHOULI_PAL)
PATCHOULI_SHOT = hx("#C49BFF")

SAKUYA_ART = [
    "....wwwww....",
    "...wwhhhww...",
    "..hHhhhhhHh..",
    "..hhhhhhhhh..",
    "..hhssssshh..",
    "..hhssssshh..",
    "...hsssssh...",
    "...wwsssww...",
    "..wbbbbbbbw..",
    ".wbbrbbbbrbw.",
    ".wbbBbbbbbBw.",
    ".wbbbbbbbbbw.",
    "..wbbbbbbbw..",
    "...www.www...",
    "...kk...kk...",
]
_SAKUYA_PAL = {
    "h": hx("#C9D6EE"), "H": hx("#F2F7FF"), "w": hx("#F7F9FF"),
    "b": hx("#3D5BD9"), "B": hx("#7B95FF"), "s": hx("#FFE2CC"),
    "r": hx("#E23B57"), "k": hx("#2A3560"),
}
SAKUYA = Sprite.from_art(SAKUYA_ART, _SAKUYA_PAL)
SAKUYA_SHOT = hx("#BFE4FF")

FLANDRE_ART = [
    "c...wwwww...c",
    "cC..whhhw..Cc",
    "cdc.hHhHh.cdc",
    "cdchhhhhhhcdc",
    ".dchssssshcd.",
    "..chssssssc..",
    "...hsssssh...",
    "..rchssshcr..",
    ".rrrrrrrrrrr.",
    "drrRrrrrrRrrd",
    ".rrRrrrrrRrr.",
    "..rrrrrrrrr..",
    "..wrrrrrrrw..",
    "..w.wwwww.w..",
    "....w...w....",
]
_FLANDRE_PAL = {
    "h": hx("#FFE07A"), "H": hx("#FFF6C0"), "w": hx("#F7F2FF"),
    "r": hx("#D9264A"), "R": hx("#FF6B86"), "s": hx("#FFE2CC"),
    "c": hx("#FF9BD0"), "C": hx("#9BE8FF"), "d": hx("#FF4D5E"),
}
FLANDRE = Sprite.from_art(FLANDRE_ART, _FLANDRE_PAL)
FLANDRE_SHOT = hx("#FF4D6D")

# ---- Small decorative icons -------------------------------------------------
HEART_ART = [
    ".r.r.",
    "rRrRr",
    "rRRRr",
    ".rrr.",
]
HEART = Sprite.from_art(HEART_ART, {"r": hx("#FF3D5A"), "R": hx("#FFA3B1")})

STAR_ART = [
    "..y..",
    ".yYy.",
    "yyYyy",
    ".yYy.",
    ".y.y.",
]
STAR = Sprite.from_art(STAR_ART, {"y": hx("#FFC845"), "Y": hx("#FFF2B3")})


def heart_outline() -> Sprite:
    heart = Sprite.from_art(HEART_ART, {"r": hx("#4A1F35"), "R": hx("#4A1F35")})
    return heart


HEART_EMPTY = heart_outline()
STAR_EMPTY = Sprite.from_art(STAR_ART, {"y": hx("#3B355E"), "Y": hx("#3B355E")})

FAIRY_CYAN = make_fairy(hx("#9BF2FF"), hx("#1FA6C8"), hx("#C9FAFF"), hx("#3FD8F0"))
FAIRY_SILVER = make_fairy(hx("#E6F0FF"), hx("#7C96B8"), hx("#F4F8FF"), hx("#A9C2E0"))
FAIRY_CRYSTAL = make_fairy(hx("#FFD1E8"), hx("#FF5C8A"), hx("#FFFFFF"), hx("#FFA6C9"))

# Sprite registry used by stages and side panels
SPRITES: dict[str, Sprite] = {
    "fairy_blue": FAIRY_BLUE,
    "fairy_ice": FAIRY_ICE,
    "fairy_cyan": FAIRY_CYAN,
    "fairy_red": FAIRY_RED,
    "fairy_green": FAIRY_GREEN,
    "fairy_yellow": FAIRY_YELLOW,
    "fairy_purple": FAIRY_PURPLE,
    "fairy_silver": FAIRY_SILVER,
    "fairy_crystal": FAIRY_CRYSTAL,
    "fairy_ice_big": FAIRY_ICE.scaled(2),
    "fairy_rainbow": FAIRY_YELLOW.scaled(2),
    "fairy_red_big": FAIRY_RED.scaled(2),
    "fairy_purple_big": FAIRY_PURPLE.scaled(2),
    "fairy_silver_big": FAIRY_SILVER.scaled(2),
    "fairy_crystal_big": FAIRY_CRYSTAL.scaled(2),
    "cirno": CIRNO,
    "meiling": MEILING,
    "remilia": REMILIA,
    "patchouli": PATCHOULI,
    "sakuya": SAKUYA,
    "flandre": FLANDRE,
    "reimu": REIMU,
    "marisa": MARISA,
    "sakuya_player": SAKUYA_PLAYER,
}

# Accent colour per stage / boss
ACCENTS = {
    "ice": hx("#7FE3FF"),
    "garden": hx("#FFD166"),
    "scarlet": hx("#FF5566"),
    "voile": hx("#B08CFF"),
    "clock": hx("#9FD8FF"),
    "extra": hx("#FF3D5A"),
    "title": hx("#FF6B86"),
    "gold": hx("#FFD166"),
    "violet": hx("#C49BFF"),
    "silver": hx("#D6E4FF"),
    "crimson": hx("#FF3355"),
}
