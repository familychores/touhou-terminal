"""Stage definitions: enemy waves, mid-bosses, bosses and their spell cards."""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Callable

from .patterns import RAINBOW, TAU, aim_angle, aimed, fan, ring, spawn_bullet
from .core import hx

Point = tuple[float, float]


# --------------------------------------------------------------------------
# Data structures
# --------------------------------------------------------------------------
@dataclass
class BossPhase:
    name: str
    hp: float
    time_limit: float
    pattern: Callable
    spell: bool = True
    bonus: int = 10000
    waypoints: list[Point] | None = None


@dataclass
class BossSpec:
    name: str
    title: str
    sprite: str
    color: str
    line: str
    phases: list[BossPhase]
    clear_line: str = ""
    entrance_time: float = 1.8
    drop_count: int = 14


@dataclass
class Stage:
    id: int
    key: str
    title: str
    subtitle: str
    theme: str
    boss_name: str
    boss_title: str
    boss_sprite: str
    boss_color: str
    build: Callable[[], tuple[list[tuple[float, Callable]], BossSpec]]
    boss_line: str
    quote: str = ""


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------
def tick(d: dict, key: str, interval: float, dt: float, first: float | None = None) -> bool:
    """Simple repeating timer stored in dict ``d``.  Returns True when it fires."""
    t = d.get(key, 0.0 if first is None else interval - first) + dt
    if t >= interval:
        d[key] = t - interval if t - interval < interval else 0.0
        return True
    d[key] = t
    return False


def ring_gap(
    game, x: float, y: float, n: int, speed: float, color: str, kind: str = "orb",
    aim: float | None = None, gap: float = 0.4, offset: float = 0.0, **kw,
) -> None:
    """A ring with an angular gap (usually pointed towards the player)."""
    for i in range(n):
        a = offset + TAU * i / n
        if aim is not None and abs((a - aim + math.pi) % TAU - math.pi) < gap / 2:
            continue
        spawn_bullet(game, x, y, a, speed, color, kind, **kw)


# -- paths -------------------------------------------------------------------
def hover_path(x0, y0, tx, ty, t_in, hold, evx, evy, wiggle=0.0, wig_freq=1.7):
    def path(game, e, dt):
        e.pt += dt
        if e.phase == "in":
            k = min(1.0, e.pt / max(1e-4, t_in))
            k = k * k * (3 - 2 * k)
            e.x = x0 + (tx - x0) * k
            e.y = y0 + (ty - y0) * k
            if e.pt >= t_in:
                e.phase = "hold"
                e.pt = 0.0
        elif e.phase == "hold":
            e.x = tx + math.sin((e.age + e.seed) * wig_freq) * wiggle
            if e.pt >= hold:
                e.phase = "out"
                e.pt = 0.0
        else:
            e.x += evx * dt
            e.y += evy * dt
            if e.y > game.H + 10 or e.x < -12 or e.x > game.W + 12 or e.y < -16:
                e.leaving = True
    return path


def sweep_path(x0, y0, vx, vy, wob_amp=0.0, wob_freq=2.0, phase=0.0):
    def path(game, e, dt):
        e.pt += dt
        e.x = x0 + vx * e.pt
        e.y = y0 + vy * e.pt + math.sin(e.pt * wob_freq + phase) * wob_amp
        if e.x < -12 or e.x > game.W + 12 or e.y < -14 or e.y > game.H + 12:
            e.leaving = True
    return path


def hover_sway_path(tx, ty, t_in, stay, sway, freq, exit_vy):
    """Mid-boss path: fly in, hover while swaying horizontally, leave upward/downward."""
    def path(game, e, dt):
        e.pt += dt
        if e.phase == "in":
            k = min(1.0, e.pt / max(1e-4, t_in))
            k = k * k * (3 - 2 * k)
            e.y = -5 + (ty + 5) * k
            e.x = tx
            if e.pt >= t_in:
                e.phase = "hold"
                e.pt = 0.0
        elif e.phase == "hold":
            e.x = tx + math.sin(e.pt * freq) * sway
            e.y = ty + math.sin(e.pt * freq * 0.7) * 2.5
            if e.pt >= stay:
                e.phase = "out"
                e.pt = 0.0
        else:
            e.y += exit_vy * dt
            e.x += math.sin(e.pt * 2.0) * 8 * dt
            if e.y < -16 or e.y > game.H + 14:
                e.leaving = True
    return path


# -- shoot functions for regular enemies --------------------------------------
def shoot_aimed(interval: float, speed: float, color: str, kind: str = "orb", count: int = 1,
                spread: float = 0.3, delay: float = 0.6, alternate: int = 0):
    def shoot(game, e, dt):
        if tick(e.st, "t", interval, dt, first=delay):
            p = game.player
            if alternate:
                e.st["n"] = e.st.get("n", 0) + 1
                c = aim_angle(e.x, e.y, p.x, p.y) + (0.22 if e.st["n"] % 2 else -0.22)
                fan(game, e.x, e.y, c, count, spread, speed, color, kind)
            else:
                aimed(game, e.x, e.y, p.x, p.y, count, spread, speed, color, kind)
    return shoot


def shoot_ring(interval: float, n: int, speed: float, color: str, kind: str = "orb",
               delay: float = 0.8, spin: float = 0.24, spread_alt: int = 0):
    def shoot(game, e, dt):
        if tick(e.st, "t", interval, dt, first=delay):
            k = e.st.get("k", 0)
            e.st["k"] = k + 1
            ring(game, e.x, e.y, n, speed, color, kind, offset=k * spin)
            if spread_alt:
                aimed(game, e.x, e.y, game.player.x, game.player.y, spread_alt, 0.42, speed * 0.9, color, kind)
    return shoot


def shoot_combo(aim=None, ring_=None):
    """Combine two shoot behaviours."""
    def shoot(game, e, dt):
        if aim:
            aim(game, e, dt)
        if ring_:
            ring_(game, e, dt)
    return shoot


def shoot_sweep_fan(interval: float, speed: float, color: str, kind: str = "orb",
                    count: int = 3, spread: float = 0.5, delay: float = 0.3):
    def shoot(game, e, dt):
        if tick(e.st, "t", interval, dt, first=delay):
            c = (math.pi / 2) + math.sin(e.age * 1.6 + e.seed) * 0.5
            fan(game, e.x, e.y, c, count, spread, speed, color, kind)
    return shoot


# -- event builders -----------------------------------------------------------
def add_hover(events, t, sprite, x0, y0, tx, ty, t_in, hold, evx, evy, shoot=None,
              hp=8, score=500, drops=(), wiggle=0.0, wig_freq=1.7, r=3.0):
    def action(game):
        W, H = game.W, game.H
        sx0, sy0 = x0 * W, y0 * H
        stx, sty = tx * W, ty * H
        path = hover_path(sx0, sy0, stx, sty, t_in, hold, evx * W, evy * H, wiggle * W, wig_freq)
        game.spawn_fairy(sprite, sx0, sy0, hp, path, shoot, score, drops, r=r)
    events.append((t, action))


def add_sweep(events, t, sprite, direction, yfrac, duration, wob_amp=0.0, wob_freq=2.0,
              shoot=None, hp=8, score=600, drops=(), x_start=None, y_slope=0.0):
    def action(game):
        W, H = game.W, game.H
        sx = -6.0 if direction > 0 else W + 6.0
        if x_start is not None:
            sx = x_start * W
        y0 = yfrac * H
        vx = direction * (W + 14.0) / duration
        vy = y_slope * H / duration
        path = sweep_path(sx, y0, vx, vy, wob_amp * W, wob_freq, game.rng.uniform(0, TAU))
        game.spawn_fairy(sprite, sx, y0, hp, path, shoot, score, drops)
    events.append((t, action))


def add_midboss(events, t, sprite, name, hp, tx, ty, t_in, stay, sway, freq, exit_vy,
                shoot, score=5000, drops=("power", "power", "power", "point", "point"),
                r=4.0):
    def action(game):
        W, H = game.W, game.H
        path = hover_sway_path(tx * W, ty * H, t_in, stay, sway * W, freq, exit_vy * H)
        game.spawn_midboss(sprite, name, hp, path, shoot, score, drops, r=r)
    events.append((t, action))


