"""Animated pixel-art backgrounds: gradients, moons, clouds and drifting particles."""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from .core import add, hx, lerp, scale


@dataclass
class Theme:
    key: str
    sky: list[tuple[float, int]]
    moon_color: int
    moon_halo: int
    moon_x: float = 0.5
    moon_y: float = 0.24
    moon_r: float = 0.15
    accent: int = 0x66E0FF
    accent2: int = 0xB08CFF
    cloud_color: int = 0x9FD8FF
    cloud_alpha: float = 0.05
    particle_kinds: list[str] = field(default_factory=lambda: ["snow"])
    particle_colors: list[int] = field(default_factory=lambda: [0xFFFFFF, 0xBFE9FF])
    particle_count: int = 42
    craters: bool = True
    vignette: float = 0.45
    panel: int = 0x0D0B1F


ICE_THEME = Theme(
    key="ice",
    sky=[(0.0, hx("#030A1C")), (0.42, hx("#0A2450")), (0.78, hx("#1A4F86")), (1.0, hx("#2E79A8"))],
    moon_color=hx("#DDF4FF"),
    moon_halo=hx("#4FA8FF"),
    moon_x=0.68,
    moon_y=0.2,
    moon_r=0.15,
    accent=hx("#7FE3FF"),
    accent2=hx("#B7F4FF"),
    cloud_color=hx("#9FD8FF"),
    cloud_alpha=0.055,
    particle_kinds=["snow", "star"],
    particle_colors=[hx("#FFFFFF"), hx("#BFE9FF"), hx("#7FD0FF")],
    particle_count=46,
)

GARDEN_THEME = Theme(
    key="garden",
    sky=[(0.0, hx("#07131F")), (0.38, hx("#10343C")), (0.72, hx("#2A5A4A")), (1.0, hx("#6B6A34"))],
    moon_color=hx("#FFE9A8"),
    moon_halo=hx("#FFB84D"),
    moon_x=0.26,
    moon_y=0.19,
    moon_r=0.14,
    accent=hx("#FFD166"),
    accent2=hx("#6BF0A0"),
    cloud_color=hx("#FFE2A8"),
    cloud_alpha=0.06,
    particle_kinds=["firefly", "petal", "star"],
    particle_colors=[hx("#FFE066"), hx("#FF9BC8"), hx("#FFC2DC"), hx("#B6FF8C")],
    particle_count=40,
    craters=False,
)

SCARLET_THEME = Theme(
    key="scarlet",
    sky=[(0.0, hx("#0D020B")), (0.4, hx("#2E0718")), (0.74, hx("#6A102A")), (1.0, hx("#A11C33"))],
    moon_color=hx("#FF5C6C"),
    moon_halo=hx("#FF2040"),
    moon_x=0.5,
    moon_y=0.24,
    moon_r=0.2,
    accent=hx("#FF5566"),
    accent2=hx("#FFB3BD"),
    cloud_color=hx("#FF6070"),
    cloud_alpha=0.055,
    particle_kinds=["ember", "petal", "star"],
    particle_colors=[hx("#FF7A3D"), hx("#FF3D5A"), hx("#FFD166"), hx("#FF9BB0")],
    particle_count=44,
)

VOILE_THEME = Theme(
    key="voile",
    sky=[(0.0, hx("#080314")), (0.4, hx("#1B0B3A")), (0.74, hx("#3A1A72")), (1.0, hx("#6B2FA0"))],
    moon_color=hx("#F0E4FF"),
    moon_halo=hx("#A66BFF"),
    moon_x=0.34,
    moon_y=0.2,
    moon_r=0.15,
    accent=hx("#B08CFF"),
    accent2=hx("#FFB86B"),
    cloud_color=hx("#B48CFF"),
    cloud_alpha=0.05,
    particle_kinds=["star", "firefly", "petal"],
    particle_colors=[hx("#D6C2FF"), hx("#FFD166"), hx("#FF9BD0"), hx("#8FE8FF")],
    particle_count=46,
    craters=False,
)

