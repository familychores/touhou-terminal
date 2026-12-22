"""Bullets and danmaku pattern helpers."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Iterable

from .core import add, hx, lerp, scale

TAU = math.tau

# name: (core, main, glow, alt)
PALETTES: dict[str, tuple[int, int, int, int]] = {
    "red": (0xFFFFFF, 0xFF3D5A, 0x8A1428, 0xFF9AA6),
    "crimson": (0xFFE8EC, 0xD91E48, 0x5A0A1E, 0xFF6B86),
    "pink": (0xFFFFFF, 0xFF6FC0, 0x7A1F5A, 0xFFB3DD),
    "purple": (0xFFFFFF, 0xB26BFF, 0x3A1A7A, 0xD9B8FF),
    "violet": (0xF4EEFF, 0x7A4FE0, 0x26135E, 0xB9A0FF),
    "blue": (0xFFFFFF, 0x4F9DFF, 0x123A7A, 0xA8D4FF),
    "ice": (0xFFFFFF, 0x7FE3FF, 0x1F4F7A, 0xD6F6FF),
    "cyan": (0xFFFFFF, 0x4FF0FF, 0x0F4F66, 0xBBFBFF),
    "green": (0xFFFFFF, 0x5CF08A, 0x0F5A3A, 0xB8FFD0),
    "lime": (0xF8FFD6, 0xC8F04A, 0x4A5A12, 0xEDFFA8),
    "yellow": (0xFFFFFF, 0xFFE14D, 0x7A5A10, 0xFFF4B8),
    "gold": (0xFFFFFF, 0xFFC24D, 0x7A4A10, 0xFFE0A8),
    "orange": (0xFFFFFF, 0xFF8A3D, 0x7A2E10, 0xFFC29A),
    "white": (0xFFFFFF, 0xE8E4FF, 0x6A6A9A, 0xF6F4FF),
    "scarlet": (0xFFFFFF, 0xFF4D5E, 0x7A0F22, 0xFFB3BD),
    "silver": (0xFFFFFF, 0xDCE8FF, 0x5A6A8A, 0xF0F6FF),
}

RAINBOW = ("scarlet", "gold", "lime", "cyan", "blue", "purple")

# kind -> collision radius
KIND_RADIUS = {
    "orb": 1.15,
    "big": 2.5,
    "rice": 1.05,
    "kunai": 1.05,
    "star": 1.3,
    "bubble": 2.6,
}


@dataclass
class Bullet:
    x: float
    y: float
    vx: float
    vy: float
    color: str = "red"
    kind: str = "orb"
    r: float = 1.15
    age: float = 0.0
    grazed: bool = False
    accel: float = 0.0
    ang_vel: float = 0.0
    gravity: float = 0.0
    hold: float = 0.0
    drag: float = 0.0
    release_accel: float = 0.0
    cycle: tuple[str, ...] | None = None
    cycle_speed: float = 2.0
    cycle_offset: float = 0.0
    spin: float = 0.0
    gentle: bool = False  # bullets that do not hurt the player (decorative)
    speed_min: float = 0.0
    speed_max: float = 999.0

    def palette(self) -> tuple[int, int, int, int]:
        if self.cycle:
            idx = int(self.age * self.cycle_speed + self.cycle_offset) % len(self.cycle)
            return PALETTES[self.cycle[idx]]
        return PALETTES[self.color]

    def update(self, dt: float) -> None:
        self.age += dt
        if self.hold > 0:
            self.hold -= dt
            if self.drag > 0:
                k = max(0.0, 1.0 - self.drag * dt)
                self.vx *= k
                self.vy *= k
            if self.hold - dt <= 0 and self.release_accel:
                sp = math.hypot(self.vx, self.vy)
                if sp < 1e-6:
                    self.vx, self.vy = 0.0, self.release_accel * 0.5
                    self.release_accel = 0.0
        else:
            if self.ang_vel or self.spin:
                a = (self.ang_vel + self.spin) * dt
                ca, sa = math.cos(a), math.sin(a)
                self.vx, self.vy = self.vx * ca - self.vy * sa, self.vx * sa + self.vy * ca
            if self.accel or self.release_accel:
                sp = math.hypot(self.vx, self.vy)
                acc = self.accel + self.release_accel
                old = sp
                sp = min(self.speed_max, max(self.speed_min, sp + acc * dt))
                if self.release_accel and sp <= self.speed_min:
                    sp = self.speed_min
                if old > 1e-6:
                    k = sp / old
                    self.vx *= k
                    self.vy *= k
                elif self.release_accel:
                    self.vx, self.vy = 0.0, self.release_accel
            if self.gravity:
                self.vy += self.gravity * dt
        self.x += self.vx * dt
        self.y += self.vy * dt


# --------------------------------------------------------------------------
# Drawing
# --------------------------------------------------------------------------
def draw_bullet(scr, b: Bullet, ox: int = 0, oy: int = 0) -> None:
    x, y = b.x + ox, b.y + oy
    core, main, glow, alt = b.palette()
    kind = b.kind
    ix, iy = int(round(x)), int(round(y))

    if kind == "orb":
        # soft halo
        for dx, dy in ((2, 0), (-2, 0), (0, 2), (0, -2)):
            scr.add(ix + dx, iy + dy, glow, 0.55)
        for dx, dy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
            scr.add(ix + dx, iy + dy, main, 0.32)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            scr.set(ix + dx, iy + dy, lerp(main, alt, 0.35))
        scr.set(ix, iy, lerp(core, main, 0.2))
    elif kind == "big":
        R = 3
        for yy in range(-R - 1, R + 2):
            for xx in range(-R - 1, R + 2):
                d = math.hypot(xx, yy)
                if d <= 1.35:
                    scr.set(ix + xx, iy + yy, lerp(core, main, 0.05))
                elif d <= 2.35:
                    scr.set(ix + xx, iy + yy, lerp(main, alt, 0.2))
                elif d <= 3.1:
                    scr.blend(ix + xx, iy + yy, main, 0.85)
                elif d <= 4.3:
                    scr.add(ix + xx, iy + yy, glow, 0.55)
        # white specular pixel
        scr.set(ix - 1, iy - 1, core)
    elif kind == "bubble":
        R = 3.2
        for yy in range(-4, 5):
            for xx in range(-4, 5):
                d = math.hypot(xx, yy)
                if 2.0 <= d <= 3.1:
                    c = lerp(main, core, max(0.0, 1.0 - math.hypot(xx + 1, yy + 1) / 4.0))
                    scr.set(ix + xx, iy + yy, c)
                elif d < 2.0 and d > 1.0:
                    scr.blend(ix + xx, iy + yy, glow, 0.5)
                elif d <= 1.0:
                    scr.add(ix + xx, iy + yy, glow, 0.8)
                elif d <= 4.2:
                    scr.add(ix + xx, iy + yy, glow, 0.35)
        scr.set(ix - 1, iy - 2, core)
    elif kind in ("rice", "kunai"):
        sp = math.hypot(b.vx, b.vy)
        if sp > 1e-6:
            ux, uy = b.vx / sp, b.vy / sp
        else:
            ux, uy = 0.0, 1.0
        length = 2.0 if kind == "rice" else 3.0
        # glow pass
        for s in (-length * 0.7, 0.0, length * 0.7):
            scr.add(int(round(x + ux * s + 1)), int(round(y + uy * s)), glow, 0.45)
            scr.add(int(round(x + ux * s - 1)), int(round(y + uy * s)), glow, 0.45)
            scr.add(int(round(x + ux * s)), int(round(y + uy * s + 1)), glow, 0.45)
            scr.add(int(round(x + ux * s)), int(round(y + uy * s - 1)), glow, 0.45)
        steps = 5
        for i in range(-2, 3):
            s = i * (length / 2.0)
            px, py = int(round(x + ux * s)), int(round(y + uy * s))
            if i == 0:
                scr.set(px, py, lerp(core, main, 0.1))
            elif abs(i) == 1:
                scr.set(px, py, lerp(main, alt, 0.15))
            else:
                scr.set(px, py, scale(main, 0.8))
            # widen the body perpendicular to travel
            nx, ny = -uy, ux
            if i in (-1, 0, 1):
                px2, py2 = int(round(x + ux * s + nx * 0.85)), int(round(y + uy * s + ny * 0.85))
                scr.set(px2, py2, main if i else alt)
                px3, py3 = int(round(x + ux * s - nx * 0.85)), int(round(y + uy * s - ny * 0.85))
                scr.set(px3, py3, main if i else alt)
    elif kind == "star":
        # four-point star
        for dx, dy, k in ((2, 0, 0.65), (-2, 0, 0.65), (0, 2, 0.65), (0, -2, 0.65)):
            scr.add(ix + dx, iy + dy, main, 0.55)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            scr.set(ix + dx, iy + dy, lerp(main, alt, 0.4))
        for dx, dy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
            scr.add(ix + dx, iy + dy, glow, 0.55)
        scr.set(ix, iy, core)
        # twinkle
        if int(b.age * 10) % 4 == 0:
            scr.add(ix + 2, iy, main, 0.6)
            scr.add(ix - 2, iy, main, 0.6)
            scr.add(ix, iy + 2, main, 0.6)
            scr.add(ix, iy - 2, main, 0.6)
    else:
        scr.set(ix, iy, main)


# --------------------------------------------------------------------------
# Spawning helpers (angles in radians, 0 = right, pi/2 = down)
# --------------------------------------------------------------------------
def aim_angle(x0: float, y0: float, x1: float, y1: float) -> float:
    return math.atan2(y1 - y0, x1 - x0)


def spawn_bullet(
    game,
    x: float,
    y: float,
    angle: float,
    speed: float,
    color: str = "red",
    kind: str = "orb",
    *,
    r: float | None = None,
    accel: float = 0.0,
    ang_vel: float = 0.0,
    gravity: float = 0.0,
    hold: float = 0.0,
    drag: float = 0.0,
    release_accel: float = 0.0,
    cycle: tuple[str, ...] | None = None,
    cycle_speed: float = 2.0,
    cycle_offset: float = 0.0,
    gentle: bool = False,
    speed_min: float = 0.0,
    speed_max: float = 999.0,
) -> Bullet | None:
    if len(game.bullets) >= game.max_bullets:
        return None
    b = Bullet(
        x=x, y=y,
        vx=math.cos(angle) * speed, vy=math.sin(angle) * speed,
        color=color, kind=kind,
        r=KIND_RADIUS.get(kind, 1.15) if r is None else r,
        accel=accel, ang_vel=ang_vel, gravity=gravity, hold=hold, drag=drag,
        release_accel=release_accel, cycle=cycle, cycle_speed=cycle_speed,
        cycle_offset=cycle_offset, gentle=gentle, speed_min=speed_min, speed_max=speed_max,
    )
    game.bullets.append(b)
    return b


def ring(
    game, x: float, y: float, n: int, speed: float, color: str, kind: str = "orb",
    offset: float = 0.0, **kw,
) -> None:
    for i in range(n):
        a = offset + TAU * i / n
        spawn_bullet(game, x, y, a, speed, color, kind, **kw)


def fan(
    game, x: float, y: float, center: float, count: int, spread: float, speed: float,
    color: str, kind: str = "orb", **kw,
) -> None:
    if count <= 1:
        spawn_bullet(game, x, y, center, speed, color, kind, **kw)
        return
    for i in range(count):
        a = center - spread / 2 + spread * i / (count - 1)
        spawn_bullet(game, x, y, a, speed, color, kind, **kw)


def aimed(
    game, x: float, y: float, tx: float, ty: float, count: int, spread: float, speed: float,
    color: str, kind: str = "orb", **kw,
) -> None:
    c = aim_angle(x, y, tx, ty)
    fan(game, x, y, c, count, spread, speed, color, kind, **kw)


def arc_line(
    game, x0: float, y0: float, x1: float, y1: float, n: int, speed: float, color: str,
    kind: str = "orb", angle: float | None = None, **kw,
) -> None:
    """Spawn n bullets evenly spaced on a segment; all travel at ``angle``."""
    if angle is None:
        angle = math.pi / 2
    for i in range(n):
        t = i / max(1, n - 1)
        spawn_bullet(game, x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, angle, speed, color, kind, **kw)