# ==========================================================================
# STAGE 1 — Ice Mist / Cirno
# ==========================================================================
def build_stage_1():
    events: list[tuple[float, Callable]] = []
    ice = shoot_aimed(1.35, 32, "ice", count=1, delay=0.7)
    blue = shoot_aimed(1.25, 30, "blue", count=3, spread=0.42, delay=0.6)
    cyan = shoot_aimed(1.15, 34, "cyan", kind="rice", count=1, delay=0.6, alternate=1)

    # Opening columns of fairies
    for i in range(4):
        add_hover(events, 0.4 + i * 0.42, "fairy_blue", 0.26, -0.08, 0.26, 0.16 + 0.015 * i, 1.1, 3.2, -0.02, 0.42, ice, hp=8, drops=("power",) if i % 2 == 0 else ())
        add_hover(events, 0.6 + i * 0.42, "fairy_ice", 0.74, -0.08, 0.74, 0.16 + 0.015 * i, 1.1, 3.2, 0.02, 0.42, ice, hp=8, drops=("power",) if i % 2 == 1 else ())

    # Side sweepers
    for i in range(4):
        add_sweep(events, 4.6 + i * 0.5, "fairy_blue", 1, 0.1 + 0.045 * i, 5.2, 0.035, 2.2, blue, hp=9, drops=("power",) if i == 2 else ())
    for i in range(4):
        add_sweep(events, 7.6 + i * 0.5, "fairy_ice", -1, 0.12 + 0.045 * i, 5.2, 0.035, 2.2, blue, hp=9, drops=("power",) if i == 2 else ())

    # Ring fairies in the centre
    ring_shoot = shoot_ring(1.9, 10, 27, "blue", delay=0.8, spin=0.22, spread_alt=1)
    add_hover(events, 10.0, "fairy_ice", 0.36, -0.08, 0.36, 0.14, 1.2, 6.2, 0.0, 0.38, ring_shoot, hp=16, score=1200, drops=("power", "power"))
    add_hover(events, 10.5, "fairy_ice", 0.64, -0.08, 0.64, 0.14, 1.2, 6.2, 0.0, 0.38, ring_shoot, hp=16, score=1200, drops=("power", "power"))
    for i in range(3):
        add_sweep(events, 11.0 + i * 0.7, "fairy_cyan", 1, 0.2 + 0.05 * i, 4.2, 0.03, 2.6, cyan, hp=7)

    # Mid-boss: Ice Fairy
    mid_shoot = shoot_combo(
        shoot_aimed(1.05, 34, "ice", count=3, spread=0.4, delay=0.5, alternate=1),
        shoot_ring(2.4, 12, 26, "blue", delay=1.4, spin=0.3),
    )
    add_midboss(events, 17.0, "fairy_ice_big", "Big Ice Fairy", 115, 0.5, 0.17, 1.3, 10.5, 0.3, 1.1, -0.36, mid_shoot, score=6000)

    # After mid-boss: denser fairy waves
    for i in range(5):
        add_hover(events, 29.0 + i * 0.3, "fairy_cyan", 0.2, -0.08, 0.2, 0.15 + 0.03 * i, 1.0, 2.6, 0.05, 0.4, cyan, hp=8, drops=("power",) if i in (1, 3) else ())
        add_hover(events, 29.15 + i * 0.3, "fairy_blue", 0.8, -0.08, 0.8, 0.15 + 0.03 * i, 1.0, 2.6, -0.05, 0.4, cyan, hp=8, drops=("power",) if i in (1, 3) else ())
    for i in range(3):
        add_sweep(events, 30.0 + i * 0.6, "fairy_blue", 1, 0.16 + 0.06 * i, 4.4, 0.03, 2.4, blue, hp=8)
        add_sweep(events, 30.3 + i * 0.6, "fairy_ice", -1, 0.16 + 0.06 * i, 4.4, 0.03, 2.4, blue, hp=8)

    # Boss: Cirno
    st1: dict = {}

    def p1(game, boss, t, dt):
        if tick(st1, "fan", 0.92, dt, first=0.35):
            aimed(game, boss.x, boss.y, game.player.x, game.player.y, 3, 0.36, 34, "ice")
        if tick(st1, "ring", 1.95, dt, first=1.0):
            k = st1.get("k", 0)
            st1["k"] = k + 1
            ring(game, boss.x, boss.y, 14, 28, "blue", offset=k * 0.23)

    st2: dict = {}

    def p2(game, boss, t, dt):
        if tick(st2, "ring", 1.55, dt, first=0.5):
            k = st2.get("k", 0)
            st2["k"] = k + 1
            aim = aim_angle(boss.x, boss.y, game.player.x, game.player.y)
            ring_gap(game, boss.x, boss.y, 20, 31, "ice", aim=aim, gap=0.48, offset=k * 0.09)
        if tick(st2, "rain", 0.14, dt, first=0.2):
            x = game.rng.uniform(1, game.W - 1)
            spawn_bullet(game, x, -3, math.pi / 2 + game.rng.uniform(-0.14, 0.14),
                         game.rng.uniform(42, 58), game.rng.choice(("cyan", "ice", "blue")), "rice")
        if tick(st2, "fan", 2.1, dt, first=1.1):
            aimed(game, boss.x, boss.y, game.player.x, game.player.y, 5, 0.5, 40, "cyan", "rice")

    st3: dict = {}

    def p3(game, boss, t, dt):
        if tick(st3, "freeze", 2.7, dt, first=0.6):
            k = st3.get("k", 0)
            st3["k"] = k + 1
            ring(game, boss.x, boss.y, 24, 54, "ice", offset=k * 0.13,
                 hold=0.95, drag=5.0, release_accel=135, cycle=("ice", "blue", "cyan"), cycle_speed=5.0)
        if tick(st3, "freeze_big", 2.7, dt, first=0.85):
            j = st3.get("j", 0)
            st3["j"] = j + 1
            ring(game, boss.x, boss.y, 10, 36, "cyan", "big", offset=j * 0.31 + 0.2,
                 hold=1.25, drag=4.2, release_accel=100)
        if tick(st3, "fan", 0.85, dt, first=1.1):
            aimed(game, boss.x, boss.y, game.player.x, game.player.y, 3, 0.3, 38, "blue")
        if tick(st3, "spiral", 0.17, dt, first=0.4):
            st3["ang"] = st3.get("ang", 0.0) + 0.44
            for i in range(3):
                spawn_bullet(game, boss.x, boss.y, st3["ang"] + TAU * i / 3, 26, "pink", "orb", ang_vel=0.5)

    boss = BossSpec(
        name="Cirno",
        title="Ice Fairy",
        sprite="cirno",
        color="ice",
        line="Hey, human! I'm gonna freeze you all the way to the sun!",
        clear_line="Ugh... fine, you're stronger than you look!",
        phases=[
            BossPhase("Frozen Wind", 260, 22, p1, spell=False, bonus=8000,
                      waypoints=[(0.5, 0.22), (0.32, 0.2), (0.68, 0.24), (0.5, 0.26), (0.36, 0.3)]),
            BossPhase("Ice Sign «Icicle Fall»", 330, 28, p2, bonus=16000,
                      waypoints=[(0.5, 0.22), (0.3, 0.18), (0.7, 0.22), (0.5, 0.25), (0.62, 0.2), (0.38, 0.24)]),
            BossPhase("Freeze Sign «Perfect Freeze»", 390, 30, p3, bonus=22000,
                      waypoints=[(0.5, 0.2), (0.5, 0.24), (0.34, 0.22), (0.66, 0.22), (0.5, 0.2)]),
        ],
    )
    events.append((35.5, lambda game: game.start_boss(boss)))
    return events, boss