CLOCK_THEME = Theme(
    key="clock",
    sky=[(0.0, hx("#030A18")), (0.4, hx("#0C2440")), (0.74, hx("#1E4A6A")), (1.0, hx("#5A8FB0"))],
    moon_color=hx("#F2F8FF"),
    moon_halo=hx("#8FD0FF"),
    moon_x=0.62,
    moon_y=0.2,
    moon_r=0.17,
    accent=hx("#9FD8FF"),
    accent2=hx("#D6E4FF"),
    cloud_color=hx("#A8D8FF"),
    cloud_alpha=0.05,
    particle_kinds=["snow", "star"],
    particle_colors=[hx("#FFFFFF"), hx("#CFE6FF"), hx("#9FD8FF")],
    particle_count=40,
    craters=False,
)

EXTRA_THEME = Theme(
    key="extra",
    sky=[(0.0, hx("#0A0206")), (0.4, hx("#28040E")), (0.72, hx("#5A0A1E")), (1.0, hx("#8A1226"))],
    moon_color=hx("#FFE0E4"),
    moon_halo=hx("#FF2040"),
    moon_x=0.5,
    moon_y=0.22,
    moon_r=0.21,
    accent=hx("#FF3D5A"),
    accent2=hx("#FFD166"),
    cloud_color=hx("#FF4D6D"),
    cloud_alpha=0.05,
    particle_kinds=["ember", "petal", "star"],
    particle_colors=[hx("#FF4D5E"), hx("#FFD166"), hx("#9BE8FF"), hx("#FF9BD0")],
    particle_count=50,
    craters=True,
    vignette=0.5,
)

TITLE_THEME = Theme(
    key="title",
    sky=[(0.0, hx("#05030F")), (0.45, hx("#150A2E")), (0.78, hx("#3A1240")), (1.0, hx("#701C3C"))],
    moon_color=hx("#FFE9F0"),
    moon_halo=hx("#FF4D7A"),
    moon_x=0.5,
    moon_y=0.24,
    moon_r=0.19,
    accent=hx("#FF6B86"),
    accent2=hx("#FFD166"),
    cloud_color=hx("#FF7BA8"),
    cloud_alpha=0.055,
    particle_kinds=["petal", "star", "ember"],
    particle_colors=[hx("#FF9BC8"), hx("#FFE066"), hx("#FF7A3D"), hx("#FFFFFF")],
    particle_count=56,
    craters=True,
    vignette=0.55,
)

THEMES = {
    "ice": ICE_THEME, "garden": GARDEN_THEME, "scarlet": SCARLET_THEME,
    "voile": VOILE_THEME, "clock": CLOCK_THEME, "extra": EXTRA_THEME,
    "title": TITLE_THEME,
}


