"""Gameplay session: player, enemies, bullets, items, effects and rendering."""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Callable

from . import core
from .background import Background, THEMES
from .core import (
    ACCENTS, BG, BORDER, CYAN, DIM, FAINT, GOLD, GREEN, ORANGE, PANEL, PANEL_HI, PINK,
    PURPLE, RED, REIMU, SPRITES, STAR, STAR_EMPTY, TEXT, WHITE, HEART, HEART_EMPTY,
    draw_pixel_text, hx, lerp, scale,
)
from .engine import normalize_keys
from .patterns import (
    PALETTES, TAU, Bullet, aim_angle, draw_bullet, fan, ring, spawn_bullet,
)
from .stages import ENDING_LINES, STAGES, BossPhase, BossSpec, Stage

STEP = 1.0 / 60.0
GRAZE_R = 7.5
HIT_R = 1.1
HOLD_TIME = 0.24  # how long a key stays "held" without auto-repeat events

SHOT_LEVELS: dict[int, list[tuple[float, float]]] = {
    1: [(0.0, 0.0)],
    2: [(-1.6, 0.0), (1.6, 0.0)],
    3: [(-3.0, -0.05), (0.0, 0.0), (3.0, 0.05)],
    4: [(-3.7, -0.07), (-1.25, 0.0), (1.25, 0.0), (3.7, 0.07)],
}


def wrap_text(s: str, width: int) -> list[str]:
    if width <= 0:
        return [s]
    lines: list[str] = []
    cur = ""
    for word in s.split():
        if not cur:
            cur = word
        elif len(cur) + 1 + len(word) <= width:
            cur += " " + word
        else:
            lines.append(cur)
            cur = word
        while len(cur) > width:
            lines.append(cur[:width])
            cur = cur[width:]
    if cur:
        lines.append(cur)
    return lines or [""]


def _col(c: str) -> int:
    return ACCENTS.get(c, PALETTES.get(c, (WHITE, CYAN, CYAN, CYAN))[1])


# --------------------------------------------------------------------------
# Entities
# --------------------------------------------------------------------------
@dataclass
class Player:
    x: float
    y: float
    power: float = 1.0
    lives: int = 3
    bombs: int = 3
    focus: bool = False
    invuln: float = 0.0
    dead: bool = False
    respawn_t: float = 0.0
    fire_t: float = 0.0
    option_ang: float = 0.0
    hit_flash: float = 0.0


@dataclass
class Enemy:
    x: float
    y: float
    sprite: core.Sprite
    hp: float
    max_hp: float
    score: int = 500
    drops: tuple[str, ...] = ()
    path: Callable | None = None
    shoot: Callable | None = None
    phase: str = "in"
    r: float = 3.0
    age: float = 0.0
    pt: float = 0.0
    vx: float = 0.0
    vy: float = 0.0
    seed: float = 0.0
    hit_flash: float = 0.0
    invulnerable: bool = False
    leaving: bool = False
    dead: bool = False
    boss: bool = False
    kind: str = "fairy"
    name: str = ""
    title: str = ""
    st: dict = field(default_factory=dict)
    # boss-only state
    state: str = ""
    boss_t: float = 0.0
    phase_no: int = -1
    wp_i: int = 0
    wp_t: float = 0.0
    phase_no_miss: bool = True
    clear_t: float = 0.0
    # midboss-only
    is_midboss: bool = False
    max_hp0: float = 0.0


@dataclass
class Shot:
    x: float
    y: float
    vx: float
    vy: float
    damage: float = 1.0
    dead: bool = False
    age: float = 0.0


@dataclass
class Item:
    x: float
    y: float
    kind: str = "power"
    vx: float = 0.0
    vy: float = 24.0
    age: float = 0.0
    phase: float = 0.0
    dead: bool = False


@dataclass
class Particle:
    kind: str  # 'spark' or 'ring'
    x: float
    y: float
    vx: float = 0.0
    vy: float = 0.0
    life: float = 0.4
    max_life: float = 0.4
    color: int = 0xFFFFFF
    size: int = 1
    r0: float = 2.0
    r1: float = 14.0
    drag: float = 2.2