# ==========================================================================
# STAGE 2 — Rainbow Garden / Hong Meiling
# ==========================================================================
def build_stage_2():
    events: list[tuple[float, Callable]] = []
    gold = shoot_aimed(1.2, 33, "gold", count=3, spread=0.45, delay=0.6, alternate=1)
    green = shoot_ring(1.8, 11, 27, "green", delay=0.8, spin=0.26, spread_alt=1)
    lime = shoot_aimed(1.1, 36, "lime", kind="rice", count=1, delay=0.5, alternate=1)
    yellow = shoot_aimed(1.0, 34, "yellow", count=3, spread=0.5, delay=0.5)

    # Opening sweepers from both sides
    for i in range(4):
        add_sweep(events, 0.4 + i * 0.45, "fairy_green", 1, 0.12 + 0.04 * i, 4.6, 0.04, 2.4, gold, hp=9, drops=("power",) if i == 1 else ())
        add_sweep(events, 0.7 + i * 0.45, "fairy_yellow", -1, 0.14 + 0.04 * i, 4.6, 0.04, 2.4, gold, hp=9, drops=("power",) if i == 1 else ())

    # V-formation hoverers
    for i in range(5):
        t = 5.0 + i * 0.16
        x = 0.3 + 0.1 * i
        y = 0.1 + 0.035 * abs(i - 2)
        add_hover(events, t, "fairy_green" if i % 2 == 0 else "fairy_yellow", x, -0.08, x, y, 1.2, 4.0, 0.0, 0.42,
                  green if i % 2 == 0 else lime, hp=11, score=800, drops=("power",) if i == 2 else ())

    # Sweeping rice shooters
    for i in range(4):
        add_sweep(events, 9.4 + i * 0.55, "fairy_yellow", 1, 0.2 + 0.06 * i, 4.2, 0.02, 2.8, lime, hp=9)
    for i in range(3):
        add_sweep(events, 10.2 + i * 0.55, "fairy_green", -1, 0.2 + 0.06 * i, 4.2, 0.02, 2.8, lime, hp=9)

    # Mid-boss: Rainbow Fairy
    mid_shoot = shoot_combo(
        shoot_aimed(1.0, 35, "yellow", count=3, spread=0.4, delay=0.5, alternate=1),
        shoot_ring(2.2, 12, 27, "green", delay=1.2, spin=0.32),
    )
    add_midboss(events, 13.8, "fairy_rainbow", "Rainbow Fairy", 135, 0.5, 0.17, 1.3, 10.0, 0.3, 1.2, -0.36, mid_shoot, score=7000)

    # Pre-boss waves
    for i in range(4):
        add_hover(events, 25.4 + i * 0.28, "fairy_green", 0.24, -0.08, 0.24, 0.14 + 0.02 * i, 1.0, 2.6, 0.04, 0.4, yellow, hp=9, drops=("power",) if i in (1, 3) else ())
        add_hover(events, 25.55 + i * 0.28, "fairy_yellow", 0.76, -0.08, 0.76, 0.14 + 0.02 * i, 1.0, 2.6, -0.04, 0.4, yellow, hp=9, drops=("power",) if i in (1, 3) else ())
    for i in range(3):
        add_sweep(events, 26.2 + i * 0.6, "fairy_green", 1, 0.2 + 0.05 * i, 4.0, 0.035, 2.6, gold, hp=8)
        add_sweep(events, 26.5 + i * 0.6, "fairy_yellow", -1, 0.2 + 0.05 * i, 4.0, 0.035, 2.6, gold, hp=8)

    st1: dict = {}

    def p1(game, boss, t, dt):
        if tick(st1, "fan", 1.05, dt, first=0.35):
            aimed(game, boss.x, boss.y, game.player.x, game.player.y, 3, 0.42, 32, "gold")
        if tick(st1, "ring", 2.0, dt, first=0.9):
            k = st1.get("k", 0)
            st1["k"] = k + 1
            ring(game, boss.x, boss.y, 12, 26, "green", offset=k * 0.21)
        if tick(st1, "rice", 2.8, dt, first=1.5):
            aimed(game, boss.x, boss.y, game.player.x, game.player.y, 2, 0.2, 46, "yellow", "rice")

    st2: dict = {}

    def p2(game, boss, t, dt):
        if tick(st2, "spiral", 0.11, dt, first=0.25):
            st2["ang"] = st2.get("ang", 0.0) + 0.165
            for i in range(5):
                spawn_bullet(game, boss.x, boss.y, st2["ang"] + TAU * i / 5, 27, "red", "orb",
                             cycle=RAINBOW, cycle_speed=2.8, cycle_offset=i / 5 * len(RAINBOW))
        if tick(st2, "fan", 2.4, dt, first=0.9):
            aimed(game, boss.x, boss.y, game.player.x, game.player.y, 3, 0.3, 40, "yellow", "rice")
        if tick(st2, "bigring", 3.8, dt, first=1.7):
            k = st2.get("k", 0)
            st2["k"] = k + 1
            aim = aim_angle(boss.x, boss.y, game.player.x, game.player.y)
            ring_gap(game, boss.x, boss.y, 10, 24, "gold", "big", aim=aim, gap=0.8, offset=k * 0.19)

    st3: dict = {}

    def p3(game, boss, t, dt):
        if tick(st3, "big", 2.6, dt, first=0.5):
            k = st3.get("k", 0)
            st3["k"] = k + 1
            aim = aim_angle(boss.x, boss.y, game.player.x, game.player.y)
            ring_gap(game, boss.x, boss.y, 14, 27, "red", "big", aim=aim, gap=0.62, offset=k * 0.17,
                     cycle=RAINBOW, cycle_speed=1.8, cycle_offset=k)
            ring(game, boss.x, boss.y, 8, 20, "green", offset=k * 0.26 + 0.15)
        if tick(st3, "fan", 1.3, dt, first=0.3):
            aimed(game, boss.x, boss.y, game.player.x, game.player.y, 2, 0.2, 44, "pink", "rice")
        if tick(st3, "spiral", 0.18, dt, first=0.4):
            st3["ang"] = st3.get("ang", 0.0) + 0.3
            for c, ph, kind, sp in (("cyan", 0.0, "orb", 22), ("green", math.pi, "orb", 22), ("gold", math.pi / 2, "star", 20)):
                spawn_bullet(game, boss.x, boss.y, st3["ang"] + ph, sp, c, kind)

    boss = BossSpec(
        name="Hong Meiling",
        title="Gatekeeper of the Mansion",
        sprite="meiling",
        color="gold",
        line="Welcome! But nobody gets past this gate without a dance first.",
        clear_line="Ouch... not bad. Go on in, just keep it down.",
        phases=[
            BossPhase("Fist Dance", 280, 24, p1, spell=False, bonus=10000,
                      waypoints=[(0.5, 0.22), (0.66, 0.2), (0.36, 0.24), (0.5, 0.25), (0.64, 0.3), (0.36, 0.2)]),
            BossPhase("Rainbow Sign «Rainbow Wind Chime»", 360, 32, p2, bonus=20000,
                      waypoints=[(0.5, 0.22), (0.34, 0.2), (0.66, 0.22), (0.5, 0.25), (0.5, 0.2)]),
            BossPhase("Colorful Sign «Colorful Light Wind Chime»", 400, 34, p3, bonus=28000,
                      waypoints=[(0.5, 0.2), (0.64, 0.18), (0.36, 0.22), (0.5, 0.24), (0.38, 0.18), (0.62, 0.24)]),
        ],
    )
    events.append((32.5, lambda game: game.start_boss(boss)))
    return events, boss


