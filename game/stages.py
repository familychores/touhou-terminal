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
    add_midboss(events, 17.0, "fairy_ice_big", "Ледяная фея", 115, 0.5, 0.17, 1.3, 10.5, 0.3, 1.1, -0.36, mid_shoot, score=6000)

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
        name="Чирно",
        title="Ледяная фея",
        sprite="cirno",
        color="ice",
        line="Эй, человек! Сейчас я заморожу тебя до самого солнца!",
        clear_line="Ах... ну ладно, ты сильнее, чем кажешься!",
        phases=[
            BossPhase("Ледяной ветер", 260, 22, p1, spell=False, bonus=8000,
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
    add_midboss(events, 13.8, "fairy_rainbow", "Радужная фея", 135, 0.5, 0.17, 1.3, 10.0, 0.3, 1.2, -0.36, mid_shoot, score=7000)

    # Pre-boss waves
    for i in range(4):
        add_hover(events, 25.4 + i * 0.28, "fairy_green", 0.24, -0.08, 0.24, 0.14 + 0.02 * i, 1.0, 2.6, 0.04, 0.4, yellow, hp=9, drops=("power",) if i in (1, 3) else ())
        add_hover(events, 25.55 + i * 0.28, "fairy_yellow", 0.76, -0.08, 0.76, 0.14 + 0.02 * i, 1.0, 2.6, -0.04, 0.4, yellow, hp=9, drops=("power",) if i in (1, 3) else ())
    for i in range(3):
        add_sweep(events, 26.2 + i * 0.6, "fairy_green", 1, 0.2 + 0.05 * i, 4.0, 0.035, 2.6, gold, hp=8)
        add_sweep(events, 26.5 + i * 0.6, "fairy_yellow", -1, 0.2 + 0.05 * i, 4.0, 0.035, 2.6, gold, hp=8)

    st1: dict = {}

    def p1(game, boss, t, dt):
        if tick(st1, "fan", 0.86, dt, first=0.35):
            aimed(game, boss.x, boss.y, game.player.x, game.player.y, 5, 0.56, 36, "gold")
        if tick(st1, "ring", 1.75, dt, first=0.9):
            k = st1.get("k", 0)
            st1["k"] = k + 1
            ring(game, boss.x, boss.y, 16, 29, "green", offset=k * 0.21)
        if tick(st1, "rice", 2.4, dt, first=1.5):
            aimed(game, boss.x, boss.y, game.player.x, game.player.y, 3, 0.22, 54, "yellow", "rice")

    st2: dict = {}

    def p2(game, boss, t, dt):
        if tick(st2, "spiral", 0.075, dt, first=0.25):
            st2["ang"] = st2.get("ang", 0.0) + 0.165
            for i in range(6):
                spawn_bullet(game, boss.x, boss.y, st2["ang"] + TAU * i / 6, 32, "red", "orb",
                             cycle=RAINBOW, cycle_speed=2.8, cycle_offset=i / 6 * len(RAINBOW))
        if tick(st2, "fan", 1.9, dt, first=0.9):
            aimed(game, boss.x, boss.y, game.player.x, game.player.y, 5, 0.42, 46, "yellow", "rice")
        if tick(st2, "bigring", 3.1, dt, first=1.7):
            k = st2.get("k", 0)
            st2["k"] = k + 1
            aim = aim_angle(boss.x, boss.y, game.player.x, game.player.y)
            ring_gap(game, boss.x, boss.y, 14, 26, "gold", "big", aim=aim, gap=0.65, offset=k * 0.19)

    st3: dict = {}

    def p3(game, boss, t, dt):
        if tick(st3, "big", 2.05, dt, first=0.5):
            k = st3.get("k", 0)
            st3["k"] = k + 1
            aim = aim_angle(boss.x, boss.y, game.player.x, game.player.y)
            ring_gap(game, boss.x, boss.y, 18, 30, "red", "big", aim=aim, gap=0.5, offset=k * 0.17,
                     cycle=RAINBOW, cycle_speed=1.8, cycle_offset=k)
            ring(game, boss.x, boss.y, 12, 22, "green", offset=k * 0.26 + 0.15)
        if tick(st3, "fan", 0.92, dt, first=0.3):
            aimed(game, boss.x, boss.y, game.player.x, game.player.y, 3, 0.26, 52, "pink", "rice")
        if tick(st3, "spiral", 0.12, dt, first=0.4):
            st3["ang"] = st3.get("ang", 0.0) + 0.3
            for c, ph, kind, sp in (("cyan", 0.0, "orb", 25), ("green", math.pi, "orb", 25), ("gold", math.pi / 2, "star", 23)):
                spawn_bullet(game, boss.x, boss.y, st3["ang"] + ph, sp, c, kind)

    boss = BossSpec(
        name="Хон Мэйлин",
        title="Хранительница ворот",
        sprite="meiling",
        color="gold",
        line="Добро пожаловать! Но дальше ворот я тебя не пущу — придётся потанцевать!",
        clear_line="Ох... неплохо. Проходи, только не шуми.",
        phases=[
            BossPhase("Танец кулаков", 310, 22, p1, spell=False, bonus=10000,
                      waypoints=[(0.5, 0.22), (0.66, 0.2), (0.36, 0.24), (0.5, 0.25), (0.64, 0.3), (0.36, 0.2)]),
            BossPhase("Rainbow Sign «Rainbow Wind Chime»", 410, 30, p2, bonus=20000,
                      waypoints=[(0.5, 0.22), (0.34, 0.2), (0.66, 0.22), (0.5, 0.25), (0.5, 0.2)]),
            BossPhase("Colorful Sign «Colorful Light Wind Chime»", 470, 32, p3, bonus=28000,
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
    add_midboss(events, 15.0, "fairy_red_big", "Багровая фея", 165, 0.5, 0.17, 1.3, 10.5, 0.32, 1.15, -0.36, mid_shoot, score=8000)

    # Pre-boss rush
    for i in range(5):
        add_hover(events, 28.0 + i * 0.25, "fairy_red", 0.2, -0.08, 0.2, 0.14 + 0.025 * i, 0.95, 2.4, 0.05, 0.42, scarlet, hp=10, drops=("power",) if i in (1, 3) else ())
        add_hover(events, 28.12 + i * 0.25, "fairy_purple", 0.8, -0.08, 0.8, 0.14 + 0.025 * i, 0.95, 2.4, -0.05, 0.42, scarlet, hp=10, drops=("power",) if i in (1, 3) else ())
    for i in range(3):
        add_sweep(events, 28.8 + i * 0.55, "fairy_purple", 1, 0.2 + 0.06 * i, 3.8, 0.03, 2.6, crimson, hp=9)
        add_sweep(events, 29.0 + i * 0.55, "fairy_red", -1, 0.2 + 0.06 * i, 3.8, 0.03, 2.6, crimson, hp=9)

    st1: dict = {}

    def p1(game, boss, t, dt):
        if tick(st1, "fan", 0.8, dt, first=0.35):
            aimed(game, boss.x, boss.y, game.player.x, game.player.y, 5, 0.6, 37, "crimson")
        if tick(st1, "ring", 1.8, dt, first=0.9):
            k = st1.get("k", 0)
            st1["k"] = k + 1
            ring(game, boss.x, boss.y, 18, 29, "red", offset=k * 0.19, ang_vel=0.35 if k % 2 == 0 else -0.35)
        if tick(st1, "big", 2.6, dt, first=1.3):
            aimed(game, boss.x, boss.y, game.player.x, game.player.y, 1, 0.0, 30, "scarlet", "big")

    st2: dict = {}

    def p2(game, boss, t, dt):
        if tick(st2, "kunai", 0.64, dt, first=0.25):
            aimed(game, boss.x, boss.y, game.player.x, game.player.y, 3, 0.18, 64, "scarlet", "kunai")
        if tick(st2, "ring", 1.55, dt, first=0.55):
            k = st2.get("k", 0)
            st2["k"] = k + 1
            aim = aim_angle(boss.x, boss.y, game.player.x, game.player.y)
            ring_gap(game, boss.x, boss.y, 20, 33, "red", aim=aim, gap=0.46, offset=k * 0.11)
        if tick(st2, "spiral", 0.15, dt, first=0.2):
            st2["ang"] = st2.get("ang", 0.0) + 0.18
            for i in range(4):
                spawn_bullet(game, boss.x, boss.y, st2["ang"] + TAU * i / 4, 24, "crimson", "orb", ang_vel=-0.3)

    st3: dict = {}

    def p3(game, boss, t, dt):
        if tick(st3, "ring", 1.9, dt, first=0.45):
            k = st3.get("k", 0)
            st3["k"] = k + 1
            aim = aim_angle(boss.x, boss.y, game.player.x, game.player.y)
            ring_gap(game, boss.x, boss.y, 24, 32, "crimson", "big", aim=aim, gap=0.56, offset=k * 0.13)
            ring_gap(game, boss.x, boss.y, 16, 24, "purple", aim=aim, gap=0.85, offset=-k * 0.19 + 0.1, ang_vel=0.25)
        if tick(st3, "fan", 1.05, dt, first=0.3):
            aimed(game, boss.x, boss.y, game.player.x, game.player.y, 4, 0.38, 50, "scarlet", "rice")
        if tick(st3, "spiral", 0.16, dt, first=0.0):
            st3["ang"] = st3.get("ang", 0.0) + 0.22
            for i in range(3):
                spawn_bullet(game, boss.x, boss.y, st3["ang"] + TAU * i / 3, 25, "purple", "star")

    st4: dict = {}

    def p4(game, boss, t, dt):
        if tick(st4, "spear", 1.25, dt, first=0.65):
            aim = aim_angle(boss.x, boss.y, game.player.x, game.player.y)
            for i in range(5):
                a = aim - 0.5 + 0.25 * i
                spawn_bullet(game, boss.x, boss.y, a, 78, "white", "kunai")
                for da in (-0.11, 0.11):
                    spawn_bullet(game, boss.x, boss.y, a + da, 64, "crimson", "rice")
        if tick(st4, "ring", 1.7, dt, first=0.3):
            k = st4.get("r", 0)
            st4["r"] = k + 1
            aim = aim_angle(boss.x, boss.y, game.player.x, game.player.y)
            ring_gap(game, boss.x, boss.y, 22, 30, "red", aim=aim, gap=0.52, offset=k * 0.15)
        if tick(st4, "big", 2.8, dt, first=1.3):
            k = st4.get("r", 0)
            aim = aim_angle(boss.x, boss.y, game.player.x, game.player.y)
            ring_gap(game, boss.x, boss.y, 12, 27, "scarlet", "big", aim=aim, gap=0.72, offset=-k * 0.2,
                     cycle=("scarlet", "crimson", "white"), cycle_speed=2.0)
        if tick(st4, "spiral", 0.15, dt, first=0.1):
            st4["ang"] = st4.get("ang", 0.0) + 0.2
            for i in range(2):
                spawn_bullet(game, boss.x, boss.y, st4["ang"] + math.pi * i, 24, "crimson", "orb", ang_vel=0.3)

    boss = BossSpec(
        name="Ремилия Скарлет",
        title="Алая луна",
        sprite="remilia",
        color="scarlet",
        line="Какая красивая ночь... Луна сегодня такая алая. Ты пришла поиграть со мной?",
        clear_line="Хм-хм... Ты и правда интересный человек. Ладно, сегодня я тебя отпущу.",
        phases=[
            BossPhase("Алая волна", 330, 22, p1, spell=False, bonus=12000,
                      waypoints=[(0.5, 0.22), (0.34, 0.2), (0.66, 0.22), (0.5, 0.25), (0.62, 0.2), (0.38, 0.24)]),
            BossPhase("Scarlet Sign «Scarlet Shoot»", 410, 30, p2, bonus=22000,
                      waypoints=[(0.5, 0.2), (0.66, 0.22), (0.34, 0.22), (0.5, 0.24), (0.5, 0.2)]),
            BossPhase("Curse «Vlad Tepes' Curse»", 450, 32, p3, bonus=30000,
                      waypoints=[(0.5, 0.22), (0.36, 0.2), (0.64, 0.2), (0.5, 0.2), (0.5, 0.24)]),
            BossPhase("Divine Spear «Spear of the Non-Existent God»", 580, 38, p4, bonus=50000,
                      waypoints=[(0.5, 0.2), (0.5, 0.24), (0.3, 0.2), (0.7, 0.2), (0.5, 0.2), (0.5, 0.24)]),
        ],
    )
    events.append((33.0, lambda game: game.start_boss(boss)))
    return events, boss


# ==========================================================================
# Registry
# ==========================================================================
STAGES: list[Stage] = [
    Stage(
        1, "ice", "Ледяной туман", "Stage 1 — Ice Mist", "ice",
        "Чирно", "Ледяная фея", "cirno", "ice", build_stage_1,
        "Эй, человек! Сейчас я заморожу тебя до самого солнца!",
    ),
    Stage(
        2, "garden", "Радужный сад", "Stage 2 — Rainbow Garden", "garden",
        "Хон Мэйлин", "Хранительница ворот", "meiling", "gold", build_stage_2,
        "Добро пожаловать! Но дальше ворот я тебя не пущу — придётся потанцевать!",
    ),
    Stage(
        3, "scarlet", "Багровая луна", "Stage 3 — Scarlet Moon", "scarlet",
        "Ремилия Скарлет", "Алая луна", "remilia", "scarlet", build_stage_3,
        "Какая красивая ночь... Луна сегодня такая алая. Ты пришла поиграть со мной?",
    ),
]

ENDING_LINES = [
    ("Багровая луна медленно тает в утреннем небе.", 3.2),
    ("Феи разлетаются, и над садом снова поют птицы.", 3.2),
    ("Ты возвращаешься домой — с охапкой звёзд и историей, которую расскажешь только терминалу.", 3.8),
    ("Спасибо за игру!", 99.0),
]
