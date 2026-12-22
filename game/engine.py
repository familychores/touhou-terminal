"""Low-level terminal engine: truecolor half-block framebuffer + raw input."""
from __future__ import annotations

import os
import select
import shutil
import sys
import termios
import tty
import unicodedata
from collections import deque
from typing import Iterable

from .core import BG, add, clamp, from_rgb, lerp, scale, to_rgb


# --------------------------------------------------------------------------
# Display-width aware text helpers (CJK glyphs occupy two terminal cells)
# --------------------------------------------------------------------------
def char_width(ch: str) -> int:
    if unicodedata.combining(ch):
        return 0
    return 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1


def dwidth(s: str) -> int:
    """Width of *s* in terminal columns."""
    return sum(char_width(c) for c in s)


def clip_width(s: str, width: int) -> str:
    """Truncate *s* so that it fits into *width* terminal columns."""
    if width <= 0:
        return ""
    used = 0
    out: list[str] = []
    for ch in s:
        w = char_width(ch)
        if used + w > width:
            break
        out.append(ch)
        used += w
    return "".join(out)


_NO_LINE_START = set("，。、；：？！）》」』】〉…ー”’·,.;:!?)]}»%")
_NO_LINE_END = set("（《「『【〈“‘([{«")


def _wrap_units(s: str, width: int) -> list[tuple[str, int, bool]]:
    """Split text into layout units: words/wide glyphs, spaces and newlines."""
    raw: list[tuple[str, int, bool]] = []
    buf = ""
    for ch in s:
        if ch == "\n":
            if buf:
                raw.append((buf, dwidth(buf), False))
                buf = ""
            raw.append(("", 0, True))
            continue
        if ch == " ":
            if buf:
                raw.append((buf, dwidth(buf), False))
                buf = ""
            raw.append((" ", 1, True))
            continue
        if char_width(ch) == 2:
            if buf:
                raw.append((buf, dwidth(buf), False))
                buf = ""
            raw.append((ch, 2, False))
            continue
        buf += ch
    if buf:
        raw.append((buf, dwidth(buf), False))
    # hard-split units that are wider than a whole line (long words)
    units: list[tuple[str, int, bool]] = []
    for text, w, is_space in raw:
        if w <= width or len(text) <= 1:
            units.append((text, w, is_space))
            continue
        chunk = ""
        cw = 0
        for ch in text:
            cwid = char_width(ch)
            if cw + cwid > width and chunk:
                units.append((chunk, cw, False))
                chunk, cw = "", 0
            chunk += ch
            cw += cwid
        if chunk:
            units.append((chunk, cw, False))
    return units


def wrap_text(s: str, width: int) -> list[str]:
    """Wrap text to *width* terminal columns (word wrap for Latin, char wrap for CJK)."""
    if width <= 0:
        return [s]
    units = _wrap_units(s, width)
    q = deque(units)
    lines: list[str] = []
    while q:
        while q and q[0][2]:
            q.popleft()
        if not q:
            break
        first = q.popleft()
        line: list[tuple[str, int, bool]] = [first]
        lw = first[1]
        while q:
            if q[0][2]:
                # collapse a run of spaces to one and test the next unit
                j = 0
                while j < len(q) and q[j][2]:
                    j += 1
                if j >= len(q):
                    q.clear()
                    break
                nxt = q[j]
                if lw + 1 + nxt[1] > width:
                    break
                for _ in range(j):
                    q.popleft()
                line.append((" ", 1, True))
                lw += 1
                continue
            nxt = q[0]
            if lw + nxt[1] <= width:
                line.append(nxt)
                lw += nxt[1]
                q.popleft()
                continue
            # the unit does not fit on this line
            if nxt[0] in _NO_LINE_START and len(line) > 1:
                while line and line[-1][2]:
                    line.pop()
                last = line.pop()
                q.appendleft(last)  # re-flow it on the next line before nxt
            break
        # an opening bracket should not be left dangling at the end of a line
        carry: list[tuple[str, int, bool]] = []
        while len(line) > 1 and line[-1][0] in _NO_LINE_END:
            carry.insert(0, line.pop())
        for unit in reversed(carry):
            q.appendleft(unit)
        while line and line[-1][2]:
            line.pop()
        if line:
            lines.append("".join(u[0] for u in line))
    return lines or [""]