# ==========================================================================
# STAGE 3 — Scarlet Moon / Remilia Scarlet
# ==========================================================================
def build_stage_3():
    events: list[tuple[float, Callable]] = []
    crimson = shoot_aimed(1.05, 35, "crimson", count=3, spread=0.42, delay=0.5, alternate=1)
    red = shoot_ring(1.7, 12, 28, "red", delay=0.8, spin=0.27, spread_alt=1)
    purple = shoot_aimed(1.0, 37, "purple", kind="rice", count=2, spread=0.3, delay=0.5)
    scarlet = shoot_aimed(0.95, 38, "scarlet", count=5, spread=0.62, delay=0.5, alternate=1)

    # Opening streams
    for i in range(5):
        add_hover(events, 0.4 + i * 0.34, "fairy_red", 0.22, -0.08, 0.22, 0.14 + 0.02 * i, 1.0, 2.8, 0.04, 0.42, crimson, hp=10, drops=("power",) if i % 2 == 0 else ())
        add_hover(events, 0.55 + i * 0.34, "fairy_purple", 0.78, -0.08, 0.78, 0.14 + 0.02 * i, 1.0, 2.8, -0.04, 0.42, crimson, hp=10, drops=("power",) if i % 2 == 1 else ())

    # Sweeping rows
    for i in range(4):
        add_sweep(events, 5.2 + i * 0.48, "fairy_red", 1, 0.12 + 0.05 * i, 4.4, 0.035, 2.5, purple, hp=10, drops=("power",) if i == 2 else ())
        add_sweep(events, 5.5 + i * 0.48, "fairy_purple", -1, 0.14 + 0.05 * i, 4.4, 0.035, 2.5, purple, hp=10, drops=("power",) if i == 2 else ())

    # Ring fairies
    add_hover(events, 10.4, "fairy_red", 0.36, -0.08, 0.36, 0.13, 1.1, 6.0, 0.0, 0.4, red, hp=18, score=1400, drops=("power", "power"))
    add_hover(events, 10.8, "fairy_purple", 0.64, -0.08, 0.64, 0.13, 1.1, 6.0, 0.0, 0.4, red, hp=18, score=1400, drops=("power", "power"))
    for i in range(3):
        add_sweep(events, 11.4 + i * 0.6, "fairy_red", 1, 0.2 + 0.05 * i, 4.0, 0.03, 2.8, scarlet, hp=9)

    # Mid-boss: Scarlet Fairy
    mid_shoot = shoot_combo(
        shoot_aimed(0.95, 36, "red", count=4, spread=0.48, delay=0.45, alternate=1),
        shoot_ring(2.2, 14, 27, "purple", delay=1.2, spin=0.31),
    )
    add_midboss(events, 15.0, "fairy_red_big", "Scarlet Fairy", 165, 0.5, 0.17, 1.3, 10.5, 0.32, 1.15, -0.36, mid_shoot, score=8000)

    # Pre-boss rush
    for i in range(5):
        add_hover(events, 28.0 + i * 0.25, "fairy_red", 0.2, -0.08, 0.2, 0.14 + 0.025 * i, 0.95, 2.4, 0.05, 0.42, scarlet, hp=10, drops=("power",) if i in (1, 3) else ())
        add_hover(events, 28.12 + i * 0.25, "fairy_purple", 0.8, -0.08, 0.8, 0.14 + 0.025 * i, 0.95, 2.4, -0.05, 0.42, scarlet, hp=10, drops=("power",) if i in (1, 3) else ())
    for i in range(3):
        add_sweep(events, 28.8 + i * 0.55, "fairy_purple", 1, 0.2 + 0.06 * i, 3.8, 0.03, 2.6, crimson, hp=9)
        add_sweep(events, 29.0 + i * 0.55, "fairy_red", -1, 0.2 + 0.06 * i, 3.8, 0.03, 2.6, crimson, hp=9)

    st1: dict = {}

    def p1(game, boss, t, dt):
        if tick(st1, "fan", 1.0, dt, first=0.35):
            aimed(game, boss.x, boss.y, game.player.x, game.player.y, 4, 0.5, 34, "crimson")
        if tick(st1, "ring", 2.1, dt, first=0.9):
            k = st1.get("k", 0)
            st1["k"] = k + 1
            ring(game, boss.x, boss.y, 14, 27, "red", offset=k * 0.19, ang_vel=0.35 if k % 2 == 0 else -0.35)
        if tick(st1, "big", 3.0, dt, first=1.3):
            aimed(game, boss.x, boss.y, game.player.x, game.player.y, 1, 0.0, 28, "scarlet", "big")

    st2: dict = {}

    def p2(game, boss, t, dt):
        if tick(st2, "kunai", 0.9, dt, first=0.25):
            aimed(game, boss.x, boss.y, game.player.x, game.player.y, 2, 0.16, 50, "scarlet", "kunai")
        if tick(st2, "ring", 1.95, dt, first=0.55):
            k = st2.get("k", 0)
            st2["k"] = k + 1
            aim = aim_angle(boss.x, boss.y, game.player.x, game.player.y)
            ring_gap(game, boss.x, boss.y, 16, 29, "red", aim=aim, gap=0.55, offset=k * 0.11)
        if tick(st2, "spiral", 0.19, dt, first=0.2):
            st2["ang"] = st2.get("ang", 0.0) + 0.18
            for i in range(3):
                spawn_bullet(game, boss.x, boss.y, st2["ang"] + TAU * i / 3, 22, "crimson", "orb", ang_vel=-0.28)

    st3: dict = {}

    def p3(game, boss, t, dt):
        if tick(st3, "ring", 2.3, dt, first=0.45):
            k = st3.get("k", 0)
            st3["k"] = k + 1
            aim = aim_angle(boss.x, boss.y, game.player.x, game.player.y)
            ring_gap(game, boss.x, boss.y, 18, 28, "crimson", "big", aim=aim, gap=0.64, offset=k * 0.13)
            ring_gap(game, boss.x, boss.y, 12, 22, "purple", aim=aim, gap=0.95, offset=-k * 0.19 + 0.1, ang_vel=0.22)
        if tick(st3, "fan", 1.35, dt, first=0.3):
            aimed(game, boss.x, boss.y, game.player.x, game.player.y, 3, 0.32, 44, "scarlet", "rice")
        if tick(st3, "spiral", 0.2, dt, first=0.0):
            st3["ang"] = st3.get("ang", 0.0) + 0.22
            for i in range(3):
                spawn_bullet(game, boss.x, boss.y, st3["ang"] + TAU * i / 3, 22, "purple", "star")

    st4: dict = {}

    def p4(game, boss, t, dt):
        if tick(st4, "spear", 1.7, dt, first=0.65):
            aim = aim_angle(boss.x, boss.y, game.player.x, game.player.y)
            for i in range(3):
                a = aim - 0.34 + 0.34 * i
                spawn_bullet(game, boss.x, boss.y, a, 82, "white", "kunai")
                for da in (-0.12, 0.12):
                    spawn_bullet(game, boss.x, boss.y, a + da, 58, "crimson", "rice")
        if tick(st4, "ring", 2.1, dt, first=0.3):
            k = st4.get("r", 0)
            st4["r"] = k + 1
            aim = aim_angle(boss.x, boss.y, game.player.x, game.player.y)
            ring_gap(game, boss.x, boss.y, 16, 27, "red", aim=aim, gap=0.62, offset=k * 0.15)
        if tick(st4, "big", 3.4, dt, first=1.3):
            k = st4.get("r", 0)
            aim = aim_angle(boss.x, boss.y, game.player.x, game.player.y)
            ring_gap(game, boss.x, boss.y, 8, 24, "scarlet", "big", aim=aim, gap=0.85, offset=-k * 0.2,
                     cycle=("scarlet", "crimson", "white"), cycle_speed=2.0)
        if tick(st4, "spiral", 0.2, dt, first=0.1):
            st4["ang"] = st4.get("ang", 0.0) + 0.2
            for i in range(2):
                spawn_bullet(game, boss.x, boss.y, st4["ang"] + math.pi * i, 22, "crimson", "orb", ang_vel=0.26)

    boss = BossSpec(
        name="Remilia Scarlet",
        title="Scarlet Devil",
        sprite="remilia",
        color="scarlet",
        line="What a lovely night... The moon is so red tonight. Did you come to play with me?",
        clear_line="Hmph... you're a strange human. Fine, I'll let you go tonight.",
        phases=[
            BossPhase("Scarlet Wave", 290, 24, p1, spell=False, bonus=12000,
                      waypoints=[(0.5, 0.22), (0.34, 0.2), (0.66, 0.22), (0.5, 0.25), (0.62, 0.2), (0.38, 0.24)]),
            BossPhase("Scarlet Sign «Scarlet Shoot»", 350, 32, p2, bonus=22000,
                      waypoints=[(0.5, 0.2), (0.66, 0.22), (0.34, 0.22), (0.5, 0.24), (0.5, 0.2)]),
            BossPhase("Curse «Vlad Tepes' Curse»", 380, 34, p3, bonus=30000,
                      waypoints=[(0.5, 0.22), (0.36, 0.2), (0.64, 0.2), (0.5, 0.2), (0.5, 0.24)]),
            BossPhase("Divine Spear «Spear of the Non-Existent God»", 440, 40, p4, bonus=50000,
                      waypoints=[(0.5, 0.2), (0.5, 0.24), (0.3, 0.2), (0.7, 0.2), (0.5, 0.2), (0.5, 0.24)]),
        ],
    )
    events.append((33.0, lambda game: game.start_boss(boss)))
    return events, boss