# --------------------------------------------------------------------------
# Play session
# --------------------------------------------------------------------------
class PlaySession:
    def __init__(self, stage: Stage, W: int, H: int, best_score: int = 0, seed: int | None = None) -> None:
        self.stage = stage
        self.W, self.H = W, H
        self.best_score = best_score
        self.rng = random.Random(stage.id * 7919 + 13 if seed is None else seed)
        self.theme = THEMES[stage.theme]
        self.bg = Background(W, H, self.theme, seed=100 + stage.id)
        self.accent = ACCENTS.get(stage.theme, CYAN)

        self.time = 0.0
        self.score = 0
        self.graze = 0
        self.captured = 0
        self.spells_seen = 0
        self.hits = 0
        self.bombs_used = 0
        self.state = "play"  # play | stage_clear | game_over
        self.state_t = 0.0

        # Later stages start with a little more power so stage select stays fair.
        self.player = Player(W / 2.0, H - 10.0, power=1.0 + 0.5 * (stage.id - 1))
        self.bullets: list[Bullet] = []
        self.enemies: list[Enemy] = []
        self.shots: list[Shot] = []
        self.items: list[Item] = []
        self.particles: list[Particle] = []
        self.max_bullets = 1300

        self.events, self.boss_spec = stage.build()
        self.events.sort(key=lambda e: e[0])
        self.events = [(float(t), fn) for t, fn in self.events]
        self.ev_i = 0

        self.boss: Enemy | None = None
        self.banner: dict | None = None
        self.toasts: list[dict] = []
        self.clear_line = ""
        self.clear_shown = False
        self.shake = 0.0
        self.red_flash = 0.0
        self.held: dict[str, float] = {}
        self.bomb_t = 0.0
        self.bomb_fx = 0.0
        self.boss_drop_t = 0.0
        self.boss_clear_pending = False
        self.focus_toggle_preview = 0.0
        self.dialog_chars = 0.0
        self.paused_once = False

    # ------------------------------------------------------------------ bounds
    def set_bounds(self, W: int, H: int) -> None:
        if W == self.W and H == self.H:
            return
        sx, sy = W / max(1, self.W), H / max(1, self.H)
        self.W, self.H = W, H
        self.bg = Background(W, H, self.theme, seed=100 + self.stage.id)
        self.bg.t = self.time
        for b in self.bullets:
            b.x *= sx
            b.y *= sy
            b.vx *= sx
            b.vy *= sy
        for e in self.enemies:
            e.x *= sx
            e.y *= sy
        for s in self.shots:
            s.x *= sx
            s.y *= sy
        for it in self.items:
            it.x *= sx
            it.y *= sy
        p = self.player
        p.x = min(max(p.x * sx, 2.0), W - 3.0)
        p.y = min(max(p.y * sy, H * 0.4), H - 5.0)

    # ------------------------------------------------------------- entity spawn
    def spawn_fairy(self, sprite_key: str, x: float, y: float, hp: float, path, shoot=None,
                    score: int = 500, drops: tuple[str, ...] = (), r: float = 3.0,
                    phase: str = "in", name: str = "Фея") -> Enemy:
        e = Enemy(
            x=x, y=y, sprite=SPRITES[sprite_key], hp=hp, max_hp=hp, score=score,
            drops=tuple(drops), path=path, shoot=shoot, phase=phase, r=r,
            seed=self.rng.uniform(0, TAU), name=name, kind="fairy",
        )
        self.enemies.append(e)
        return e

    def spawn_midboss(self, sprite_key: str, name: str, hp: float, path, shoot=None,
                      score: int = 5000, drops: tuple[str, ...] = (), r: float = 4.5) -> Enemy:
        e = Enemy(
            x=self.W / 2.0, y=-6.0, sprite=SPRITES[sprite_key], hp=hp, max_hp=hp, score=score,
            drops=tuple(drops), path=path, shoot=shoot, phase="in", r=r,
            seed=self.rng.uniform(0, TAU), name=name, kind="midboss", is_midboss=True,
            max_hp0=hp,
        )
        self.enemies.append(e)
        self.set_banner("midboss", name, "Мини-босс", "gold", 2.0)
        return e

    def start_boss(self, spec: BossSpec) -> None:
        self.boss_spec = spec
        sprite = SPRITES[spec.sprite].scaled(2)
        boss = Enemy(
            x=self.W / 2.0, y=-16.0, sprite=sprite, hp=1, max_hp=1, score=0, path=None,
            shoot=None, r=6.5, name=spec.name, title=spec.title, boss=True, kind="boss",
            state="entering", invulnerable=True, phase=-1,
        )
        self.boss = boss
        self.enemies.append(boss)
        self.set_banner("boss", spec.name, spec.title, spec.color, 2.2)
        self.boss_clear_pending = False

    def set_banner(self, kind: str, title: str, sub: str = "", color: str = "ice", dur: float = 2.0) -> None:
        self.banner = {
            "kind": kind, "title": title, "sub": sub, "color": color,
            "t": 0.0, "dur": dur,
        }

    def add_toast(self, text: str, color: int = GOLD, dur: float = 2.4) -> None:
        self.toasts.append({"text": text, "color": color, "t": 0.0, "dur": dur})
        if len(self.toasts) > 4:
            self.toasts.pop(0)

    def start_phase(self, i: int) -> None:
        assert self.boss is not None and self.boss_spec is not None
        boss, spec = self.boss, self.boss_spec
        if not (0 <= i < len(spec.phases)):
            # Safety net: never leave the player in an unwinnable state.
            boss.state = "dying"
            boss.boss_t = 0.0
            boss.invulnerable = True
            self.boss_drop_t = 0.2
            return
        phase = spec.phases[i]
        boss.phase_no = i
        boss.state = "active"
        boss.boss_t = 0.0
        boss.hp = phase.hp
        boss.max_hp = phase.hp
        boss.invulnerable = False
        boss.st = {}
        boss.wp_i = 0
        boss.wp_t = 0.0
        boss.phase_no_miss = True
        if phase.spell:
            self.spells_seen += 1
            self.set_banner("spell", phase.name, "SPELL CARD", _phase_color(phase, spec), 2.3)
        else:
            self.set_banner("phase", phase.name, "АТАКА", _phase_color(phase, spec), 1.7)

    # ---------------------------------------------------------------- effects
    def explode(self, x: float, y: float, color: int, n: int = 14, speed: float = 46.0,
                ring_r: float = 11.0, life: float = 0.42) -> None:
        self.particles.append(Particle("ring", x, y, life=0.34, max_life=0.34, color=color, r0=1.5, r1=ring_r))
        for _ in range(n):
            a = self.rng.uniform(0, TAU)
            sp = self.rng.uniform(0.25, 1.0) * speed
            c = lerp(color, WHITE, self.rng.uniform(0.0, 0.55))
            self.particles.append(Particle(
                "spark", x, y, math.cos(a) * sp, math.sin(a) * sp,
                life=self.rng.uniform(0.3, life + 0.2), max_life=life + 0.2, color=c,
                size=1 if self.rng.random() < 0.65 else 2,
            ))

    def spark(self, x: float, y: float, color: int, n: int = 4, speed: float = 28.0) -> None:
        for _ in range(n):
            a = self.rng.uniform(0, TAU)
            sp = self.rng.uniform(0.3, 1.0) * speed
            self.particles.append(Particle(
                "spark", x, y, math.cos(a) * sp, math.sin(a) * sp,
                life=self.rng.uniform(0.18, 0.34), max_life=0.34, color=lerp(color, WHITE, 0.4), size=1,
            ))

    def cancel_bullets(self, to_items: bool = False) -> int:
        count = len(self.bullets)
        for b in self.bullets:
            if len(self.particles) < 400:
                c = b.palette()[1]
                self.particles.append(Particle(
                    "spark", b.x, b.y, self.rng.uniform(-8, 8), self.rng.uniform(-8, 8),
                    life=0.28, max_life=0.28, color=lerp(c, WHITE, 0.35), size=1,
                ))
        self.bullets.clear()
        if to_items and count:
            self.score += count * 20
        return count

    def spawn_item(self, x: float, y: float, kind: str = "power") -> None:
        if len(self.items) > 90:
            return
        self.items.append(Item(
            x=x, y=y, kind=kind, vx=self.rng.uniform(-18, 18), vy=self.rng.uniform(-26, -6),
            phase=self.rng.uniform(0, TAU),
        ))

    # ------------------------------------------------------------------ update
    def update(self, dt: float, keys: list[str] | None = None) -> None:
        keys = normalize_keys(keys or [])
        dt = min(dt, 0.12)
        if dt <= 0:
            return
        steps = max(1, int(math.ceil(dt / STEP)))
        sub = dt / steps
        for i in range(steps):
            self._step(sub, keys if i == 0 else [])
        self.focus_toggle_preview = max(0.0, self.focus_toggle_preview - dt)

    def _step(self, dt: float, keys: list[str]) -> None:
        self.time += dt
        self.bg.update(dt)

        # --- key tracking (auto-repeat friendly) ---------------------------
        # Terminals report key presses and auto-repeats, but not releases, so a
        # direction stays "held" for HOLD_TIME after its last event.  Pressing
        # the opposite direction releases the stale one immediately, otherwise
        # reversing direction would stall for the whole hold window.
        for k in ("left", "right", "up", "down"):
            if k in keys:
                self.held[k] = HOLD_TIME
                opp = {"left": "right", "right": "left", "up": "down", "down": "up"}[k]
                self.held.pop(opp, None)
        for k in list(self.held):
            self.held[k] -= dt
            if self.held[k] <= 0:
                del self.held[k]

        if self.state == "play":
            self._handle_action_keys(keys)
            self._update_timeline()
            self._update_player(dt)
            self._update_boss(dt)
            self._update_enemies(dt)
            self._update_shots(dt)
            self._update_bullets(dt)
            self._update_items(dt)
            self._update_particles(dt)
            self._update_bomb(dt)
            self._check_game_state()
        else:
            self.state_t += dt
            self._update_boss_dead(dt)
            self._update_bullets(dt)
            self._update_items(dt)
            self._update_particles(dt)
            self.player.invuln = max(0.0, self.player.invuln - dt)

        if self.banner is not None:
            self.banner["t"] += dt
            if self.banner["t"] >= self.banner["dur"]:
                self.banner = None
        for tst in self.toasts:
            tst["t"] += dt
        self.toasts = [t for t in self.toasts if t["t"] < t["dur"]]
        self.shake = max(0.0, self.shake - dt * 3.0)
        self.red_flash = max(0.0, self.red_flash - dt * 2.6)

    def _handle_action_keys(self, keys: list[str]) -> None:
        boss = self.boss
        if boss is not None and boss.state == "dialog":
            if any(k in keys for k in ("enter", "space", "z", "x")):
                boss.boss_t = max(boss.boss_t, self._dialog_duration())
            return
        if "z" in keys or "space" in keys:
            self.player.focus = not self.player.focus
            self.focus_toggle_preview = 0.25
        if "x" in keys or "b" in keys:
            self.use_bomb()

    def _dialog_duration(self) -> float:
        return 3.4

    def _update_timeline(self) -> None:
        while self.ev_i < len(self.events) and self.events[self.ev_i][0] <= self.time:
            _, fn = self.events[self.ev_i]
            self.ev_i += 1
            fn(self)

    # --- player ------------------------------------------------------------
    def _update_player(self, dt: float) -> None:
        p = self.player
        p.invuln = max(0.0, p.invuln - dt)
        p.hit_flash = max(0.0, p.hit_flash - dt)
        p.option_ang += dt * 3.2
        if p.dead:
            p.respawn_t -= dt
            if p.respawn_t <= 0:
                if p.lives > 0:
                    p.dead = False
                    p.x = self.W / 2.0
                    p.y = self.H - 10.0
                    p.invuln = 2.6
                    p.power = max(1.0, p.power - 0.5)
                    self.cancel_bullets()
                    self.explode(p.x, p.y, PINK, n=18, ring_r=26, speed=50)
                else:
                    self.state = "game_over"
                    self.state_t = 0.0
            return

        boss_dialog = self.boss is not None and self.boss.state in ("dialog", "entering")
        if not boss_dialog and self.state == "play":
            spd = 17.0 if p.focus else 39.0
            dx = (1 if self.held.get("right", 0) > 0 else 0) - (1 if self.held.get("left", 0) > 0 else 0)
            dy = (1 if self.held.get("down", 0) > 0 else 0) - (1 if self.held.get("up", 0) > 0 else 0)
            if dx and dy:
                dx *= 0.7071
                dy *= 0.7071
            p.x += dx * spd * dt
            p.y += dy * spd * dt
            p.x = min(max(p.x, 3.0), self.W - 4.0)
            p.y = min(max(p.y, self.H * 0.42), self.H - 5.0)
            # fire
            p.fire_t -= dt
            if p.fire_t <= 0:
                p.fire_t += 0.085
                if p.fire_t < 0:
                    p.fire_t = 0.085
                self._fire_shots()

        # collisions with bullets
        if p.invuln <= 0 and not p.dead:
            for b in self.bullets:
                if b.gentle:
                    continue
                ddx, ddy = b.x - p.x, b.y - p.y
                d2 = ddx * ddx + ddy * ddy
                if d2 < (b.r + HIT_R) ** 2:
                    self._player_hit()
                    break
                elif d2 < GRAZE_R * GRAZE_R and not b.grazed:
                    b.grazed = True
                    self.graze += 1
                    self.score += 50
                    if self.graze % 3 == 0:
                        self.spark(p.x + ddx * 0.5, p.y + ddy * 0.5, b.palette()[3], n=2, speed=18)

    def _fire_shots(self) -> None:
        p = self.player
        lvl = max(1, min(4, int(p.power + 1e-6)))
        speed = 128.0
        for ox, ang in SHOT_LEVELS[lvl]:
            self.shots.append(Shot(
                x=p.x + ox, y=p.y - 8.0,
                vx=math.sin(ang) * speed, vy=-math.cos(ang) * speed, damage=1.0,
            ))

    def _player_hit(self) -> None:
        p = self.player
        if p.invuln > 0 or p.dead or self.state != "play":
            return
        p.lives -= 1
        self.hits += 1
        p.dead = True
        p.respawn_t = 1.15
        p.invuln = 1.5
        self.shake = 1.0
        self.red_flash = 1.0
        if self.boss is not None and self.boss.state == "active":
            self.boss.phase_no_miss = False
        self.explode(p.x, p.y, RED, n=30, ring_r=22, speed=64, life=0.7)
        for b in self.bullets:
            if math.hypot(b.x - p.x, b.y - p.y) < 26:
                b.arm = 1  # marker
        self.bullets = [b for b in self.bullets if not getattr(b, "arm", 0)]
        self.add_toast("ПОПАДАНИЕ!", RED, 1.6)

    def use_bomb(self) -> None:
        p = self.player
        if self.state != "play" or p.dead or self.bomb_t > 0 or p.bombs <= 0:
            return
        p.bombs -= 1
        self.bombs_used += 1
        self.bomb_t = 2.3
        self.bomb_fx = 1.0
        p.invuln = max(p.invuln, 2.6)
        if self.boss is not None and self.boss.state == "active":
            self.boss.phase_no_miss = False
        self.cancel_bullets(to_items=True)
        self.shake = 0.8
        for e in self.enemies:
            if e.boss:
                if e.state == "active" and not e.invulnerable:
                    e.hp -= 55.0
                    e.hit_flash = 0.4
            elif not e.invulnerable and not e.leaving:
                e.hp -= 45.0
                e.hit_flash = 0.3
        self.explode(p.x, p.y, PINK, n=42, ring_r=34, speed=86, life=0.9)
        self.add_toast("БОМБА!", PINK, 1.6)

    def _update_bomb(self, dt: float) -> None:
        if self.bomb_t > 0:
            self.bomb_t -= dt
        if self.bomb_fx > 0:
            self.bomb_fx = max(0.0, self.bomb_fx - dt / 0.95)

    # --- enemies -----------------------------------------------------------
    def _update_enemies(self, dt: float) -> None:
        W, H = self.W, self.H
        alive: list[Enemy] = []
        for e in self.enemies:
            if e.boss:
                alive.append(e)
                continue
            e.age += dt
            e.hit_flash = max(0.0, e.hit_flash - dt)
            if e.path is not None:
                e.path(self, e, dt)
            if e.leaving:
                continue
            if e.x < -18 or e.x > W + 18 or e.y < -24 or e.y > H + 18:
                continue
            if e.shoot is not None and e.phase != "in" and e.phase != "out":
                if 1.0 <= e.x <= W - 1.0 and e.y > -2.0:
                    e.shoot(self, e, dt)
            if e.hp <= 0:
                e.dead = True
                self._on_enemy_killed(e)
                continue
            alive.append(e)
        self.enemies = alive

    def _on_enemy_killed(self, e: Enemy) -> None:
        self.score += e.score
        pal = PALETTES.get("gold")
        col = pal[1] if pal else GOLD
        if e.is_midboss:
            self.explode(e.x, e.y, col, n=42, ring_r=34, speed=76, life=0.9)
            self.cancel_bullets(to_items=True)
            self.add_toast(f"Мини-босс повержен!  +{e.score}", GOLD, 2.6)
            self.shake = 0.7
        else:
            self.explode(e.x, e.y, col, n=10, ring_r=9, speed=36)
            self.score += 100
        for kind in e.drops:
            self.spawn_item(e.x, e.y, kind)

    # --- boss --------------------------------------------------------------
    def _update_boss(self, dt: float) -> None:
        boss = self.boss
        spec = self.boss_spec
        if boss is None or spec is None:
            return
        boss.age += dt
        boss.hit_flash = max(0.0, boss.hit_flash - dt)
        st = boss.state
        if st == "entering":
            boss.boss_t += dt
            boss.invulnerable = True
            k = min(1.0, boss.boss_t / spec.entrance_time)
            k = k * k * (3 - 2 * k)
            boss.y = -16.0 + (self.H * 0.2 + 16.0) * k
            boss.x = self.W / 2.0
            if boss.boss_t >= spec.entrance_time:
                boss.state = "dialog"
                boss.boss_t = 0.0
                self.set_banner("dialog", spec.name, spec.title, spec.color, 3.4)
        elif st == "dialog":
            boss.boss_t += dt
            boss.y = self.H * 0.2 + math.sin(boss.boss_t * 1.8) * 1.2
            if boss.boss_t >= self._dialog_duration():
                self.start_phase(0)
        elif st == "active":
            boss.boss_t += dt
            boss.invulnerable = False
            self._move_boss(boss, dt)
            phase = spec.phases[boss.phase_no]
            phase.pattern(self, boss, boss.boss_t, dt)
            if boss.hp <= 0 or boss.boss_t >= phase.time_limit:
                defeated = boss.hp <= 0
                self._end_phase(boss, phase, defeated)
        elif st == "phase_end":
            boss.boss_t += dt
            boss.y += math.sin(boss.boss_t * 6) * 0.05
            if boss.boss_t >= 1.15:
                self.start_phase(boss.phase_no + 1)
        elif st == "dying":
            boss.boss_t += dt
            boss.x += (self.W / 2.0 - boss.x) * min(1.0, dt * 4)
            boss.y += (self.H * 0.22 - boss.y) * min(1.0, dt * 4)
            self.boss_drop_t -= dt
            if self.boss_drop_t <= 0:
                self.boss_drop_t = 0.13
                ox, oy = self.rng.uniform(-8, 8), self.rng.uniform(-8, 8)
                col = PALETTES.get("white", (WHITE, WHITE, WHITE, WHITE))[1]
                self.explode(boss.x + ox, boss.y + oy, _col(spec.color), n=10, ring_r=10, speed=36, life=0.5)
                self.particles.append(Particle("ring", boss.x + ox, boss.y + oy, life=0.35, max_life=0.35, color=WHITE, r0=1, r1=13))
            if boss.boss_t >= 1.9:
                self._finish_boss(boss)
        elif st == "dead":
            boss.clear_t += dt
            boss.y = self.H * 0.22
            if boss.clear_t >= 3.2 and self.state == "play":
                self.state = "stage_clear"
                self.state_t = 0.0
                self.clear_line = spec.clear_line

    def _move_boss(self, boss: Enemy, dt: float) -> None:
        spec = self.boss_spec
        assert spec is not None
        phase = spec.phases[boss.phase_no]
        wps = phase.waypoints or [(0.5, 0.22)]
        boss.wp_t += dt
        tx = wps[boss.wp_i % len(wps)][0] * self.W
        ty = wps[boss.wp_i % len(wps)][1] * self.H
        dx, dy = tx - boss.x, ty - boss.y
        k = min(1.0, dt * 2.6)
        boss.x += dx * k
        boss.y += dy * k
        if boss.wp_t >= 2.7 or (abs(dx) + abs(dy) < 2.5 and boss.wp_t > 0.6):
            boss.wp_i = (boss.wp_i + 1) % len(wps)
            boss.wp_t = 0.0

    def _end_phase(self, boss: Enemy, phase: BossPhase, defeated: bool) -> None:
        spec = self.boss_spec
        assert spec is not None
        col = _col(_phase_color(phase, spec))
        cleared = self.cancel_bullets(to_items=True)
        self.explode(boss.x, boss.y, col, n=26, ring_r=26, speed=64, life=0.6)
        self.score += cleared * 10 + (3000 if defeated else 1000)
        if phase.spell and defeated and boss.phase_no_miss:
            self.captured += 1
            self.score += phase.bonus
            self.add_toast(f"Spell Card взята!  +{phase.bonus}", GOLD, 3.0)
        elif phase.spell and defeated:
            self.add_toast("Spell Card провалена", DIM, 2.2)
        elif phase.spell:
            self.add_toast("Spell Card провалена: время вышло", DIM, 2.4)
        is_last = boss.phase_no >= len(spec.phases) - 1
        if is_last:
            # Whether beaten or timed out, the last phase ends the boss fight:
            # a timeout lets the boss retreat without the defeat bonus.
            if not defeated:
                self.add_toast("Время вышло — босс отступает", DIM, 3.0)
            boss.state = "dying"
            boss.boss_t = 0.0
            boss.invulnerable = True
            boss.hp = 0
            self.boss_drop_t = 0.2
            self.shake = 1.0
        else:
            boss.state = "phase_end"
            boss.boss_t = 0.0
            boss.invulnerable = True
            boss.hp = 0

    def _finish_boss(self, boss: Enemy) -> None:
        spec = self.boss_spec
        assert spec is not None
        self.cancel_bullets(to_items=True)
        self.explode(boss.x, boss.y, WHITE, n=56, ring_r=46, speed=96, life=1.1)
        self.shake = 1.0
        clear_bonus = 20000 + self.stage.id * 10000
        self.score += clear_bonus
        self.add_toast(f"Стадия пройдена!  +{clear_bonus}", GOLD, 3.4)
        for i in range(spec.drop_count):
            kind = "power" if i % 2 == 0 else "point"
            self.spawn_item(boss.x + self.rng.uniform(-8, 8), boss.y + self.rng.uniform(-6, 6), kind)
        boss.state = "dead"
        boss.clear_t = 0.0
        boss.boss_t = 0.0
        boss.invulnerable = True
        self.clear_line = spec.clear_line
        self.set_banner("clear", spec.name, spec.clear_line, spec.color, 3.2)

    def _update_boss_dead(self, dt: float) -> None:
        boss = self.boss
        if boss is not None and boss.state == "dead":
            boss.clear_t += dt
            boss.y = self.H * 0.22 + math.sin(self.time * 1.6) * 1.5
            if boss.clear_t >= 3.2 and self.state == "play":
                self.state = "stage_clear"
                self.state_t = 0.0

    def _check_game_state(self) -> None:
        pass

    # --- shots -------------------------------------------------------------
    def _update_shots(self, dt: float) -> None:
        alive: list[Shot] = []
        for s in self.shots:
            s.age += dt
            s.x += s.vx * dt
            s.y += s.vy * dt
            if s.y < -8 or s.x < -6 or s.x > self.W + 6:
                continue
            hit = False
            for e in self.enemies:
                if e.leaving or e.invulnerable or e.dead:
                    continue
                if e.boss and e.state != "active":
                    continue
                dx, dy = e.x - s.x, e.y - s.y
                if dx * dx + dy * dy <= e.r * e.r:
                    was_boss = e.boss
                    if was_boss:
                        # limit damage so one bullet cannot skip multiple phases
                        dmg = min(s.damage, max(0.0, e.hp))
                        e.hp -= dmg
                    else:
                        e.hp -= s.damage
                    e.hit_flash = 0.13
                    if not was_boss:
                        self.score += 10
                    self.spark(s.x, s.y, _col(self.boss_spec.color) if e.boss and self.boss_spec else PINK, n=1, speed=18)
                    hit = True
                    break
            if not hit:
                alive.append(s)
        self.shots = alive

    # --- bullets -----------------------------------------------------------
    def _update_bullets(self, dt: float) -> None:
        W, H = self.W, self.H
        alive: list[Bullet] = []
        for b in self.bullets:
            b.update(dt)
            if b.x < -7 or b.x > W + 7 or b.y < -7 or b.y > H + 7:
                continue
            alive.append(b)
        self.bullets = alive

    # --- items -------------------------------------------------------------
    def _update_items(self, dt: float) -> None:
        p = self.player
        alive: list[Item] = []
        for it in self.items:
            it.age += dt
            if it.age < 0.55:
                it.vy = min(34.0, it.vy + 130.0 * dt)
                it.vx *= max(0.0, 1.0 - 2.2 * dt)
                it.x += it.vx * dt
                it.y += it.vy * dt
            else:
                it.y += 24.0 * dt
                it.x += math.sin(it.age * 2.6 + it.phase) * 8.0 * dt
            it.y = max(it.y, 1.0)
            if not p.dead and self.state == "play":
                dx, dy = p.x - it.x, p.y - it.y
                d = math.hypot(dx, dy)
                if d < 26:
                    # magnet
                    it.x += dx / max(d, 0.1) * 70 * dt
                    it.y += dy / max(d, 0.1) * 70 * dt
                if d < 4.0:
                    self._collect(it)
                    continue
            if it.y > self.H + 5:
                continue
            alive.append(it)
        self.items = alive

    def _collect(self, it: Item) -> None:
        p = self.player
        if it.kind == "power":
            before = int(p.power + 1e-6)
            p.power = min(4.0, p.power + 0.34)
            self.score += 100
            if int(p.power + 1e-6) > before:
                self.add_toast(f"Сила {int(p.power)}!", GOLD, 1.6)
                self.explode(p.x, p.y, GOLD, n=8, ring_r=10, speed=30)
        else:
            self.score += 500 + self.stage.id * 250
        self.spark(it.x, it.y, GOLD if it.kind == "power" else PINK, n=2, speed=18)
        it.dead = True

    # --- particles ---------------------------------------------------------
    def _update_particles(self, dt: float) -> None:
        alive: list[Particle] = []
        for pt in self.particles:
            pt.life -= dt
            if pt.life <= 0:
                continue
            if pt.kind == "spark":
                pt.x += pt.vx * dt
                pt.y += pt.vy * dt
                pt.vx *= max(0.0, 1.0 - pt.drag * dt)
                pt.vy *= max(0.0, 1.0 - pt.drag * dt)
            alive.append(pt)
        self.particles = alive

    # ==================================================================
    # Rendering
    # ==================================================================
    def render(self, scr, side_x: int) -> None:
        W, H = self.W, self.H
        scr.clear(PANEL)
        self.bg.draw(scr, 0, 0)
        ox = oy = 0
        if self.shake > 0:
            ox = self.rng.choice((-1, 0, 1))
            oy = self.rng.choice((-1, 0, 1))

        # items
        for it in self.items:
            self._draw_item(scr, it, ox, oy)

        # enemies
        for e in self.enemies:
            if e.boss:
                self._draw_boss_aura(scr, e, ox, oy)
        for e in self.enemies:
            self._draw_enemy(scr, e, ox, oy)

        # player shots
        for s in self.shots:
            self._draw_shot(scr, s, ox, oy)

        # player
        self._draw_player(scr, ox, oy)

        # bullets on top
        for b in self.bullets:
            draw_bullet(scr, b, ox, oy)

        # particles
        for pt in self.particles:
            self._draw_particle(scr, pt, ox, oy)

        # bomb shockwave
        if self.bomb_fx > 0:
            r = (1.0 - self.bomb_fx) * (W * 0.85)
            col = PINK if self.bomb_fx > 0.5 else CYAN
            scr.circle(self.player.x + ox, self.player.y + oy, r, col, alpha=0.55 * self.bomb_fx, soft=5.0)
            scr.circle(self.player.x + ox, self.player.y + oy, r * 0.72, WHITE, alpha=0.3 * self.bomb_fx, soft=3.0)

        # red damage vignette
        if self.red_flash > 0:
            scr.fill_rect_blend(0, 0, W, H, RED, 0.16 * self.red_flash)

        # --- overlays ------------------------------------------------------
        self._draw_overlays(scr)

        # sidebar
        self.render_sidebar(scr, side_x)

    def _draw_item(self, scr, it: Item, ox: int, oy: int) -> None:
        x, y = int(round(it.x)) + ox, int(round(it.y)) + oy
        if it.kind == "power":
            # red square gem with white "P"-like highlight
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                scr.add(x + dx, y + dy, RED, 0.75)
            scr.set(x, y, 0xFF8A9A)
            scr.set(x, y - 1, WHITE)
            scr.add(x, y - 2, RED, 0.45)
            scr.add(x + 2, y, RED, 0.3)
            scr.add(x - 2, y, RED, 0.3)
        else:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                scr.add(x + dx, y + dy, BLUE_ITEM, 0.75)
            scr.set(x, y, 0xBFE4FF)
            scr.add(x, y - 2, BLUE_ITEM, 0.4)

    def _draw_enemy(self, scr, e: Enemy, ox: int, oy: int) -> None:
        if e.boss:
            if e.state == "dead" and e.clear_t > 0.5:
                return
            bob = math.sin(e.age * 2.1) * 1.5
            flash = 0.0
            if e.hit_flash > 0:
                flash = min(0.22, e.hit_flash * 1.8)  # keep the boss readable under constant fire
            if e.state == "dying":
                flash = 0.25 + 0.2 * math.sin(e.age * 40)
            elif e.invulnerable and e.state in ("entering", "phase_end"):
                flash = 0.10 + 0.10 * math.sin(e.age * 18)
            e.sprite.draw_centered(scr, e.x + ox, e.y + bob + oy, flash=flash)
            return
        bob = math.sin(e.age * 4.0 + e.seed) * 1.0
        flash = 0.0
        if e.hit_flash > 0:
            flash = e.hit_flash / 0.13
        e.sprite.draw_centered(scr, e.x + ox, e.y + bob + oy, flash=flash)

    def _draw_boss_aura(self, scr, e: Enemy, ox: int, oy: int) -> None:
        if e.state not in ("active", "phase_end", "dialog", "entering", "dying"):
            return
        spec = self.boss_spec
        accent = _col(spec.color) if spec else RED
        pulse = 0.5 + 0.5 * math.sin(self.time * 3.0)
        cx, cy = e.x + ox, e.y + oy
        scr.circle(cx, cy, 20.0 + pulse * 2.5, accent, alpha=0.10 + 0.05 * pulse, soft=10.0)
        # rotating rim dots
        if e.state == "active":
            for i in range(4):
                a = self.time * 1.3 + i * TAU / 4
                px, py = cx + math.cos(a) * 23, cy + math.sin(a) * 23 * 0.5
                scr.add(int(px), int(py), accent, 0.85)
                scr.add(int(px) + 1, int(py), accent, 0.35)
                scr.add(int(px), int(py) + 1, accent, 0.35)
                scr.add(int(px) - 1, int(py), accent, 0.2)

    def _draw_shot(self, scr, s: Shot, ox: int, oy: int) -> None:
        x, y = int(round(s.x)) + ox, int(round(s.y)) + oy
        # red-white ofuda-like shot
        scr.add(x, y - 3, RED, 0.5)
        scr.add(x, y + 3, RED, 0.35)
        scr.set(x, y, WHITE)
        scr.set(x, y - 1, 0xFFC2CF)
        scr.set(x, y + 1, 0xFF6B86)
        scr.set(x, y + 2, 0xE23B57)
        if s.age < 0.5:
            scr.set(x, y - 2, 0xFFE0E8)

    def _draw_player(self, scr, ox: int, oy: int) -> None:
        p = self.player
        if p.dead:
            return
        px, py = p.x + ox, p.y + oy
        blink = p.invuln > 0 and int(p.invuln * 18) % 2 == 0
        # options
        if p.power >= 2.0:
            n_opt = 1 if p.power < 3.0 else 2 if p.power < 4.0 else 3
            for i in range(n_opt):
                a = p.option_ang + i * TAU / max(1, n_opt)
                ox2 = px + math.cos(a) * 9.0
                oy2 = py - 2.0 + math.sin(a) * 2.8
                ix, iy = int(round(ox2)), int(round(oy2))
                scr.add(ix, iy, RED, 0.6)
                scr.set(ix, iy, WHITE)
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    scr.set(ix + dx, iy + dy, 0xFF6B86)
                scr.add(ix + 1, iy + 1, RED, 0.5)
                scr.add(ix - 1, iy + 1, RED, 0.5)
        if not blink:
            REIMU.draw(scr, px - 5, py - 7, flash=p.hit_flash)
        # hitbox marker + focus ring
        hx_, hy_ = int(round(px)), int(round(py))
        if p.focus:
            for i in range(8):
                a = self.time * 2.4 + i * TAU / 8
                dotx, doty = int(round(px + math.cos(a) * 3.6)), int(round(py + math.sin(a) * 3.6))
                scr.set(dotx, doty, lerp(RED, WHITE, 0.55))
                scr.add(dotx, doty - 1, RED, 0.5)
                scr.add(dotx, doty + 1, RED, 0.5)
            scr.circle(px, py, 1.8, RED, alpha=0.5, soft=1.5)
        scr.set(hx_, hy_, WHITE)
        scr.set(hx_ + 1, hy_, 0xFF6B86)
        scr.set(hx_, hy_ + 1, 0xFF6B86)
        scr.set(hx_ + 1, hy_ + 1, RED)

    def _draw_particle(self, scr, pt: Particle, ox: int, oy: int) -> None:
        k = max(0.0, pt.life / pt.max_life)
        if pt.kind == "spark":
            x, y = int(round(pt.x)) + ox, int(round(pt.y)) + oy
            c = scale(pt.color, 0.35 + 0.65 * k)
            scr.add(x, y, c, 1.0)
            if pt.size >= 2 or k > 0.7:
                scr.add(x + 1, y, c, 0.45 * k)
                scr.add(x, y + 1, c, 0.45 * k)
                scr.add(x - 1, y, c, 0.25 * k)
                scr.add(x, y - 1, c, 0.25 * k)
        elif pt.kind == "ring":
            r = pt.r0 + (pt.r1 - pt.r0) * (1.0 - k)
            scr.circle(pt.x + ox, pt.y + oy, r, pt.color, alpha=0.75 * k + 0.1, soft=2.2)

    # --- overlays ------------------------------------------------------------
    def _draw_box_px(self, scr, x: int, y_row: int, w: int, h_rows: int, bg: int, accent: int) -> None:
        """Opaque pixel box with a double pixel border (row coordinates in cells)."""
        x = max(0, x)
        w = min(w, scr.cols - x)
        scr.fill_rect(x, y_row * 2, w, h_rows * 2, bg)
        scr.outline_rect(x, y_row * 2, w, h_rows * 2, accent)
        scr.outline_rect(x + 1, y_row * 2 + 1, w - 2, h_rows * 2 - 2, scale(accent, 0.32))

    def _draw_overlays(self, scr) -> None:
        W, R = self.W, scr.rows
        # toasts (top-left)
        ty = 1
        for tst in self.toasts[:3]:
            a = min(1.0, tst["t"] / 0.15, (tst["dur"] - tst["t"]) / 0.35)
            txt = tst["text"]
            w = min(W - 2, len(txt) + 4)
            scr.fill_rect(1, ty * 2, w, 2, 0x080714)
            scr.fill_rect(1, ty * 2, 1, 2, scale(tst["color"], 0.3 + 0.7 * a))
            scr.text(2, ty, txt[: w - 3], tst["color"], 0x080714)
            ty += 1

        boss = self.boss
        # dialogue box (bottom)
        if boss is not None and boss.state == "dialog" and self.boss_spec is not None:
            spec = self.boss_spec
            accent = _col(spec.color)
            bw = W - 4
            lines = wrap_text(spec.line, bw - 4)
            bh = len(lines) + 3
            by = R - bh - 1
            self._draw_box_px(scr, 2, by, bw, bh, 0x090817, accent)
            scr.text(4, by + 1, spec.name, accent, 0x090817)
            scr.text_right(2 + bw - 2, by + 1, spec.title, DIM, 0x090817)
            for i, ln in enumerate(lines):
                scr.text(4, by + 2 + i, ln, TEXT, 0x090817)
            hint = "Enter / Z — продолжить"
            if bh >= 4 and len(lines) + 3 > 4:
                pass
            scr.text(4, by + bh - 1, "", DIM, 0x090817)
            return

        # banners
        if self.banner is not None:
            b = self.banner
            if b["kind"] == "dialog":
                pass  # handled by dialogue box
            elif b["kind"] == "spell" or b["kind"] == "phase":
                self._draw_center_banner(scr, b, y=2)
            elif b["kind"] == "boss":
                self._draw_center_banner(scr, b, y=max(2, min(5, R // 6)))
            elif b["kind"] == "midboss":
                pass  # sidebar shows mid-boss; keep the playfield clear
            elif b["kind"] == "clear":
                # bottom dialogue-style box
                spec = self.boss_spec
                accent = _col(spec.color) if spec else GOLD
                bw = W - 4
                lines = wrap_text(b["sub"], bw - 4)
                bh = len(lines) + 3
                by = R - bh - 1
                self._draw_box_px(scr, 2, by, bw, bh, 0x090817, accent)
                scr.text(4, by + 1, b["title"], accent, 0x090817)
                scr.text_right(2 + bw - 2, by + 1, "ПОБЕДА", GOLD, 0x090817)
                for i, ln in enumerate(lines):
                    scr.text(4, by + 2 + i, ln, TEXT, 0x090817)

    def _draw_center_banner(self, scr, b: dict, y: int = 2) -> None:
        W = self.W
        accent = _col(b["color"])
        bw = min(W - 4, max(30, len(b["title"]) + 6, len(b["sub"]) + 8))
        bw = min(bw, W - 2)
        lines = wrap_text(b["title"], bw - 4)
        sub = b["sub"]
        h = len(lines) + 2
        x = max(1, (W - bw) // 2)
        # fade in / out slightly with alpha on border colour
        age, dur = b["t"], b["dur"]
        k = min(1.0, age / 0.18, (dur - age) / 0.25)
        bg = lerp(0x070612, 0x0B0A1C, max(0.0, k))
        self._draw_box_px(scr, x, y, bw, h, bg, accent)
        if sub:
            scr.text(x + 3, y, f" {sub} ", GOLD if b["kind"] == "spell" else DIM, bg)
        row = y + 1
        for ln in lines:
            lx = x + max(2, (bw - len(ln)) // 2)
            scr.text(lx, row, ln, lerp(accent, WHITE, 0.35), bg)
            row += 1

    # --- sidebar -------------------------------------------------------------
    def render_sidebar(self, scr, x0: int) -> None:
        sw = scr.cols - x0
        R = scr.rows
        if sw < 12:
            return
        x = x0 + 1
        tw = sw - 2
        accent = self.accent
        stage = self.stage
        p = self.player
        # wipe anything that may have bled over from the playfield (sprites near the right edge)
        scr.fill_rect(x0 - 1, 0, scr.cols - (x0 - 1), scr.h, PANEL)
        # separator
        for cy in range(R):
            scr.text(x0 - 1, cy, "│", BORDER, PANEL)
        # subtle top glow strip on the panel
        scr.fill_rect(x0, 0, sw, 2, PANEL)
        scr.fill_rect(x0, 2, sw, 1, accent)
        scr.fill_rect(x0, 2, sw, 1, scale(accent, 0.25))

        scr.text(x, 0, "TOUHOU TERMINAL"[:tw], accent, PANEL)
        scr.text(x, 1, f"STAGE {stage.id}  {stage.title}"[:tw], TEXT, PANEL)

        # score
        scr.text(x, 3, "ОЧКИ", DIM, PANEL)
        scr.text_right(x + tw, 3, f"{self.score:09d}", GOLD, PANEL)
        scr.text(x, 4, "РЕКОРД", DIM, PANEL)
        hi = max(self.best_score, self.score)
        scr.text_right(x + tw, 4, f"{hi:09d}", PINK, PANEL)

        # hearts & bombs (pixel icons, 2 rows each)
        hy = 12
        for i in range(max(3, p.lives)):
            spr = HEART if i < p.lives else HEART_EMPTY
            spr.draw(scr, x + i * 6, hy)
        scr.text(x + max(3, p.lives) * 6 + 2, 6, f"x{p.lives}", TEXT, PANEL)
        sy = hy + 4
        for i in range(3):
            spr = STAR if i < p.bombs else STAR_EMPTY
            spr.draw(scr, x + i * 6, sy)
        scr.text(x + 3 * 6 + 2, 8, f"x{p.bombs}", TEXT, PANEL)

        # power
        row = 11
        scr.text(x, row, "СИЛА", DIM, PANEL)
        scr.text_right(x + tw, row, f"{p.power:.1f} / 4.0", GOLD if p.power >= 4.0 else TEXT, PANEL)
        bar_y = (row + 1) * 2
        scr.fill_rect(x, bar_y, tw, 2, 0x1B1838)
        fill_w = int(round(tw * min(1.0, p.power / 4.0)))
        if fill_w > 0:
            scr.fill_rect(x, bar_y, fill_w, 2, GOLD)
            scr.fill_rect(x, bar_y, fill_w, 1, lerp(GOLD, WHITE, 0.5))
        for i in range(1, 4):
            scr.set(x + int(tw * i / 4), bar_y, 0x0D0B1F)
            scr.set(x + int(tw * i / 4), bar_y + 1, 0x0D0B1F)
        row += 2
        scr.text(x, row, "ГРАЗ", DIM, PANEL)
        scr.text_right(x + tw, row, f"{self.graze}", CYAN, PANEL)
        row += 1
        scr.text(x, row, "─" * tw, BORDER, PANEL)
        row += 1

        # boss / midboss block
        boss = self.boss
        spec = self.boss_spec
        mid = next((e for e in self.enemies if e.is_midboss and not e.leaving), None)
        if boss is not None and spec is not None:
            phase = spec.phases[boss.phase_no] if boss.phase_no >= 0 else None
            bcol = _col(spec.color)
            if boss.state in ("active", "phase_end") and phase is not None:
                pcol = _col(_phase_color(phase, spec))
                label = "SPELL CARD" if phase.spell else "АТАКА"
                tleft = max(0.0, phase.time_limit - boss.boss_t)
                scr.text(x, row, "БОСС", DIM, PANEL)
                scr.text_right(x + tw, row, f"{tleft:4.1f}", WHITE, PANEL)
                row += 1
                scr.text(x, row, spec.name[:tw], bcol, PANEL)
                row += 1
                scr.text(x, row, spec.title[:tw], DIM, PANEL)
                row += 1
                spell_lines = wrap_text(phase.name, tw)
                for ln in spell_lines[:2]:
                    scr.text(x, row, ln, pcol, PANEL)
                    row += 1
                # hp bar
                bar_y = row * 2
                ratio = max(0.0, min(1.0, boss.hp / max(1.0, boss.max_hp)))
                scr.fill_rect(x, bar_y, tw, 3, 0x24101E)
                fw = int(round(tw * ratio))
                if fw > 0:
                    scr.fill_rect(x, bar_y, fw, 3, pcol)
                    scr.fill_rect(x, bar_y, fw, 1, lerp(pcol, WHITE, 0.55))
                for i in range(1, 10):
                    scr.set(x + int(tw * i / 10), bar_y, 0x120A18)
                    scr.set(x + int(tw * i / 10), bar_y + 1, 0x120A18)
                    scr.set(x + int(tw * i / 10), bar_y + 2, 0x120A18)
                row += 2
                scr.text(x, row, label, GOLD if phase.spell else DIM, PANEL)
                if phase.spell and not boss.phase_no_miss:
                    scr.text_right(x + tw, row, "провал", RED, PANEL)
                elif phase.spell:
                    scr.text_right(x + tw, row, "взята?", GOLD, PANEL)
                row += 1
            elif boss.state == "dead" or (boss.state == "dying"):
                scr.text(x, row, "БОСС", DIM, PANEL)
                row += 1
                scr.text(x, row, spec.name[:tw], bcol, PANEL)
                row += 1
                scr.text(x, row, "Повержен!" if boss.state == "dead" else "...", GOLD, PANEL)
                row += 1
            else:
                scr.text(x, row, "БОСС", DIM, PANEL)
                row += 1
                scr.text(x, row, spec.name[:tw], bcol, PANEL)
                row += 1
                scr.text(x, row, spec.title[:tw], DIM, PANEL)
                row += 1
                scr.text(x, row, "приближается..." if boss.state == "entering" else "диалог...", TEXT, PANEL)
                row += 1
        elif mid is not None:
            scr.text(x, row, "МИНИ-БОСС", DIM, PANEL)
            row += 1
            scr.text(x, row, mid.name[:tw], GOLD, PANEL)
            row += 1
            bar_y = row * 2
            ratio = max(0.0, min(1.0, mid.hp / max(1.0, mid.max_hp)))
            scr.fill_rect(x, bar_y, tw, 3, 0x24101E)
            fw = int(round(tw * ratio))
            if fw > 0:
                scr.fill_rect(x, bar_y, fw, 3, GOLD)
                scr.fill_rect(x, bar_y, fw, 1, lerp(GOLD, WHITE, 0.5))
            row += 2
            scr.text(x, row, "Мини-босс", DIM, PANEL)
            row += 1
        else:
            scr.text(x, row, "ВПЕРЕДИ", DIM, PANEL)
            row += 1
            scr.text(x, row, stage.boss_name[:tw], _col(stage.boss_color), PANEL)
            row += 1
            scr.text(x, row, stage.boss_title[:tw], DIM, PANEL)
            row += 1
            for ln in wrap_text(stage.quote or "Лети вперёд и не дай себя задеть!", tw)[:3]:
                scr.text(x, row, ln, FAINT, PANEL)
                row += 1

        # divider
        if row < R - 5:
            scr.text(x, row, "─" * tw, BORDER, PANEL)
            row += 1

        # decorative art area
        art_top = row + 1
        art_bot = R - 5
        if art_bot - art_top >= 6 and tw >= 20:
            self._draw_sidebar_art(scr, x0, x, tw, art_top, art_bot, accent)

        # controls footer
        fy = R - 4
        scr.text(x, fy - 1, "─" * tw, BORDER, PANEL) if fy - 1 > art_top else None
        if tw >= 28:
            scr.text(x, fy, "СТРЕЛКИ / WASD", TEXT, PANEL)
            scr.text_right(x + tw, fy, "движение", DIM, PANEL)
            scr.text(x, fy + 1, "Z / ПРОБЕЛ", TEXT, PANEL)
            scr.text_right(x + tw, fy + 1, "фокус", CYAN if p.focus else DIM, PANEL)
            scr.text(x, fy + 2, "X", TEXT, PANEL)
            scr.text_right(x + tw, fy + 2, "бомба", DIM, PANEL)
            scr.text(x, fy + 3, "P / ESC", TEXT, PANEL)
            scr.text_right(x + tw, fy + 3, "пауза", DIM, PANEL)
        else:
            scr.text(x, fy, "WASD — движ.", DIM, PANEL)
            scr.text(x, fy + 1, "Z — фокус", CYAN if p.focus else DIM, PANEL)
            scr.text(x, fy + 2, "X — бомба", DIM, PANEL)
            scr.text(x, fy + 3, "P — пауза", DIM, PANEL)

    def _draw_sidebar_art(self, scr, x0: int, x: int, tw: int, top: int, bot: int, accent: int) -> None:
        y0, y1 = top * 2, bot * 2
        cx = x + tw / 2.0
        cy = (y0 + y1) / 2.0
        avail_h = y1 - y0
        avail_w = tw
        radius = min(avail_w, avail_h) / 2.0 - 1.5
        # glowing disc
        scr.circle(cx, cy, radius, accent, alpha=0.07, soft=radius * 0.7)
        scr.circle(cx, cy, radius * 0.72, accent, alpha=0.06, soft=radius * 0.35)
        # rotating orbit
        for i in range(8):
            a = self.time * 0.7 + i * TAU / 8
            px, py = int(cx + math.cos(a) * radius), int(cy + math.sin(a) * radius * 0.92)
            scr.add(px, py, accent, 0.75)
            scr.add(px + 1, py, accent, 0.25)
            scr.add(px, py + 1, accent, 0.25)
        # small sparkles
        for i in range(5):
            a = self.time * 0.4 + i * 1.9
            rr = radius * (0.82 + 0.1 * math.sin(i * 2.3))
            px, py = int(cx + math.cos(a + i) * rr * 0.8), int(cy + math.sin(a * 1.3 + i) * rr * 0.8)
            scr.add(px, py, lerp(accent, WHITE, 0.6), 0.5 + 0.4 * math.sin(self.time * 3 + i))
        # boss sprite
        spr = SPRITES.get(self.stage.boss_sprite)
        if spr is not None:
            k = 2 if (avail_h >= spr.h * 2 + 6 and avail_w >= spr.w * 2 + 6) else 1
            scale_k = k
            bob = math.sin(self.time * 1.7) * 1.5
            big = spr.scaled(scale_k)
            big.draw_centered(scr, cx, cy + bob, flash=(0.0 if self.boss is None or self.boss.state != "dying" else 0.3 + 0.3 * math.sin(self.time * 40)))
        # caption under art
        if self.boss is not None and self.boss.state == "active":
            cap = "SPELL CARD" if (self.boss_spec and self.boss_spec.phases[self.boss.phase_no].spell) else "NON-SPELL"
            scr.text_center(bot - 1, f" ✦ {cap} ✦ "[:tw], scale(accent, 0.9), PANEL, tw, x)

    # ------------------------------------------------------------- summary
    def summary(self) -> dict:
        return {
            "stage": self.stage.id,
            "title": self.stage.title,
            "score": self.score,
            "graze": self.graze,
            "captured": self.captured,
            "spells": self.spells_seen,
            "hits": self.hits,
            "bombs": self.bombs_used,
            "time": self.time,
            "lives": self.player.lives,
            "bombs_left": self.player.bombs,
            "power": self.player.power,
        }


# extra local colours (kept near usage)
BLUE_ITEM = hx("#4F9DFF")


def _phase_color(phase: BossPhase, spec: BossSpec) -> str:
    """Pick a theme-appropriate colour name for a phase banner."""
    if spec.color == "ice":
        return "cyan" if phase.spell else "ice"
    if spec.color == "gold":
        return "gold" if phase.spell else "green"
    if spec.color == "scarlet":
        return "scarlet" if phase.spell else "crimson"
    return spec.color