class Screen:
    """A cell grid where every character cell holds *two* vertical pixels.

    The upper half is drawn with the foreground colour and the lower half with
    the background colour of the U+2580 (upper half block) glyph.  An optional
    text layer can be placed on top of the pixel canvas.
    """

    def __init__(self, cols: int, rows: int) -> None:
        self.cols = cols
        self.rows = rows
        self.w = cols
        self.h = rows * 2
        self.px: list[list[int]] = [[BG] * cols for _ in range(self.h)]
        self.txt: list[tuple[str, int, int] | None] = [None] * (cols * rows)

    # -- pixel canvas -------------------------------------------------------
    def clear(self, color: int = BG) -> None:
        self.px = [[color] * self.w for _ in range(self.h)]
        self.txt = [None] * (self.cols * self.rows)

    def set(self, x: int, y: int, color: int) -> None:
        if 0 <= x < self.w and 0 <= y < self.h:
            self.px[y][x] = color

    def get(self, x: int, y: int) -> int:
        if 0 <= x < self.w and 0 <= y < self.h:
            return self.px[y][x]
        return BG

    def add(self, x: int, y: int, color: int, alpha: float = 1.0) -> None:
        if 0 <= x < self.w and 0 <= y < self.h:
            if alpha < 1.0:
                color = scale(color, alpha)
            self.px[y][x] = add(self.px[y][x], color)

    def blend(self, x: int, y: int, color: int, alpha: float) -> None:
        if alpha <= 0 or not (0 <= x < self.w and 0 <= y < self.h):
            return
        if alpha >= 1.0:
            self.px[y][x] = color
        else:
            self.px[y][x] = lerp(self.px[y][x], color, alpha)

    def fill_rect(self, x: int, y: int, w: int, h: int, color: int, alpha: float = 1.0) -> None:
        x0, x1 = max(0, x), min(self.w, x + w)
        y0, y1 = max(0, y), min(self.h, y + h)
        if x0 >= x1 or y0 >= y1:
            return
        if alpha >= 1.0:
            row = [color] * (x1 - x0)
            for yy in range(y0, y1):
                self.px[yy][x0:x1] = row
        else:
            c = scale(color, alpha)
            for yy in range(y0, y1):
                row = self.px[yy]
                for xx in range(x0, x1):
                    row[xx] = add(row[xx], c)

    def fill_rect_blend(self, x: int, y: int, w: int, h: int, color: int, alpha: float) -> None:
        x0, x1 = max(0, x), min(self.w, x + w)
        y0, y1 = max(0, y), min(self.h, y + h)
        for yy in range(y0, y1):
            row = self.px[yy]
            for xx in range(x0, x1):
                row[xx] = lerp(row[xx], color, alpha)

    def outline_rect(self, x: int, y: int, w: int, h: int, color: int) -> None:
        self.fill_rect(x, y, w, 1, color)
        self.fill_rect(x, y + h - 1, w, 1, color)
        self.fill_rect(x, y, 1, h, color)
        self.fill_rect(x + w - 1, y, 1, h, color)

    def circle(self, cx: float, cy: float, r: float, color: int, alpha: float = 1.0, soft: float = 0.0) -> None:
        x0, x1 = int(cx - r - soft - 1), int(cx + r + soft + 2)
        y0, y1 = int(cy - r - soft - 1), int(cy + r + soft + 2)
        for yy in range(y0, y1):
            if not (0 <= yy < self.h):
                continue
            dy = yy - cy
            for xx in range(x0, x1):
                if not (0 <= xx < self.w):
                    continue
                d = ((xx - cx) ** 2 + dy * dy) ** 0.5
                if d <= r:
                    if alpha >= 1.0:
                        self.px[yy][xx] = color
                    else:
                        self.px[yy][xx] = add(self.px[yy][xx], scale(color, alpha))
                elif soft > 0 and d <= r + soft:
                    k = 1.0 - (d - r) / soft
                    self.px[yy][xx] = add(self.px[yy][xx], scale(color, alpha * k * k))

    def vertical_gradient(self, x: int, y: int, w: int, h: int, stops: list[tuple[float, int]]) -> None:
        """Paint a vertical gradient.  ``stops`` = [(position 0..1, colour), ...]."""
        x0, x1 = max(0, x), min(self.w, x + w)
        for yy in range(max(0, y), min(self.h, y + h)):
            t = (yy - y) / max(1, h - 1)
            c = _sample_stops(stops, t)
            if x0 < x1:
                self.px[yy][x0:x1] = [c] * (x1 - x0)

    def rows_gradient(self, stops: list[tuple[float, int]]) -> None:
        self.vertical_gradient(0, 0, self.w, self.h, stops)

    # -- text layer ---------------------------------------------------------
    def _set_cell(self, x: int, y: int, ch: str, fg: int, bg: int) -> None:
        if 0 <= x < self.cols and 0 <= y < self.rows:
            self.txt[y * self.cols + x] = (ch, fg, bg)

    def text(self, x: int, y: int, s: str, fg: int, bg: int | None = None, clip: bool = True) -> int:
        """Draw a string on the text layer.  ``bg=None`` samples the lower pixel.

        Double-width glyphs (CJK) occupy two cells: the second cell stores an
        empty continuation marker with the same colours.  Returns the column
        just after the last drawn cell.
        """
        if not (0 <= y < self.rows):
            return x
        row = y * self.cols
        cx = x
        for ch in s:
            w = char_width(ch)
            if w == 0:
                continue
            if cx < 0:
                cx += w
                continue
            if cx >= self.cols:
                if clip:
                    break
                cx += w
                continue
            b = bg
            if b is None:
                b = self.px[min(self.h - 1, y * 2 + 1)][cx]
            if w == 2:
                if cx + 1 >= self.cols:
                    if clip:
                        break
                    cx += 2
                    continue
                self.txt[row + cx] = (ch, fg, b)
                self.txt[row + cx + 1] = ("", fg, b)
            else:
                self.txt[row + cx] = (ch, fg, b)
            cx += w
        return cx

    def text_center(self, y: int, s: str, fg: int, bg: int | None = None, width: int | None = None, x0: int = 0) -> int:
        w = self.cols if width is None else width
        x = x0 + max(0, (w - dwidth(s)) // 2)
        return self.text(x, y, s, fg, bg)

    def text_right(self, x_right: int, y: int, s: str, fg: int, bg: int | None = None) -> int:
        return self.text(x_right - dwidth(s), y, s, fg, bg)

    def box(self, x: int, y: int, w: int, h: int, fg: int, bg: int, style: int = 1) -> None:
        """Draw a single-line box using box-drawing characters on the text layer."""
        if w < 2 or h < 2:
            return
        tl, tr, bl, br, hz, vt = ("┌", "┐", "└", "┘", "─", "│") if style == 1 else ("╭", "╮", "╰", "╯", "─", "│")
        self.text(x, y, tl + hz * (w - 2) + tr, fg, bg)
        for yy in range(y + 1, y + h - 1):
            self.text(x, yy, vt, fg, bg)
            self._set_cell(x + w - 1, yy, vt, fg, bg)
        self.text(x, y + h - 1, bl + hz * (w - 2) + br, fg, bg)

    def panel(self, x: int, y: int, w: int, h: int, bg: int = None, border: int | None = None) -> None:
        """Filled panel with pixel border; coordinates in character cells."""
        bg = BG if bg is None else bg
        self.fill_rect(x, y * 2, w, h * 2, bg)
        if border is not None:
            self.fill_rect(x, y * 2, w, 1, border)
            self.fill_rect(x, (y + h) * 2 - 1, w, 1, border)
            self.fill_rect(x, y * 2, 1, h * 2, border)
            self.fill_rect(x + w - 1, y * 2, 1, h * 2, border)

    # -- output -------------------------------------------------------------
    def compose_rows(self) -> list[list[tuple[str, int, int]]]:
        cols, rows = self.cols, self.rows
        out: list[list[tuple[str, int, int]]] = []
        for cy in range(rows):
            row: list[tuple[str, int, int]] = []
            top = self.px[cy * 2]
            bot = self.px[cy * 2 + 1]
            base = cy * cols
            for cx in range(cols):
                t = self.txt[base + cx]
                if t is not None:
                    row.append(t)
                else:
                    row.append(("▀", top[cx], bot[cx]))
            out.append(row)
        return out

    def to_ansi(self, prev: list[list[tuple[str, int, int]]] | None = None) -> str:
        """Serialise the screen into a single truecolor ANSI frame."""
        parts: list[str] = ["\x1b[H"]
        cur_fg = cur_bg = -1
        rows = self.compose_rows()
        for cy, row in enumerate(rows):
            if prev is not None and row == prev[cy]:
                continue
            if cy > 0:
                parts.append(f"\x1b[{cy + 1};1H")
            for ch, fg, bg in row:
                if fg != cur_fg:
                    r, g, b = to_rgb(fg)
                    parts.append(f"\x1b[38;2;{r};{g};{b}m")
                    cur_fg = fg
                if bg != cur_bg:
                    r, g, b = to_rgb(bg)
                    parts.append(f"\x1b[48;2;{r};{g};{b}m")
                    cur_bg = bg
                if ch:
                    parts.append(ch)  # "" marks the trailing cell of a wide glyph
        parts.append("\x1b[0m")
        return "".join(parts)

    def to_plain(self) -> str:
        return "\n".join("".join(cell[0] for cell in row) for row in self.compose_rows())


def _sample_stops(stops: list[tuple[float, int]], t: float) -> int:
    if t <= stops[0][0]:
        return stops[0][1]
    for i in range(1, len(stops)):
        if t <= stops[i][0]:
            t0, c0 = stops[i - 1]
            t1, c1 = stops[i]
            k = 0.0 if t1 == t0 else (t - t0) / (t1 - t0)
            return lerp(c0, c1, k)
    return stops[-1][1]


# --------------------------------------------------------------------------
# Terminal I/O
# --------------------------------------------------------------------------
_ESC_MAP = {
    "\x1b[A": "up", "\x1b[B": "down", "\x1b[C": "right", "\x1b[D": "left",
    "\x1bOA": "up", "\x1bOB": "down", "\x1bOC": "right", "\x1bOD": "left",
    "\x1b[1;2A": "up", "\x1b[1;2B": "down", "\x1b[1;2C": "right", "\x1b[1;2D": "left",
    "\x1b[Z": "shift-tab",
}


class Terminal:
    def __init__(self, in_fd: int = 0, out_fd: int | None = None) -> None:
        self.in_fd = in_fd
        self.out = sys.stdout
        self._saved = None
        self._buf = ""
        self._prev = None
        self.active = False

    def size(self) -> tuple[int, int]:
        try:
            s = shutil.get_terminal_size(fallback=(120, 40))
            return s.columns, s.lines
        except Exception:
            return 120, 40

    def enter(self) -> None:
        if self.active:
            return
        try:
            self._saved = termios.tcgetattr(self.in_fd)
            tty.setraw(self.in_fd, termios.TCSANOW)
        except termios.error:
            self._saved = None
        # alternate screen, hide cursor, disable line wrap, clear
        self.out.write("\x1b[?1049h\x1b[?25l\x1b[?7l\x1b[0m\x1b[2J\x1b[H")
        self.out.flush()
        self.active = True

    def leave(self) -> None:
        if not self.active:
            return
        try:
            self.out.write("\x1b[0m\x1b[?7h\x1b[?25h\x1b[?1049l")
            self.out.flush()
        except Exception:
            pass
        if self._saved is not None:
            try:
                termios.tcsetattr(self.in_fd, termios.TCSADRAIN, self._saved)
            except termios.error:
                pass
        self.active = False

    def draw(self, frame: str | None, prev: list | None = None) -> None:
        if frame is None:
            return
        self.out.write("\x1b[?2026h" + frame + "\x1b[?2026l")
        self.out.flush()

    def invalidate(self) -> None:
        self._prev = None

    def poll_keys(self, timeout: float) -> list[str]:
        try:
            ready, _, _ = select.select([self.in_fd], [], [], max(0.0, timeout))
        except (OSError, ValueError):
            return []
        if not ready:
            return []
        try:
            data = os.read(self.in_fd, 4096)
        except OSError:
            return []
        if not data:
            return []
        self._buf += data.decode("utf-8", "ignore")
        keys: list[str] = []
        buf = self._buf
        i = 0
        n = len(buf)
        while i < n:
            ch = buf[i]
            if ch == "\x1b":
                # try to match an escape sequence (longest first)
                matched = None
                for seq in sorted(_ESC_MAP, key=len, reverse=True):
                    if buf.startswith(seq, i):
                        matched = seq
                        break
                if matched:
                    keys.append(_ESC_MAP[matched])
                    i += len(matched)
                    continue
                # CSI sequence we do not care about: consume it
                if i + 1 < n and buf[i + 1] in "[O":
                    j = i + 2
                    while j < n and not ("@" <= buf[j] <= "~"):
                        j += 1
                    if j < n:
                        i = j + 1
                        continue
                # lone ESC at the very end of buffer -> Esc key
                if i == n - 1:
                    keys.append("esc")
                    i += 1
                    continue
                keys.append("esc")
                i += 1
                continue
            if ch in "\r\n":
                keys.append("enter")
            elif ch == "\t":
                keys.append("tab")
            elif ch in ("\x7f", "\x08"):
                keys.append("backspace")
            elif ch == " ":
                keys.append("space")
            elif ch == "\x03":
                keys.append("ctrl-c")
            elif ch >= " ":
                keys.append(ch.lower())
            i += 1
        self._buf = ""
        return keys


def screen_to_ansi(screen: Screen, diff_prev=None) -> str:
    prev = diff_prev
    return screen.to_ansi(prev)


# WASD (and the same keys on a Russian keyboard layout) are aliases for the
# arrow keys; Z/X/B/P/… also work regardless of the active layout.
KEY_ALIASES = {
    "w": "up", "s": "down", "a": "left", "d": "right",
    "ц": "up", "ы": "down", "ф": "left", "в": "right",
    "я": "z", "ч": "x", "и": "b", "з": "p", "щ": "q",
    "с": "c", "ь": "m", "д": "l",
}


def normalize_keys(keys: list[str]) -> list[str]:
    return [KEY_ALIASES.get(k, k) for k in keys]