# ==========================================================================
# STAGE 4 — Voile Library / Patchouli Knowledge
# ==========================================================================
def build_stage_4():
    events: list[tuple[float, Callable]] = []
    violet = shoot_aimed(1.0, 34, "violet", count=3, spread=0.42, delay=0.5, alternate=1)
    fire = shoot_ring(1.7, 12, 27, "orange", delay=0.8, spin=0.26, spread_alt=1)
    aqua = shoot_aimed(1.05, 36, "blue", kind="rice", count=2, spread=0.3, delay=0.5)
    gold = shoot_aimed(0.98, 36, "gold", count=5, spread=0.58, delay=0.5, alternate=1)

    # Opening streams of library fairies
    for i in range(5):
        add_hover(events, 0.4 + i * 0.34, "fairy_purple", 0.22, -0.08, 0.22, 0.14 + 0.02 * i, 1.0, 2.8, 0.04, 0.42, violet, hp=10, drops=("power",) if i % 2 == 0 else ())
        add_hover(events, 0.55 + i * 0.34, "fairy_blue", 0.78, -0.08, 0.78, 0.14 + 0.02 * i, 1.0, 2.8, -0.04, 0.42, violet, hp=10, drops=("power",) if i % 2 == 1 else ())

    # Sweeping rows
    for i in range(4):
        add_sweep(events, 5.1 + i * 0.48, "fairy_purple", 1, 0.12 + 0.05 * i, 4.6, 0.035, 2.5, aqua, hp=10, drops=("power",) if i == 2 else ())
        add_sweep(events, 5.4 + i * 0.48, "fairy_blue", -1, 0.14 + 0.05 * i, 4.6, 0.035, 2.5, aqua, hp=10, drops=("power",) if i == 2 else ())

    # Ring fairies
    add_hover(events, 10.4, "fairy_green", 0.36, -0.08, 0.36, 0.13, 1.1, 6.0, 0.0, 0.4, fire, hp=18, score=1400, drops=("power", "power"))
    add_hover(events, 10.8, "fairy_purple", 0.64, -0.08, 0.64, 0.13, 1.1, 6.0, 0.0, 0.4, fire, hp=18, score=1400, drops=("power", "power"))
    for i in range(3):
        add_sweep(events, 11.4 + i * 0.6, "fairy_purple", 1, 0.2 + 0.05 * i, 4.0, 0.03, 2.8, gold, hp=9)

    # Mid-boss: Library Fairy
    mid_shoot = shoot_combo(
        shoot_aimed(0.95, 36, "violet", count=4, spread=0.46, delay=0.45, alternate=1),
        shoot_ring(2.2, 12, 27, "orange", delay=1.2, spin=0.3),
    )
    add_midboss(events, 17.5, "fairy_purple_big", "Library Fairy", 160, 0.5, 0.17, 1.3, 10.5, 0.32, 1.15, -0.36, mid_shoot, score=9000)

    # Pre-boss rush
    for i in range(5):
        add_hover(events, 30.0 + i * 0.25, "fairy_blue", 0.2, -0.08, 0.2, 0.14 + 0.025 * i, 0.95, 2.4, 0.05, 0.42, gold, hp=10, drops=("power",) if i in (1, 3) else ())
        add_hover(events, 30.12 + i * 0.25, "fairy_purple", 0.8, -0.08, 0.8, 0.14 + 0.025 * i, 0.95, 2.4, -0.05, 0.42, gold, hp=10, drops=("power",) if i in (1, 3) else ())
    for i in range(3):
        add_sweep(events, 30.9 + i * 0.55, "fairy_green", 1, 0.2 + 0.06 * i, 3.8, 0.03, 2.6, violet, hp=9)
        add_sweep(events, 31.1 + i * 0.55, "fairy_blue", -1, 0.2 + 0.06 * i, 3.8, 0.03, 2.6, violet, hp=9)

    st1: dict = {}

    def p1(game, boss, t, dt):
        if tick(st1, "ring", 1.9, dt, first=0.4):
            k = st1.get("k", 0)
            st1["k"] = k + 1
            aim = aim_angle(boss.x, boss.y, game.player.x, game.player.y)
            ring_gap(game, boss.x, boss.y, 16, 27, "violet", aim=aim, gap=0.58, offset=k * 0.14)
            ring(game, boss.x, boss.y, 8, 22, ("red", "blue", "green", "gold")[k % 4], offset=-k * 0.21)
        if tick(st1, "fan", 1.1, dt, first=0.3):
            col = ("orange", "blue", "green", "gold")[st1.get("k", 0) % 4]
            aimed(game, boss.x, boss.y, game.player.x, game.player.y, 3, 0.34, 32, col)
        if tick(st1, "rice", 2.4, dt, first=1.1):
            aimed(game, boss.x, boss.y, game.player.x, game.player.y, 2, 0.2, 44, "violet", "rice")

    st2: dict = {}

    def p2(game, boss, t, dt):
        if tick(st2, "spiral", 0.14, dt, first=0.25):
            st2["ang"] = st2.get("ang", 0.0) + 0.21
            for i in range(3):
                spawn_bullet(game, boss.x, boss.y, st2["ang"] + TAU * i / 3, 25,
                             ("orange", "red", "crimson")[i % 3], "orb", ang_vel=0.24)
        if tick(st2, "fan", 1.3, dt, first=0.4):
            aimed(game, boss.x, boss.y, game.player.x, game.player.y, 3, 0.38, 34, "crimson", "rice")
        if tick(st2, "big", 3.0, dt, first=1.2):
            k = st2.get("r", 0)
            st2["r"] = k + 1
            aim = aim_angle(boss.x, boss.y, game.player.x, game.player.y)
            ring_gap(game, boss.x, boss.y, 10, 22, "orange", "big", aim=aim, gap=0.85, offset=k * 0.2,
                     cycle=("orange", "crimson", "gold"), cycle_speed=2.2)
        if tick(st2, "rain", 0.24, dt, first=0.6):
            x = game.rng.uniform(2, game.W - 2)
            spawn_bullet(game, x, -2, math.pi / 2 + game.rng.uniform(-0.1, 0.1), game.rng.uniform(34, 46),
                         game.rng.choice(("orange", "red", "gold")), "rice")

    st3: dict = {}

    def p3(game, boss, t, dt):
        if tick(st3, "flare", 2.9, dt, first=0.5):
            k = st3.get("k", 0)
            st3["k"] = k + 1
            ring(game, boss.x, boss.y, 8, 27, "gold", "big", offset=k * 0.26,
                 hold=0.75, drag=2.2, release_accel=120)
        if tick(st3, "ring", 1.9, dt, first=0.9):
            k = st3.get("k", 0)
            aim = aim_angle(boss.x, boss.y, game.player.x, game.player.y)
            ring_gap(game, boss.x, boss.y, 16, 28, "orange", aim=aim, gap=0.56, offset=k * 0.11)
        if tick(st3, "fan", 1.25, dt, first=0.3):
            aimed(game, boss.x, boss.y, game.player.x, game.player.y, 3, 0.32, 38, "gold", "rice")
        if tick(st3, "sun", 2.6, dt, first=1.4):
            k = st3.get("k", 0)
            ring(game, boss.x, boss.y, 12, 18, "yellow", "star", offset=-k * 0.17, ang_vel=0.36)

    st4: dict = {}

    def p4(game, boss, t, dt):
        if tick(st4, "spiral", 0.17, dt, first=0.2):
            st4["ang"] = st4.get("ang", 0.0) + 0.19
            cols = ("red", "blue", "green", "gold", "violet")
            for i in range(4):
                spawn_bullet(game, boss.x, boss.y, st4["ang"] + TAU * i / 4, 24, cols[i], "orb")
        if tick(st4, "fan", 1.15, dt, first=0.45):
            aimed(game, boss.x, boss.y, game.player.x, game.player.y, 3, 0.36, 40, "gold", "rice")
        if tick(st4, "bigring", 3.0, dt, first=1.0):
            k = st4.get("b", 0)
            st4["b"] = k + 1
            aim = aim_angle(boss.x, boss.y, game.player.x, game.player.y)
            ring_gap(game, boss.x, boss.y, 10, 23, "red", "big", aim=aim, gap=0.85, offset=k * 0.17,
                     cycle=RAINBOW, cycle_speed=2.0)
        if tick(st4, "rain", 0.23, dt, first=0.7):
            x = game.rng.uniform(2, game.W - 2)
            spawn_bullet(game, x, -2, math.pi / 2 + game.rng.uniform(-0.12, 0.12), game.rng.uniform(36, 48),
                         game.rng.choice(("red", "blue", "green", "gold", "violet")), "rice")

    boss = BossSpec(
        name="Patchouli Knowledge",
        title="The Unmoving Great Library",
        sprite="patchouli",
        color="violet",
        line="A visitor... how unusual. Let me show you the magic I've collected in these books.",
        clear_line="Hmph... you handled that better than I expected. You may pass.",
        phases=[
            BossPhase("Elemental Barrage", 290, 26, p1, spell=False, bonus=14000,
                      waypoints=[(0.5, 0.22), (0.34, 0.2), (0.66, 0.22), (0.5, 0.25), (0.62, 0.2), (0.38, 0.24)]),
            BossPhase("Fire Sign «Agni Shine»", 340, 32, p2, bonus=24000,
                      waypoints=[(0.5, 0.2), (0.66, 0.22), (0.34, 0.22), (0.5, 0.24), (0.5, 0.2)]),
            BossPhase("Sun Sign «Royal Flare»", 360, 34, p3, bonus=30000,
                      waypoints=[(0.5, 0.22), (0.36, 0.2), (0.64, 0.2), (0.5, 0.2), (0.5, 0.24)]),
            BossPhase("Five Elements «Philosopher's Stone»", 420, 40, p4, bonus=40000,
                      waypoints=[(0.5, 0.2), (0.66, 0.22), (0.34, 0.22), (0.5, 0.24), (0.62, 0.2), (0.38, 0.2)]),
        ],
    )
    events.append((38.0, lambda game: game.start_boss(boss)))
    return events, boss