class Background:
    """Animated background painted into a Screen-sized pixel canvas."""

    def __init__(self, w: int, h: int, theme: Theme, seed: int = 7) -> None:
        self.w, self.h = w, h
        self.theme = theme
        self.t = 0.0
        self.rng = random.Random(seed)
        self._build()

    def _build(self) -> None:
        w, h, rng, theme = self.w, self.h, self.rng, self.theme
        self.stars = []
        for _ in range(max(24, w * h // 130)):
            self.stars.append(
                {
                    "x": rng.uniform(0, w),
                    "y": rng.uniform(0, h * 0.86),
                    "b": rng.uniform(0.25, 0.9),
                    "ph": rng.uniform(0, math.tau),
                    "sp": rng.uniform(0.6, 2.2),
                    "big": rng.random() < 0.12,
                    "vy": rng.uniform(0.6, 2.2),
                }
            )
        n = theme.particle_count
        self.parts = []
        kinds = theme.particle_kinds
        for i in range(n):
            kind = kinds[i % len(kinds)]
            self.parts.append(self._new_particle(kind, initial=True))
        self.clouds = []
        for _ in range(4):
            self.clouds.append(
                {
                    "y": rng.uniform(h * 0.12, h * 0.8),
                    "amp": rng.uniform(0.6, 2.2),
                    "freq": rng.uniform(0.05, 0.13),
                    "phase": rng.uniform(0, math.tau),
                    "speed": rng.uniform(1.5, 5.0),
                    "thick": rng.uniform(1.5, 4.0),
                }
            )
        self.moon_r = max(5.0, min(w, h) * theme.moon_r)
        self.moon_x = w * theme.moon_x
        self.moon_y = h * theme.moon_y
        self.craters = []
        for _ in range(5):
            ang = rng.uniform(0, math.tau)
            rad = rng.uniform(0.15, 0.62) * self.moon_r
            self.craters.append(
                (self.moon_x + math.cos(ang) * rad, self.moon_y + math.sin(ang) * rad,
                 rng.uniform(0.12, 0.26) * self.moon_r)
            )
        # precompute gradient rows
        self._sky_rows = [self._sample_sky(y / max(1, h - 1)) for y in range(h)]

    def _new_particle(self, kind: str, initial: bool = False) -> dict:
        w, h, rng = self.w, self.h, self.rng
        col = rng.choice(self.theme.particle_colors)
        if kind == "snow":
            return {
                "kind": kind, "x": rng.uniform(0, w), "y": rng.uniform(0, h) if initial else rng.uniform(-6, -1),
                "vx": rng.uniform(-4.0, -1.0), "vy": rng.uniform(5.0, 14.0), "size": rng.choice((1, 1, 2)),
                "ph": rng.uniform(0, math.tau), "col": col, "a": rng.uniform(0.45, 0.95),
            }
        if kind == "ember":
            return {
                "kind": kind, "x": rng.uniform(0, w), "y": rng.uniform(0, h) if initial else rng.uniform(h + 1, h + 8),
                "vx": rng.uniform(-3.0, 3.0), "vy": rng.uniform(-11.0, -4.0), "size": rng.choice((1, 1, 2)),
                "ph": rng.uniform(0, math.tau), "col": col, "a": rng.uniform(0.45, 0.95),
            }
        if kind == "petal":
            return {
                "kind": kind, "x": rng.uniform(0, w), "y": rng.uniform(0, h) if initial else rng.uniform(-1, 0),
                "vx": rng.uniform(2.0, 7.0), "vy": rng.uniform(4.0, 9.0), "size": 1,
                "ph": rng.uniform(0, math.tau), "col": col, "a": rng.uniform(0.5, 0.9),
            }
        if kind == "firefly":
            return {
                "kind": kind, "x": rng.uniform(0, w), "y": rng.uniform(0, h) if initial else rng.uniform(0, h),
                "vx": rng.uniform(-2.5, 2.5), "vy": rng.uniform(-2.0, 2.0), "size": 1,
                "ph": rng.uniform(0, math.tau), "col": col, "a": rng.uniform(0.5, 1.0),
            }
        # star background particle: mere twinkle (not drifting)
        return {
            "kind": "star", "x": rng.uniform(0, w), "y": rng.uniform(0, h), "vx": 0.0, "vy": 0.0,
            "size": 1, "ph": rng.uniform(0, math.tau), "col": col, "a": rng.uniform(0.25, 0.7),
        }

    def _sample_sky(self, t: float) -> int:
        stops = self.theme.sky
        if t <= stops[0][0]:
            return stops[0][1]
        for i in range(1, len(stops)):
            if t <= stops[i][0]:
                t0, c0 = stops[i - 1]
                t1, c1 = stops[i]
                return lerp(c0, c1, (t - t0) / max(1e-6, t1 - t0))
        return stops[-1][1]

    def update(self, dt: float) -> None:
        self.t += dt
        w, h = self.w, self.h
        for s in self.stars:
            s["y"] = (s["y"] + s["vy"] * dt * 0.35) % (h * 0.9)
        for i, p in enumerate(self.parts):
            if p["kind"] == "firefly":
                p["x"] += (p["vx"] + math.sin(self.t * 0.8 + p["ph"]) * 3.0) * dt
                p["y"] += (p["vy"] + math.cos(self.t * 0.6 + p["ph"]) * 2.0) * dt
            else:
                sway = 0.0
                if p["kind"] == "snow":
                    sway = math.sin(self.t * 1.3 + p["ph"]) * 6.0
                elif p["kind"] == "petal":
                    sway = math.sin(self.t * 2.0 + p["ph"]) * 9.0
                elif p["kind"] == "ember":
                    sway = math.sin(self.t * 3.0 + p["ph"]) * 5.0
                p["x"] += (p["vx"] + sway) * dt
                p["y"] += p["vy"] * dt
            if p["kind"] == "snow" and p["y"] > h + 2:
                p.update(self._new_particle("snow"))
            elif p["kind"] == "ember" and p["y"] < -2:
                p.update(self._new_particle("ember"))
            elif p["kind"] == "petal" and (p["y"] > h + 2 or p["x"] > w + 2):
                p.update(self._new_particle("petal"))
            elif p["kind"] == "firefly":
                if not (-4 < p["x"] < w + 4 and -4 < p["y"] < h + 4):
                    p.update(self._new_particle("firefly"))
                    p["x"] = self.rng.uniform(0, w)
                    p["y"] = self.rng.uniform(0, h)
        for c in self.clouds:
            c["y"] += c["speed"] * dt
            if c["y"] > h + 6:
                c["y"] = -6

    def draw(self, scr, offset_x: int = 0, offset_y: int = 0) -> None:
        """Paint the background.  ``offset_x`` in pixels; ``offset_y`` in chars."""
        theme = self.theme
        w, h = self.w, self.h
        ox, oy = offset_x, offset_y * 2
        t = self.t
        # sky gradient
        for y in range(h):
            sy = y + oy
            if 0 <= sy < scr.h:
                row = scr.px[sy]
                c = self._sky_rows[y]
                x0 = max(0, ox)
                x1 = min(scr.w, ox + w)
                if x0 < x1:
                    # subtle horizontal lightening towards the moon seam
                    row[x0:x1] = [c] * (x1 - x0)

        # distant stars (pixel twinkle)
        for s in self.stars:
            tw = 0.55 + 0.45 * math.sin(t * s["sp"] + s["ph"])
            col = scale(lerp(0x6A7FB8, 0xFFFFFF, s["b"]), tw * s["b"] + 0.15)
            x, y = int(s["x"]) + ox, int(s["y"]) + oy
            scr.add(x, y, col, 0.85)
            if s["big"] and tw > 0.72:
                scr.add(x - 1, y, col, 0.35)
                scr.add(x + 1, y, col, 0.35)
                scr.add(x, y - 1, col, 0.35)
                scr.add(x, y + 1, col, 0.35)

        # moon with layered halo (clipped to this background's rectangle)
        mx, my, mr = self.moon_x + ox, self.moon_y + oy, self.moon_r
        halo_r = mr * 2.7
        clip_x0, clip_x1 = max(0, ox), min(scr.w, ox + w)
        clip_y0, clip_y1 = max(0, oy), min(scr.h, oy + h)
        for yy in range(int(my - halo_r), int(my + halo_r) + 1):
            if not (clip_y0 <= yy < clip_y1):
                continue
            dy = yy - my
            for xx in range(int(mx - halo_r), int(mx + halo_r) + 1):
                if not (clip_x0 <= xx < clip_x1):
                    continue
                d = math.hypot(xx - mx, dy)
                if d <= mr:
                    # body: lighter on top-left
                    k = max(0.0, 1.0 - math.hypot(xx - (mx - mr * 0.25), yy - (my - mr * 0.25)) / (mr * 1.7))
                    col = lerp(theme.moon_color, 0xFFFFFF, k * 0.35)
                    scr.px[yy][xx] = col
                elif d <= halo_r:
                    k = 1.0 - (d - mr) / (halo_r - mr)
                    scr.px[yy][xx] = add(scr.px[yy][xx], scale(theme.moon_halo, k * k * 0.55))
        if theme.craters:
            for cx, cy, cr in self.craters:
                cx2, cy2 = cx + ox, cy + oy
                for yy in range(int(cy2 - cr), int(cy2 + cr) + 1):
                    for xx in range(int(cx2 - cr), int(cx2 + cr) + 1):
                        if (xx - cx2) ** 2 + (yy - cy2) ** 2 <= cr * cr:
                            if 0 <= xx < scr.w and 0 <= yy < scr.h:
                                scr.px[yy][xx] = lerp(scr.px[yy][xx], scale(theme.moon_color, 0.82), 0.7)

        # soft scrolling cloud bands
        for c in self.clouds:
            cy0 = c["y"] + oy
            for yy in range(int(cy0 - c["thick"] * 2), int(cy0 + c["thick"] * 2) + 1):
                if not (0 <= yy < scr.h):
                    continue
                dy = (yy - cy0) / c["thick"]
                k = max(0.0, 1.0 - dy * dy)
                if k <= 0:
                    continue
                row = scr.px[yy]
                x_start = max(0, ox)
                x_end = min(scr.w, ox + w)
                for xx in range(x_start, x_end):
                    lx = xx - ox
                    wave = 0.55 + 0.45 * math.sin(lx * c["freq"] + c["phase"] + t * 0.25)
                    a = theme.cloud_alpha * k * wave
                    if a > 0.004:
                        row[xx] = add(row[xx], scale(theme.cloud_color, a))

        # background particles
        clip = (clip_x0, clip_x1, clip_y0, clip_y1)
        for p in self.parts:
            self._draw_particle(scr, p, ox, oy, clip)

        # vignette (darken extreme edges)
        v = theme.vignette
        if v > 0:
            margin_x = max(3, w // 9)
            margin_y = max(3, h // 8)
            for yy in range(h):
                sy = yy + oy
                if not (0 <= sy < scr.h):
                    continue
                row = scr.px[sy]
                for xx in range(w):
                    sx = xx + ox
                    if not (0 <= sx < scr.w):
                        continue
                    d = 0.0
                    if xx < margin_x:
                        d = max(d, 1.0 - xx / margin_x)
                    elif xx > w - 1 - margin_x:
                        d = max(d, 1.0 - (w - 1 - xx) / margin_x)
                    if yy < margin_y:
                        d = max(d, (1.0 - yy / margin_y) * 0.7)
                    elif yy > h - 1 - margin_y:
                        d = max(d, (1.0 - (h - 1 - yy) / margin_y) * 0.7)
                    if d > 0:
                        row[sx] = scale(row[sx], 1.0 - v * d * d)

    def _draw_particle(self, scr, p: dict, ox: int, oy: int, clip: tuple[int, int, int, int] | None = None) -> None:
        x, y = int(p["x"]) + ox, int(p["y"]) + oy
        if clip is not None and not (clip[0] + 2 <= x < clip[1] - 2 and clip[2] + 2 <= y < clip[3] - 2):
            return
        col, a, t, ph = p["col"], p["a"], self.t, p["ph"]
        kind = p["kind"]
        if kind == "firefly":
            pulse = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(t * 2.4 + ph))
            aa = a * pulse
            scr.add(x, y, col, aa)
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                scr.add(x + dx, y + dy, col, aa * 0.35)
            if pulse > 0.8:
                for dx, dy in ((2, 0), (-2, 0), (0, 2), (0, -2)):
                    scr.add(x + dx, y + dy, col, aa * 0.15)
        elif kind == "star":
            pulse = 0.5 + 0.5 * math.sin(t * 1.7 + ph)
            scr.add(x, y, col, a * (0.25 + 0.75 * pulse))
            if pulse > 0.8:
                scr.add(x + 1, y, col, a * 0.3)
                scr.add(x, y + 1, col, a * 0.3)
        elif kind == "snow":
            scr.add(x, y, col, a)
            if p["size"] == 2:
                scr.add(x + 1, y, col, a * 0.6)
                scr.add(x, y + 1, col, a * 0.4)
        elif kind == "ember":
            scr.add(x, y, col, a)
            scr.add(x, y - 1, col, a * 0.55)
            if p["size"] == 2:
                scr.add(x + 1, y, col, a * 0.45)
                scr.add(x - 1, y, col, a * 0.35)
        elif kind == "petal":
            scr.add(x, y, col, a)
            scr.add(x + 1, y, col, a * 0.5)
            scr.add(x, y + 1, col, a * 0.4)