# ==========================================================================
# STAGE 5 — Clock Tower / Sakuya Izayoi
# ==========================================================================
def build_stage_5():
    events: list[tuple[float, Callable]] = []
    cyan = shoot_aimed(0.98, 35, "cyan", count=3, spread=0.4, delay=0.5, alternate=1)
    silver = shoot_ring(1.65, 12, 28, "white", delay=0.8, spin=0.25, spread_alt=1)
    knife = shoot_aimed(0.92, 40, "cyan", kind="kunai", count=1, delay=0.45, alternate=1)
    blue = shoot_aimed(0.95, 37, "blue", kind="rice", count=2, spread=0.3, delay=0.5)

    # Opening streams
    for i in range(5):
        add_hover(events, 0.4 + i * 0.3, "fairy_cyan", 0.22, -0.08, 0.22, 0.14 + 0.02 * i, 0.95, 2.6, 0.04, 0.42, cyan, hp=11, drops=("power",) if i % 2 == 0 else ())
        add_hover(events, 0.55 + i * 0.3, "fairy_blue", 0.78, -0.08, 0.78, 0.14 + 0.02 * i, 0.95, 2.6, -0.04, 0.42, cyan, hp=11, drops=("power",) if i % 2 == 1 else ())

    # Sweeping rows
    for i in range(4):
        add_sweep(events, 4.9 + i * 0.44, "fairy_cyan", 1, 0.12 + 0.05 * i, 4.4, 0.035, 2.5, blue, hp=10, drops=("power",) if i == 2 else ())
        add_sweep(events, 5.2 + i * 0.44, "fairy_blue", -1, 0.14 + 0.05 * i, 4.4, 0.035, 2.5, blue, hp=10, drops=("power",) if i == 2 else ())

    # Ring fairies
    add_hover(events, 9.8, "fairy_cyan", 0.36, -0.08, 0.36, 0.13, 1.05, 5.8, 0.0, 0.4, silver, hp=19, score=1500, drops=("power", "power"))
    add_hover(events, 10.2, "fairy_cyan", 0.64, -0.08, 0.64, 0.13, 1.05, 5.8, 0.0, 0.4, silver, hp=19, score=1500, drops=("power", "power"))
    for i in range(3):
        add_sweep(events, 10.8 + i * 0.5, "fairy_blue", 1, 0.2 + 0.05 * i, 3.8, 0.03, 2.8, knife, hp=9)

    # Mid-boss: Clockwork Fairy
    mid_shoot = shoot_combo(
        shoot_aimed(0.92, 38, "cyan", kind="kunai", count=3, spread=0.3, delay=0.45, alternate=1),
        shoot_ring(2.1, 14, 27, "white", delay=1.2, spin=0.32),
    )
    add_midboss(events, 18.0, "fairy_silver_big", "Clockwork Fairy", 200, 0.5, 0.17, 1.3, 10.5, 0.32, 1.15, -0.36, mid_shoot, score=10000)

    # Pre-boss rush
    for i in range(5):
        add_hover(events, 32.0 + i * 0.24, "fairy_cyan", 0.2, -0.08, 0.2, 0.14 + 0.025 * i, 0.92, 2.4, 0.05, 0.42, knife, hp=10, drops=("power",) if i in (1, 3) else ())
        add_hover(events, 32.12 + i * 0.24, "fairy_blue", 0.8, -0.08, 0.8, 0.14 + 0.025 * i, 0.92, 2.4, -0.05, 0.42, knife, hp=10, drops=("power",) if i in (1, 3) else ())
    for i in range(3):
        add_sweep(events, 32.9 + i * 0.5, "fairy_cyan", 1, 0.2 + 0.06 * i, 3.6, 0.03, 2.6, cyan, hp=9)
        add_sweep(events, 33.1 + i * 0.5, "fairy_blue", -1, 0.2 + 0.06 * i, 3.6, 0.03, 2.6, cyan, hp=9)

    st1: dict = {}

    def p1(game, boss, t, dt):
        if tick(st1, "knife", 0.95, dt, first=0.3):
            aimed(game, boss.x, boss.y, game.player.x, game.player.y, 2, 0.17, 46, "cyan", "kunai")
        if tick(st1, "ring", 1.9, dt, first=0.8):
            k = st1.get("k", 0)
            st1["k"] = k + 1
            aim = aim_angle(boss.x, boss.y, game.player.x, game.player.y)
            ring_gap(game, boss.x, boss.y, 16, 27, "silver", aim=aim, gap=0.55, offset=k * 0.12)
        if tick(st1, "fan", 1.5, dt, first=0.5):
            aimed(game, boss.x, boss.y, game.player.x, game.player.y, 3, 0.32, 34, "blue", "rice")

    st2: dict = {}

    def p2(game, boss, t, dt):
        if tick(st2, "knives", 0.72, dt, first=0.2):
            st2["k"] = st2.get("k", 0) + 1
            base = aim_angle(boss.x, boss.y, game.player.x, game.player.y)
            for i in range(2):
                spawn_bullet(game, boss.x, boss.y, base + (0.07 if (st2["k"] + i) % 2 else -0.07), 50, "silver", "kunai")
        if tick(st2, "spiral", 0.17, dt, first=0.3):
            st2["ang"] = st2.get("ang", 0.0) + 0.27
            for i in range(4):
                spawn_bullet(game, boss.x, boss.y, st2["ang"] + TAU * i / 4, 22, "cyan", "orb", ang_vel=0.3)
        if tick(st2, "ring", 2.4, dt, first=1.0):
            k = st2.get("r", 0)
            st2["r"] = k + 1
            aim = aim_angle(boss.x, boss.y, game.player.x, game.player.y)
            ring_gap(game, boss.x, boss.y, 16, 28, "blue", aim=aim, gap=0.55, offset=k * 0.15)

    st3: dict = {}

    def p3(game, boss, t, dt):
        if tick(st3, "stop", 3.2, dt, first=0.5):
            k = st3.get("k", 0)
            st3["k"] = k + 1
            ring(game, boss.x, boss.y, 14, 38, "cyan", offset=k * 0.16,
                 hold=1.0, drag=4.5, release_accel=110, cycle=("cyan", "silver", "blue"), cycle_speed=3.5)
            ring(game, boss.x, boss.y, 6, 26, "silver", "big", offset=k * 0.31 + 0.2,
                 hold=1.35, drag=3.8, release_accel=90)
        if tick(st3, "knife", 1.0, dt, first=0.4):
            aimed(game, boss.x, boss.y, game.player.x, game.player.y, 2, 0.2, 50, "cyan", "kunai")
        if tick(st3, "spiral", 0.19, dt, first=0.9):
            st3["ang"] = st3.get("ang", 0.0) + 0.23
            for i in range(3):
                spawn_bullet(game, boss.x, boss.y, st3["ang"] + TAU * i / 3, 21, "blue", "orb", ang_vel=-0.26)
        if tick(st3, "fan", 2.2, dt, first=1.3):
            aimed(game, boss.x, boss.y, game.player.x, game.player.y, 3, 0.3, 34, "white", "rice")

    st4: dict = {}

    def p4(game, boss, t, dt):
        if tick(st4, "ring", 2.1, dt, first=0.45):
            k = st4.get("k", 0)
            st4["k"] = k + 1
            aim = aim_angle(boss.x, boss.y, game.player.x, game.player.y)
            ring_gap(game, boss.x, boss.y, 18, 28, "silver", aim=aim, gap=0.6, offset=k * 0.14)
            ring_gap(game, boss.x, boss.y, 10, 21, "cyan", aim=aim, gap=1.0, offset=-k * 0.2, ang_vel=0.25)
        if tick(st4, "knife", 0.85, dt, first=0.3):
            aimed(game, boss.x, boss.y, game.player.x, game.player.y, 3, 0.34, 50, "blue", "kunai")
        if tick(st4, "big", 3.2, dt, first=1.4):
            k = st4.get("b", 0)
            st4["b"] = k + 1
            aim = aim_angle(boss.x, boss.y, game.player.x, game.player.y)
            ring_gap(game, boss.x, boss.y, 8, 24, "silver", "big", aim=aim, gap=0.85, offset=k * 0.18,
                     cycle=("silver", "cyan", "white"), cycle_speed=2.0)
        if tick(st4, "spiral", 0.18, dt, first=0.1):
            st4["ang"] = st4.get("ang", 0.0) + 0.21
            for i in range(3):
                spawn_bullet(game, boss.x, boss.y, st4["ang"] + TAU * i / 3, 22, "cyan", "star", ang_vel=0.2)

    boss = BossSpec(
        name="Sakuya Izayoi",
        title="Perfect and Elegant Maid",
        sprite="sakuya",
        color="silver",
        line="Oh, a guest at this hour? The mistress is resting. I'll see you out. Quickly.",
        clear_line="Well played. The mistress will see you now.",
        phases=[
            BossPhase("Maid's Knives", 300, 26, p1, spell=False, bonus=16000,
                      waypoints=[(0.5, 0.22), (0.66, 0.22), (0.34, 0.22), (0.5, 0.25), (0.62, 0.2), (0.38, 0.24)]),
            BossPhase("Illusion Sign «Jack the Ripper»", 330, 30, p2, bonus=28000,
                      waypoints=[(0.5, 0.2), (0.3, 0.2), (0.7, 0.2), (0.5, 0.24), (0.5, 0.2)]),
            BossPhase("Time Sign «Sakuya's World»", 360, 34, p3, bonus=34000,
                      waypoints=[(0.5, 0.22), (0.36, 0.2), (0.64, 0.2), (0.5, 0.24), (0.38, 0.2), (0.62, 0.24)]),
            BossPhase("Silver Sign «Silver Bound»", 420, 40, p4, bonus=46000,
                      waypoints=[(0.5, 0.2), (0.66, 0.22), (0.34, 0.22), (0.5, 0.24), (0.6, 0.2), (0.4, 0.24)]),
        ],
    )
    events.append((40.0, lambda game: game.start_boss(boss)))
    return events, boss


# ==========================================================================
# STAGE 6 — Forbidden Game / Flandre Scarlet
# ==========================================================================
def build_stage_6():
    events: list[tuple[float, Callable]] = []
    crimson = shoot_aimed(0.95, 36, "crimson", count=3, spread=0.42, delay=0.5, alternate=1)
    red = shoot_ring(1.6, 12, 28, "red", delay=0.8, spin=0.26, spread_alt=1)
    star = shoot_aimed(0.98, 36, "gold", kind="star", count=3, spread=0.5, delay=0.5, alternate=1)
    rainbow = shoot_aimed(0.92, 38, "pink", count=5, spread=0.6, delay=0.5, alternate=1)

    # Opening streams
    for i in range(5):
        add_hover(events, 0.4 + i * 0.28, "fairy_red", 0.22, -0.08, 0.22, 0.14 + 0.02 * i, 0.92, 2.5, 0.04, 0.42, crimson, hp=11, drops=("power",) if i % 2 == 0 else ())
        add_hover(events, 0.55 + i * 0.28, "fairy_purple", 0.78, -0.08, 0.78, 0.14 + 0.02 * i, 0.92, 2.5, -0.04, 0.42, crimson, hp=11, drops=("power",) if i % 2 == 1 else ())

    # Sweeping rows
    for i in range(4):
        add_sweep(events, 4.7 + i * 0.42, "fairy_red", 1, 0.12 + 0.05 * i, 4.2, 0.035, 2.5, rainbow, hp=10, drops=("power",) if i == 2 else ())
        add_sweep(events, 5.0 + i * 0.42, "fairy_purple", -1, 0.14 + 0.05 * i, 4.2, 0.035, 2.5, rainbow, hp=10, drops=("power",) if i == 2 else ())

    # Ring fairies
    add_hover(events, 9.4, "fairy_red", 0.36, -0.08, 0.36, 0.13, 1.0, 5.6, 0.0, 0.4, red, hp=19, score=1500, drops=("power", "power"))
    add_hover(events, 9.8, "fairy_purple", 0.64, -0.08, 0.64, 0.13, 1.0, 5.6, 0.0, 0.4, red, hp=19, score=1500, drops=("power", "power"))
    for i in range(3):
        add_sweep(events, 10.4 + i * 0.5, "fairy_yellow", 1, 0.2 + 0.05 * i, 3.6, 0.03, 2.8, star, hp=9)

    # Mid-boss: Crystal Fairy
    mid_shoot = shoot_combo(
        shoot_aimed(0.9, 38, "crimson", count=4, spread=0.46, delay=0.45, alternate=1),
        shoot_ring(2.1, 14, 27, "gold", delay=1.2, spin=0.32),
    )
    add_midboss(events, 19.0, "fairy_crystal_big", "Crystal Fairy", 220, 0.5, 0.17, 1.3, 10.5, 0.32, 1.15, -0.36, mid_shoot, score=11000)

    # Pre-boss rush
    for i in range(5):
        add_hover(events, 33.6 + i * 0.24, "fairy_red", 0.2, -0.08, 0.2, 0.14 + 0.025 * i, 0.9, 2.3, 0.05, 0.42, star, hp=10, drops=("power",) if i in (1, 3) else ())
        add_hover(events, 33.72 + i * 0.24, "fairy_purple", 0.8, -0.08, 0.8, 0.14 + 0.025 * i, 0.9, 2.3, -0.05, 0.42, star, hp=10, drops=("power",) if i in (1, 3) else ())
    for i in range(3):
        add_sweep(events, 34.6 + i * 0.5, "fairy_red", 1, 0.2 + 0.06 * i, 3.4, 0.03, 2.6, crimson, hp=9)
        add_sweep(events, 34.8 + i * 0.5, "fairy_purple", -1, 0.2 + 0.06 * i, 3.4, 0.03, 2.6, crimson, hp=9)

    st1: dict = {}

    def p1(game, boss, t, dt):
        if tick(st1, "stars", 1.8, dt, first=0.4):
            k = st1.get("k", 0)
            st1["k"] = k + 1
            aim = aim_angle(boss.x, boss.y, game.player.x, game.player.y)
            ring_gap(game, boss.x, boss.y, 14, 28, "crimson", "star", aim=aim, gap=0.55, offset=k * 0.14,
                     cycle=RAINBOW, cycle_speed=2.2)
        if tick(st1, "fan", 1.1, dt, first=0.25):
            aimed(game, boss.x, boss.y, game.player.x, game.player.y, 3, 0.44, 34, "red", "orb")
        if tick(st1, "rice", 1.5, dt, first=0.7):
            aimed(game, boss.x, boss.y, game.player.x, game.player.y, 2, 0.2, 46, "crimson", "rice")

    st2: dict = {}

    def p2(game, boss, t, dt):
        if tick(st2, "quad", 0.16, dt, first=0.25):
            st2["ang"] = st2.get("ang", 0.0) + 0.19
            for i in range(4):
                spawn_bullet(game, boss.x, boss.y, st2["ang"] + TAU * i / 4, 23,
                             ("crimson", "red", "pink", "purple")[i], "orb", ang_vel=0.18)
        if tick(st2, "fan", 1.25, dt, first=0.4):
            aimed(game, boss.x, boss.y, game.player.x, game.player.y, 3, 0.42, 35, "gold", "star")
        if tick(st2, "ring", 2.6, dt, first=1.2):
            k = st2.get("k", 0)
            st2["k"] = k + 1
            aim = aim_angle(boss.x, boss.y, game.player.x, game.player.y)
            ring_gap(game, boss.x, boss.y, 14, 27, "pink", aim=aim, gap=0.55, offset=k * 0.13)

    st3: dict = {}

    def p3(game, boss, t, dt):
        if tick(st3, "kagome", 1.9, dt, first=0.4):
            k = st3.get("k", 0)
            st3["k"] = k + 1
            aim = aim_angle(boss.x, boss.y, game.player.x, game.player.y)
            ring_gap(game, boss.x, boss.y, 16, 27, "crimson", aim=aim, gap=0.55, offset=k * 0.14)
            ring_gap(game, boss.x, boss.y, 16, 23, "purple", aim=aim + 0.3, gap=0.6, offset=-k * 0.14 + 0.07)
            if k % 3 == 0:
                ring(game, boss.x, boss.y, 8, 19, "red", offset=k * 0.2)
        if tick(st3, "big", 3.2, dt, first=1.1):
            k = st3.get("k", 0)
            aim = aim_angle(boss.x, boss.y, game.player.x, game.player.y)
            ring_gap(game, boss.x, boss.y, 6, 21, "pink", "big", aim=aim, gap=0.9, offset=k * 0.23,
                     hold=0.55, drag=2.0, release_accel=100)
        if tick(st3, "star", 0.85, dt, first=0.3):
            aimed(game, boss.x, boss.y, game.player.x, game.player.y, 2, 0.2, 42, "gold", "star")

    st4: dict = {}

    def p4(game, boss, t, dt):
        if tick(st4, "spiral", 0.17, dt, first=0.2):
            st4["ang"] = st4.get("ang", 0.0) + 0.23
            for i in range(4):
                spawn_bullet(game, boss.x, boss.y, st4["ang"] + TAU * i / 4, 22,
                             ("crimson", "purple", "pink", "red")[i], "orb")
        if tick(st4, "rain", 0.22, dt, first=0.5):
            x = game.rng.uniform(2, game.W - 2)
            spawn_bullet(game, x, -2, math.pi / 2 + game.rng.uniform(-0.16, 0.16), game.rng.uniform(34, 46),
                         game.rng.choice(("red", "pink", "purple", "gold")), "rice")
        if tick(st4, "ring", 2.2, dt, first=0.8):
            k = st4.get("k", 0)
            st4["k"] = k + 1
            aim = aim_angle(boss.x, boss.y, game.player.x, game.player.y)
            ring_gap(game, boss.x, boss.y, 18, 27, "crimson", aim=aim, gap=0.6, offset=k * 0.12)
        if tick(st4, "star", 1.7, dt, first=0.35):
            aimed(game, boss.x, boss.y, game.player.x, game.player.y, 3, 0.4, 38, "gold", "star")

    st5: dict = {}

    def p5(game, boss, t, dt):
        if tick(st5, "ring", 1.7, dt, first=0.35):
            k = st5.get("k", 0)
            st5["k"] = k + 1
            aim = aim_angle(boss.x, boss.y, game.player.x, game.player.y)
            ring_gap(game, boss.x, boss.y, 18, 29, "crimson", aim=aim, gap=0.58, offset=k * 0.11)
            ring_gap(game, boss.x, boss.y, 12, 23, "purple", aim=aim, gap=0.8, offset=-k * 0.17, ang_vel=0.22)
        if tick(st5, "star", 1.4, dt, first=0.3):
            aimed(game, boss.x, boss.y, game.player.x, game.player.y, 3, 0.4, 40, "gold", "star")
        if tick(st5, "spiral", 0.17, dt, first=0.2):
            st5["ang"] = st5.get("ang", 0.0) + 0.2
            for i in range(4):
                spawn_bullet(game, boss.x, boss.y, st5["ang"] + TAU * i / 4, 22,
                             RAINBOW[i % len(RAINBOW)], "orb", ang_vel=-0.18)
        if tick(st5, "rice", 0.85, dt, first=0.6):
            aimed(game, boss.x, boss.y, game.player.x, game.player.y, 2, 0.2, 46, "crimson", "rice")
        if tick(st5, "big", 3.6, dt, first=1.5):
            k = st5.get("b", 0)
            st5["b"] = k + 1
            aim = aim_angle(boss.x, boss.y, game.player.x, game.player.y)
            ring_gap(game, boss.x, boss.y, 8, 23, "pink", "big", aim=aim, gap=0.9, offset=k * 0.2,
                     hold=0.5, drag=2.0, release_accel=100)

    boss = BossSpec(
        name="Flandre Scarlet",
        title="Diabolic Wave",
        sprite="flandre",
        color="crimson",
        line="Hey, let's play! I've been stuck down here forever. Show me something fun!",
        clear_line="That was fun! Come play again sometime, okay?",
        phases=[
            BossPhase("Crystal Wing", 320, 26, p1, spell=False, bonus=18000,
                      waypoints=[(0.5, 0.22), (0.34, 0.2), (0.66, 0.22), (0.5, 0.25), (0.62, 0.2), (0.38, 0.24)]),
            BossPhase("Taboo «Four of a Kind»", 360, 32, p2, bonus=32000,
                      waypoints=[(0.5, 0.2), (0.66, 0.22), (0.34, 0.22), (0.5, 0.24), (0.5, 0.2)]),
            BossPhase("Taboo «Kagome, Kagome»", 390, 34, p3, bonus=38000,
                      waypoints=[(0.5, 0.22), (0.36, 0.2), (0.64, 0.2), (0.5, 0.24), (0.62, 0.2), (0.38, 0.24)]),
            BossPhase("Taboo «Maze of Love»", 420, 38, p4, bonus=42000,
                      waypoints=[(0.5, 0.2), (0.3, 0.2), (0.7, 0.2), (0.5, 0.24), (0.4, 0.2), (0.6, 0.24)]),
            BossPhase("QED «477»", 480, 46, p5, bonus=60000,
                      waypoints=[(0.5, 0.22), (0.66, 0.22), (0.34, 0.22), (0.5, 0.24), (0.62, 0.2), (0.38, 0.2)]),
        ],
    )
    events.append((44.0, lambda game: game.start_boss(boss)))
    return events, boss


# ==========================================================================
# Registry
# ==========================================================================
STAGES: list[Stage] = [
    Stage(
        1, "ice", "Ice Mist", "A frozen lake under the winter moon", "ice",
        "Cirno", "Ice Fairy", "cirno", "ice", build_stage_1,
        "Hey, human! I'm gonna freeze you all the way to the sun!",
        "The self-proclaimed strongest fairy of the lake. Watch out for ice rain and frozen bullets.",
    ),
    Stage(
        2, "garden", "Rainbow Garden", "A rainbow gate at the edge of the mist", "garden",
        "Hong Meiling", "Gatekeeper of the Mansion", "meiling", "gold", build_stage_2,
        "Welcome! But nobody gets past this gate without a dance first.",
        "The mansion's gatekeeper. Her fists and rainbow-colored danmaku leave nowhere to hide.",
    ),
    Stage(
        3, "scarlet", "Scarlet Moon", "A crimson moon rises over the mansion", "scarlet",
        "Remilia Scarlet", "Scarlet Devil", "remilia", "scarlet", build_stage_3,
        "What a lovely night... The moon is so red tonight. Did you come to play with me?",
        "Mistress of the mansion and its crimson moon. Spears, bats and scarlet bullets fill the night.",
    ),
    Stage(
        4, "voile", "Voile Library", "The library where every book is a spell", "voile",
        "Patchouli Knowledge", "The Unmoving Great Library", "patchouli", "violet", build_stage_4,
        "A visitor... how unusual. Let me show you the magic I've collected in these books.",
        "The library's magician. Fire, water, earth, metal, wood and sun: her spell cards have it all.",
    ),
    Stage(
        5, "clock", "Clock Tower", "Midnight in the tower of stopping time", "clock",
        "Sakuya Izayoi", "Perfect and Elegant Maid", "sakuya", "silver", build_stage_5,
        "Oh, a guest at this hour? The mistress is resting. I'll see you out. Quickly.",
        "Head maid of the mansion and master of time. Her knives come from every direction, all at once.",
    ),
    Stage(
        6, "extra", "Forbidden Game", "Behind the mansion door, the last game begins", "extra",
        "Flandre Scarlet", "Diabolic Wave", "flandre", "crimson", build_stage_6,
        "Hey, let's play! I've been stuck down here forever. Show me something fun!",
        "The mansion's deepest secret. Her crystal wings crush everything within reach, and she never holds back.",
    ),
]

# Display text is localized through i18n (``ending.line.N``); these entries carry
# the canonical English lines and their reveal timings.
ENDING_LINES = [
    ("The scarlet moon fades slowly into the morning sky.", 3.2),
    ("The fairies scatter, and birds sing in the garden again.", 3.2),
    ("You walk home under the fading stars, with a story only your terminal would believe.", 3.8),
    ("Thanks for playing!", 99.0),
]
