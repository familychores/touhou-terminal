"""Test suite for Touhou Terminal (stdlib unittest only).

Run all tests:      python3 -m unittest discover -s tests -v
Skip slow bot runs: TOUHOU_FAST_TESTS=1 python3 -m unittest discover -s tests
"""
from __future__ import annotations

import fcntl
import math
import os
import pty
import select
import shutil
import struct
import subprocess
import sys
import tempfile
import termios
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from game import app as app_mod  # noqa: E402
from game import core  # noqa: E402
from game.app import (  # noqa: E402
    App, MODE_ENDING, MODE_GAMEOVER, MODE_HOWTO, MODE_INTRO, MODE_PAUSE, MODE_PLAY,
    MODE_RESULTS, MODE_SELECT, MODE_TITLE, STEP,
)
from game.engine import Screen, normalize_keys  # noqa: E402
from game.patterns import PALETTES, RAINBOW, Bullet, aimed, fan, ring, spawn_bullet  # noqa: E402
from game.play import HOLD_TIME, PlaySession  # noqa: E402
from game.stages import STAGES  # noqa: E402

FAST = bool(os.environ.get("TOUHOU_FAST_TESTS"))


def tmp_save(name: str) -> Path:
    d = Path(tempfile.mkdtemp(prefix="touhou-test-"))
    return d / name


class FakeGame:
    """Minimal stand-in for PlaySession used by pattern helpers."""

    def __init__(self, W: int = 72, H: int = 80) -> None:
        self.W, self.H = W, H
        self.bullets: list[Bullet] = []
        self.max_bullets = 1300
        self.player = type("P", (), {"x": W / 2.0, "y": H - 10.0, "focus": False})()
        import random
        self.rng = random.Random(1)


def advance_play(app: App, seconds: float, keys: list[str] | None = None, god: bool = False) -> None:
    n = int(round(seconds / STEP))
    for i in range(n):
        sess = app.session
        if god and sess is not None:
            sess.player.invuln = 999.0
            sess.player.lives = max(3, sess.player.lives)
        app.update(STEP, keys if i == 0 and keys else [])


def start_session(stage_id: int = 1, W: int = 72, H: int = 80, seed: int = 5) -> PlaySession:
    return PlaySession(STAGES[stage_id - 1], W, H, seed=seed)


# ==========================================================================
# Core: colours, font, sprites
# ==========================================================================
class TestCore(unittest.TestCase):
    def test_font_glyphs_are_5x7(self) -> None:
        for ch, glyph in core._FONT.items():
            self.assertEqual(len(glyph), 7, ch)
            for row in glyph:
                self.assertEqual(len(row), 5, (ch, row))
                self.assertTrue(set(row) <= {"#", "."}, (ch, row))

    def test_font_covers_all_used_glyphs(self) -> None:
        # pixel font is used for the logo and "STAGE N" titles
        for ch in "TOUHOU TERMINAL STAGE 0123456789":
            self.assertIn(ch, core._FONT, ch)
        for ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ .,!?:-+/'()&*":
            self.assertIn(ch, core._FONT, ch)

    def test_color_math(self) -> None:
        self.assertEqual(core.hx("#ff8000"), 0xFF8000)
        self.assertEqual(core.lerp(0x000000, 0xFFFFFF, 0.0), 0x000000)
        self.assertEqual(core.lerp(0x000000, 0xFFFFFF, 1.0), 0xFFFFFF)
        mid = core.lerp(0x000000, 0xFFFFFF, 0.5)
        self.assertTrue(123 <= (mid & 0xFF) <= 128)
        self.assertEqual(core.scale(0xFFFFFF, 0.0), 0)

    def test_sprites_are_non_empty_and_bounded(self) -> None:
        for name in ("cirno", "meiling", "remilia", "reimu"):
            spr = core.SPRITES[name]
            self.assertGreaterEqual(spr.w, 5)
            self.assertGreaterEqual(spr.h, 8)
        for name in ("fairy_blue", "fairy_ice", "fairy_red_big", "fairy_rainbow"):
            self.assertIn(name, core.SPRITES)
        s2 = core.SPRITES["cirno"].scaled(2)
        self.assertEqual((s2.w, s2.h), (core.SPRITES["cirno"].w * 2, core.SPRITES["cirno"].h * 2))

    def test_pixel_text_draws_expected_width(self) -> None:
        scr = Screen(60, 12)
        scr.clear(0)
        core.draw_pixel_text(scr, 2, 2, "AB", 0xFFFFFF, 2, 1)
        w = core.text_width("AB", 2, 1)
        self.assertEqual(w, 2 * 5 * 2 + 1)
        lit_x = [x for y in range(scr.h) for x in range(scr.w) if scr.px[y][x] != 0]
        self.assertEqual(min(lit_x), 2)
        self.assertLessEqual(max(lit_x), 2 + w)

    def test_heart_icons(self) -> None:
        self.assertEqual((core.HEART.w, core.HEART.h), (5, 4))
        self.assertEqual((core.STAR.w, core.STAR.h), (5, 5))


# ==========================================================================
# Engine: Screen, ANSI, key normalisation
# ==========================================================================
class TestEngine(unittest.TestCase):
    def test_screen_compose_and_ansi(self) -> None:
        scr = Screen(20, 6)
        scr.clear(0x102030)
        scr.set(1, 1, 0xFF0000)
        scr.text(3, 1, "Привет", 0x00FF00, None)
        ansi = scr.to_ansi()
        self.assertIn("\x1b[38;2;", ansi)
        self.assertIn("\x1b[48;2;", ansi)
        self.assertTrue(ansi.endswith("\x1b[0m"))
        plain = scr.to_plain()
        self.assertIn("Привет", plain)
        rows = scr.compose_rows()
        self.assertEqual(len(rows), 6)
        self.assertEqual(rows[0][1][0], "▀")
        # pixel (1,1) is the bottom half of the cell (column 1, row 0): it becomes
        # the background colour of the half-block while the top half keeps the bg
        self.assertEqual(rows[0][1][2], 0xFF0000)
        self.assertEqual(rows[0][1][1], 0x102030)
        self.assertEqual(rows[0][2][0], "▀")

    def test_screen_clipping_is_safe(self) -> None:
        scr = Screen(10, 4)
        scr.clear(0)
        scr.set(-5, -5, 0xFFFFFF)
        scr.set(100, 100, 0xFFFFFF)
        scr.fill_rect(-3, -3, 5, 5, 0xFF0000)
        scr.circle(5, 3, 20, 0x00FF00, alpha=0.2, soft=5)
        scr.text(-2, 1, "TEXT", 0xFFFFFF, None)
        scr.text(8, 1, "overflow", 0xFFFFFF, 0x000000, 10)
        self.assertEqual(len(scr.compose_rows()), 4)

    def test_diff_ansi_skips_unchanged_rows(self) -> None:
        scr = Screen(8, 4)
        scr.clear(0x111111)
        prev = scr.compose_rows()
        scr.set(0, 0, 0xFFFFFF)
        diff = scr.to_ansi(prev)
        self.assertNotIn("\x1b[2;1H", diff)
        self.assertTrue(diff.startswith("\x1b[H"))
        self.assertIn("38;2;255;255;255", diff)
        # only the changed first row is emitted (8 half-block cells, not 32)
        self.assertEqual(diff.count("▀"), 8)
        self.assertEqual(scr.to_ansi().count("▀"), 32)

    def test_draw_pixel_text_does_not_modify_layer(self) -> None:
        scr = Screen(30, 8)
        scr.clear(0x010203)
        before = sum(1 for r in scr.px for c in r if c != 0x010203)
        core.draw_pixel_text_outline(scr, 1, 1, "Z", 0xFFFFFF, 0x000000, 1, 1)
        after = sum(1 for r in scr.px for c in r if c != 0x010203)
        self.assertEqual(before, 0)
        self.assertGreater(after, 10)

    def test_key_aliases(self) -> None:
        self.assertEqual(normalize_keys(["w", "a", "s", "d"]), ["up", "left", "down", "right"])
        self.assertEqual(normalize_keys(["ц", "ф", "ы", "в"]), ["up", "left", "down", "right"])
        self.assertEqual(normalize_keys(["z", "x", "p", "я", "ч", "з"]), ["z", "x", "p", "z", "x", "p"])
        self.assertEqual(normalize_keys(["enter", "esc"]), ["enter", "esc"])


# ==========================================================================
# Patterns
# ==========================================================================
class TestPatterns(unittest.TestCase):
    def test_bullet_straight_motion(self) -> None:
        b = Bullet(x=10, y=10, vx=30, vy=0, color="red")
        b.update(0.5)
        self.assertAlmostEqual(b.x, 25)
        self.assertAlmostEqual(b.y, 10)

    def test_bullet_acceleration(self) -> None:
        b = Bullet(x=0, y=0, vx=10, vy=0, color="red", accel=20)
        b.update(1.0)
        self.assertGreater(b.vx, 10)
        self.assertGreater(b.x, 10)

    def test_bullet_hold_and_release(self) -> None:
        dt = 1.0 / 60.0
        b = Bullet(x=0, y=0, vx=60, vy=0, color="ice", hold=0.5, drag=5.0, release_accel=100)
        for _ in range(15):  # 0.25 s held: drag slows it down sharply
            b.update(dt)
        self.assertLess(b.x, 12.0)
        self.assertAlmostEqual(b.y, 0.0)
        self.assertLess(math.hypot(b.vx, b.vy), 30.0)
        self.assertGreater(b.hold, 0.0)
        x_at_hold = b.x
        for _ in range(60):  # past the hold time -> release_accel speeds it up again
            b.update(dt)
        self.assertLessEqual(b.hold, 0.0)
        self.assertGreater(b.x, x_at_hold + 8.0)
        self.assertGreater(math.hypot(b.vx, b.vy), 25.0)
        # a completely stationary bullet with no release_accel stays put
        b2 = Bullet(x=0, y=0, vx=0, vy=0, color="blue", hold=0.2)
        for _ in range(30):
            b2.update(dt)
        self.assertEqual((b2.x, b2.y), (0, 0))
        # a stationary bullet WITH release_accel is launched on release
        b3 = Bullet(x=0, y=0, vx=0, vy=0, color="blue", hold=0.2, release_accel=100)
        for _ in range(20):
            b3.update(dt)
        self.assertGreater(math.hypot(b3.vx, b3.vy), 1.0)
        self.assertGreater(math.hypot(b3.x, b3.y), 1.0)

    def test_bullet_angular_velocity(self) -> None:
        b = Bullet(x=0, y=0, vx=30, vy=0, color="purple", ang_vel=1.0)
        b.update(0.5)
        self.assertGreater(b.y, 1)
        self.assertLess(b.x, 15)

    def test_bullet_gravity(self) -> None:
        b = Bullet(x=0, y=0, vx=0, vy=-10, color="red", gravity=40)
        b.update(1.0)
        self.assertGreater(b.vy, 0)

    def test_grazed_flag_starts_false(self) -> None:
        self.assertFalse(Bullet(x=0, y=0, vx=0, vy=0, color="red").grazed)

    def test_palettes_cover_cycle_colors(self) -> None:
        for name in ("red", "ice", "blue", "cyan", "gold", "green", "pink", "purple", "crimson",
                     "scarlet", "yellow", "lime", "white"):
            self.assertIn(name, PALETTES)
        self.assertGreaterEqual(len(RAINBOW), 4)
        for c in RAINBOW:
            self.assertIn(c, PALETTES)

    def test_spawners(self) -> None:
        g = FakeGame()
        ring(g, 36, 20, 12, 30, "blue")
        self.assertEqual(len(g.bullets), 12)
        speeds = {round(math.hypot(b.vx, b.vy), 3) for b in g.bullets}
        self.assertEqual(speeds, {30.0})
        g.bullets.clear()
        fan(g, 36, 20, math.pi / 2, 5, 0.4, 25, "red")
        self.assertEqual(len(g.bullets), 5)
        g.bullets.clear()
        aimed(g, 36, 20, 36, 70, 3, 0.2, 40, "red", "kunai")
        self.assertEqual(len(g.bullets), 3)
        mid = g.bullets[1]
        self.assertAlmostEqual(mid.vx, 0.0, places=5)
        self.assertGreater(mid.vy, 39.0)
        self.assertEqual(mid.kind, "kunai")

    def test_spawn_respects_bullet_cap(self) -> None:
        sess = start_session()
        sess.max_bullets = 10
        for _ in range(50):
            spawn_bullet(sess, 10, 10, 0.0, 10, "red")
        self.assertLessEqual(len(sess.bullets), 10)

    def test_rainbow_cycle_changes_display_palette(self) -> None:
        b = Bullet(x=0, y=0, vx=0, vy=0, color="red", cycle=RAINBOW, cycle_speed=6.0)
        first = b.palette()
        b.update(0.4)
        self.assertNotEqual(first, b.palette())


# ==========================================================================
# Stages
# ==========================================================================
class TestStages(unittest.TestCase):
    def test_three_stages_with_expected_content(self) -> None:
        self.assertEqual(len(STAGES), 3)
        self.assertEqual([s.id for s in STAGES], [1, 2, 3])
        self.assertEqual([s.boss_name for s in STAGES], ["Чирно", "Хон Мэйлин", "Ремилия Скарлет"])
        for st in STAGES:
            events, spec = st.build()
            self.assertGreater(len(events), 15)
            # PlaySession sorts events by time and drops the original list order
            sess = PlaySession(st, 72, 80, seed=1)
            times = [t for t, _ in sess.events]
            self.assertEqual(times, sorted(times))
            self.assertEqual(len(times), len(events))
            self.assertGreaterEqual(len(spec.phases), 3)
            self.assertGreaterEqual(sum(1 for p in spec.phases if p.spell), 2)
            self.assertTrue(spec.name and spec.sprite and spec.color)

    def test_spell_card_names(self) -> None:
        _, s1 = STAGES[0].build()
        _, s2 = STAGES[1].build()
        _, s3 = STAGES[2].build()
        names = [p.name for p in s1.phases + s2.phases + s3.phases]
        for expected in (
            "Ice Sign «Icicle Fall»", "Freeze Sign «Perfect Freeze»",
            "Rainbow Sign «Rainbow Wind Chime»", "Colorful Sign «Colorful Light Wind Chime»",
            "Scarlet Sign «Scarlet Shoot»", "Curse «Vlad Tepes' Curse»",
            "Divine Spear «Spear of the Non-Existent God»",
        ):
            self.assertIn(expected, names)

    def test_boss_time_limits_are_generous(self) -> None:
        for st in STAGES:
            _, spec = st.build()
            for p in spec.phases:
                self.assertGreaterEqual(p.time_limit, 20)
                self.assertGreater(p.hp, 0)


# ==========================================================================
# PlaySession mechanics
# ==========================================================================
class TestPlaySession(unittest.TestCase):
    def test_initial_state(self) -> None:
        s = start_session(1)
        self.assertEqual(s.state, "play")
        self.assertEqual(s.player.lives, 3)
        self.assertEqual(s.player.bombs, 3)
        self.assertAlmostEqual(s.player.power, 1.0)
        self.assertAlmostEqual(start_session(2).player.power, 1.5)
        self.assertAlmostEqual(start_session(3).player.power, 2.0)

    def test_movement_and_bounds(self) -> None:
        s = start_session(1, seed=1)
        x0, y0 = s.player.x, s.player.y
        for _ in range(6):
            s.update(STEP, ["right"])
        self.assertGreater(s.player.x, x0 + 2)
        self.assertAlmostEqual(s.player.y, y0)
        for _ in range(400):
            s.update(STEP, ["left", "up"])
        self.assertGreaterEqual(s.player.x, 3.0)
        self.assertGreaterEqual(s.player.y, s.H * 0.42 - 1e-6)
        for _ in range(400):
            s.update(STEP, ["right", "down"])
        self.assertLessEqual(s.player.x, s.W - 4.0 + 1e-6)
        self.assertLessEqual(s.player.y, s.H - 5.0 + 1e-6)

    def test_wasd_moves_player(self) -> None:
        s = start_session(1, seed=1)
        x0 = s.player.x
        for _ in range(6):
            s.update(STEP, ["d"])
        self.assertGreater(s.player.x, x0 + 2)

    def test_direction_reversal_is_immediate(self) -> None:
        s = start_session(1, seed=1)
        s.player.x = 36.0
        for _ in range(3):
            s.update(STEP, ["right"])
        x_before = s.player.x
        for _ in range(3):
            s.update(STEP, ["left"])
        self.assertLess(s.player.x, x_before)
        # the stale "right" must have been cleared when "left" was pressed
        self.assertNotIn("right", s.held)

    def test_held_keys_decay_without_repeat(self) -> None:
        s = start_session(1, seed=1)
        s.update(STEP, ["left"])
        x = s.player.x
        n = int(HOLD_TIME / STEP) + 3
        for _ in range(n):
            s.update(STEP, [])
        x_after = s.player.x
        for _ in range(5):
            s.update(STEP, [])
        self.assertAlmostEqual(s.player.x, x_after)
        self.assertLess(x_after, x)
        self.assertNotIn("left", s.held)

    def test_focus_toggles_and_slows_movement(self) -> None:
        s = start_session(1, seed=1)
        self.assertFalse(s.player.focus)
        x0 = s.player.x
        for _ in range(10):
            s.update(STEP, ["right"])
        fast_dist = s.player.x - x0
        s.update(STEP, ["z"])
        self.assertTrue(s.player.focus)
        x1 = s.player.x
        for _ in range(10):
            s.update(STEP, ["right"])
        slow_dist = s.player.x - x1
        self.assertGreater(fast_dist, slow_dist * 1.8)
        self.assertLess(slow_dist, fast_dist)
        s.update(STEP, ["space"])  # space is also a focus toggle
        self.assertFalse(s.player.focus)

    def test_bomb_clears_bullets_and_grants_invulnerability(self) -> None:
        s = start_session(1, seed=1)
        for i in range(20):
            spawn_bullet(s, 10 + i, 20, 0.5, 20, "red")
        bombs0 = s.player.bombs
        self.assertGreaterEqual(bombs0, 1)
        s.update(STEP, ["x"])
        self.assertEqual(s.player.bombs, bombs0 - 1)
        s.update(STEP, [])
        self.assertEqual(len(s.bullets), 0)
        self.assertGreater(s.player.invuln, 1.0)
        self.assertEqual(s.bombs_used, 1)

    def test_bomb_does_nothing_when_empty(self) -> None:
        s = start_session(1, seed=1)
        s.player.bombs = 0
        s.update(STEP, ["x"])
        self.assertEqual(s.bombs_used, 0)
        self.assertEqual(s.player.invuln, 0.0)

    def test_bullet_hit_costs_a_life_and_respawn_is_safe(self) -> None:
        s = start_session(1, seed=1)
        s.bullets.clear()
        spawn_bullet(s, s.player.x, s.player.y, 0.0, 0.0, "red")
        s.update(STEP, [])
        self.assertEqual(s.hits, 1)
        self.assertTrue(s.player.dead)
        self.assertEqual(s.player.lives, 2)
        self.assertFalse(s.boss_spec is not None and s.boss is not None)
        # bombs / phase missed flag when playing against a boss
        for _ in range(200):
            s.update(STEP, [])
        self.assertFalse(s.player.dead)
        self.assertGreater(s.player.invuln, 0.0)

    def test_graze_awards_score_once_per_bullet(self) -> None:
        s = start_session(1, seed=1)
        s.bullets.clear()
        b = spawn_bullet(s, s.player.x + 5.0, s.player.y, 0.0, 0.0, "red")
        s.update(STEP, [])
        self.assertEqual(s.graze, 1)
        self.assertGreater(s.score, 0)
        s.update(STEP, [])
        self.assertEqual(s.graze, 1)

    def test_power_item_collection(self) -> None:
        s = start_session(1, seed=1)
        p0 = s.player.power
        s.spawn_item(s.player.x, s.player.y, "power")
        for _ in range(40):
            s.update(STEP, [])
        self.assertGreater(s.player.power, p0)
        self.assertLessEqual(s.player.power, 4.0)

    def test_power_is_capped(self) -> None:
        s = start_session(1, seed=1)
        s.player.power = 3.95
        for _ in range(5):
            s.spawn_item(s.player.x, s.player.y, "power")
            for _ in range(10):
                s.update(STEP, [])
        self.assertEqual(s.player.power, 4.0)

    def test_player_shots_fire_and_damage_enemies(self) -> None:
        s = start_session(1, seed=1)
        s.events.clear()
        path = lambda game, e, dt: None  # noqa: E731
        e = s.spawn_fairy("fairy_blue", s.player.x, s.player.y - 30, 50, path, None, 500)
        hp0 = e.hp
        for _ in range(60):
            s.update(STEP, [])
        self.assertLess(e.hp, hp0)

    def test_dialog_skips_with_enter(self) -> None:
        s = start_session(1, seed=1)
        s.events.clear()
        s.start_boss((STAGES[0].build()[1]))
        for _ in range(int(2.0 / STEP)):
            s.update(STEP, [])
        boss = s.boss
        self.assertEqual(boss.state, "dialog")
        for i in range(int(3.0 / STEP)):
            s.update(STEP, ["enter"] if i == 0 else [])
        self.assertEqual(boss.state, "active")
        self.assertEqual(boss.phase_no, 0)
        self.assertFalse(boss.invulnerable)

    def test_boss_phase_flow_and_stage_clear_by_timeout(self) -> None:
        s = start_session(1, seed=1)
        s.events.clear()
        _, spec = STAGES[0].build()
        s.start_boss(spec)
        s.player.invuln = 999.0
        # entrance + dialog
        for _ in range(int(6.0 / STEP)):
            s.update(STEP, [])
        boss = s.boss
        self.assertEqual(boss.state, "active")
        first_phase = boss.phase_no
        # expire phase 0 on time
        boss.boss_t = spec.phases[0].time_limit - 0.02
        boss.hp = 100.0
        for _ in range(4):
            s.update(STEP, [])
        self.assertEqual(boss.state, "phase_end")
        for _ in range(int(1.3 / STEP)):
            s.update(STEP, [])
        self.assertEqual(boss.state, "active")
        self.assertEqual(boss.phase_no, first_phase + 1)
        # jump to the last phase and expire it: the boss must leave, not crash
        last = len(spec.phases) - 1
        s.start_phase(last)
        boss.boss_t = spec.phases[last].time_limit - 0.02
        boss.hp = 50.0
        for _ in range(4):
            s.update(STEP, [])
        self.assertEqual(boss.state, "dying")
        for _ in range(int(6.0 / STEP)):
            s.update(STEP, [])
            if s.state != "play":
                break
        self.assertEqual(s.state, "stage_clear")
        self.assertEqual(s.captured, 0)  # no spells captured via timeout

    def test_boss_defeat_captures_unhit_spells(self) -> None:
        s = start_session(1, seed=1)
        s.events.clear()
        _, spec = STAGES[0].build()
        s.start_boss(spec)
        s.player.invuln = 999.0
        for _ in range(int(6.0 / STEP)):
            s.update(STEP, [])
        boss = s.boss
        for i in range(len(spec.phases)):
            s.start_phase(i)
            boss.hp = 0.5
            boss.boss_t = 0.1
            s.shots.clear()
            # one shot on the boss to finish the phase
            from game.play import Shot
            s.shots.append(Shot(boss.x, boss.y, 0.0, -10.0, damage=5.0))
            for _ in range(4):
                s.update(STEP, [])
            if i < len(spec.phases) - 1:
                for _ in range(int(1.3 / STEP)):
                    s.update(STEP, [])
        self.assertEqual(s.captured, sum(1 for p in spec.phases if p.spell))
        for _ in range(int(6.0 / STEP)):
            s.update(STEP, [])
            if s.state != "play":
                break
        self.assertEqual(s.state, "stage_clear")

    def test_hit_during_spell_fails_capture(self) -> None:
        s = start_session(1, seed=1)
        s.events.clear()
        _, spec = STAGES[0].build()
        s.start_boss(spec)
        for _ in range(int(6.0 / STEP)):
            s.update(STEP, [])
        boss = s.boss
        s.start_phase(1)  # first spell card
        self.assertTrue(spec.phases[1].spell)
        spawn_bullet(s, s.player.x, s.player.y, 0.0, 0.0, "red")
        s.update(STEP, [])
        self.assertEqual(s.hits, 1)
        self.assertFalse(boss.phase_no_miss)
        # finish the phase -> no capture bonus
        boss.hp = 0.5
        from game.play import Shot
        s.shots.append(Shot(boss.x, boss.y, 0.0, -10.0, damage=5.0))
        for _ in range(4):
            s.update(STEP, [])
        self.assertEqual(s.captured, 0)
        self.assertGreaterEqual(len(s.toasts), 1)

    def test_game_over_after_losing_all_lives(self) -> None:
        s = start_session(1, seed=1)
        s.events.clear()
        s.player.lives = 1
        spawn_bullet(s, s.player.x, s.player.y, 0.0, 0.0, "red")
        s.update(STEP, [])
        for _ in range(int(3.5 / STEP)):
            s.update(STEP, [])
        self.assertEqual(s.state, "game_over")
        summary = s.summary()
        self.assertEqual(summary["hits"], 1)
        self.assertEqual(summary["stage"], 1)
        self.assertEqual(summary["lives"], 0)

    def test_bullets_are_capped(self) -> None:
        s = start_session(1, seed=1)
        for _ in range(3000):
            spawn_bullet(s, 10, 10, 0.1, 5, "red")
        self.assertLessEqual(len(s.bullets), s.max_bullets)

    def test_set_bounds_rescales_and_resets_background(self) -> None:
        s = start_session(1)
        s.player.x = 36.0
        for i in range(6):
            spawn_bullet(s, 10 + i, 20, 10, 0, "red")
        s.set_bounds(40, 60)
        self.assertEqual((s.W, s.H), (40, 60))
        self.assertEqual((s.bg.w, s.bg.h), (40, 60))
        self.assertAlmostEqual(s.player.x, 20.0, delta=4.0)
        self.assertEqual(len(s.bullets), 6)
        for _ in range(30):
            s.update(STEP, [])


# ==========================================================================
# App: scenes, persistence, rendering
# ==========================================================================
class TestApp(unittest.TestCase):
    def make_app(self, **kw) -> App:
        return App(cols=120, rows=40, save_path=tmp_save("save.json"), seed=7, **kw)

    def test_title_menu_navigation_and_exit(self) -> None:
        app = self.make_app()
        self.assertEqual(app.mode, MODE_TITLE)
        app.update(STEP, ["down"])
        self.assertEqual(app.idx, 1)
        app.update(STEP, ["s"])  # WASD alias for down
        self.assertEqual(app.idx, 2)
        app.update(STEP, ["up"])
        self.assertEqual(app.idx, 1)
        app.update(STEP, ["up"])
        self.assertEqual(app.idx, 0)
        app.update(STEP, ["up"])  # wraps around
        self.assertEqual(app.idx, 3)
        app.update(STEP, ["enter"])
        self.assertFalse(app.running)

    def test_how_to_and_back(self) -> None:
        app = self.make_app()
        app.update(STEP, ["down", "down", "enter"])
        self.assertEqual(app.mode, MODE_HOWTO)
        scr = app.render()
        self.assertIn("КАК ИГРАТЬ", scr.to_plain())
        app.update(STEP, ["esc"])
        self.assertEqual(app.mode, MODE_TITLE)

    def test_stage_select_starts_intro_then_play(self) -> None:
        app = self.make_app()
        app.update(STEP, ["down", "enter"])
        self.assertEqual(app.mode, MODE_SELECT)
        app.update(STEP, ["down"])
        self.assertEqual(app.idx, 1)
        app.update(STEP, ["enter"])
        self.assertEqual(app.mode, MODE_INTRO)
        self.assertEqual(app.stage, 2)
        intro_text = app.render().to_plain()
        self.assertIn("Хон Мэйлин", intro_text)
        app.update(STEP, ["enter"])  # skip intro
        advance_play(app, 0.2)
        self.assertEqual(app.mode, MODE_PLAY)
        self.assertIsNotNone(app.session)

    def test_select_shortcut_keys_and_back(self) -> None:
        app = self.make_app()
        app.update(STEP, ["down", "enter"])
        app.update(STEP, ["3"])
        self.assertEqual(app.mode, MODE_INTRO)
        self.assertEqual(app.stage, 3)
        app.update(STEP, ["enter"])
        advance_play(app, 0.1)
        self.assertEqual(app.mode, MODE_PLAY)
        app.update(STEP, ["esc"])  # pause
        self.assertEqual(app.mode, MODE_PAUSE)
        app.update(STEP, ["down"])
        app.update(STEP, ["down"])
        app.update(STEP, ["enter"])  # back to title
        self.assertEqual(app.mode, MODE_TITLE)

    def test_pause_resume_and_restart(self) -> None:
        app = self.make_app()
        app.start_stage(1, intro=False)
        advance_play(app, 1.0)
        sess = app.session
        t0 = sess.time
        app.update(STEP, ["p"])
        self.assertEqual(app.mode, MODE_PAUSE)
        advance_play(app, 0.5)
        self.assertEqual(sess.time, t0)  # frozen
        app.update(STEP, ["p"])
        self.assertEqual(app.mode, MODE_PLAY)
        advance_play(app, 0.2)
        self.assertGreater(sess.time, t0)
        app.update(STEP, ["esc"])
        app.update(STEP, ["down"])
        app.update(STEP, ["enter"])  # restart
        self.assertEqual(app.mode, MODE_PLAY)
        self.assertIsNot(app.session, sess)
        self.assertEqual(app.session.time, 0.0)

    def test_results_flow_between_stages_and_ending(self) -> None:
        app = self.make_app()
        app.start_stage(3, intro=False)
        sess = app.session
        sess.player.invuln = 999.0
        app.summary = {"stage": 3, "title": "Багровая луна", "score": 123456789, "graze": 10,
                       "time": 100.0, "hits": 0, "bombs": 0, "captured": 2, "spells": 3,
                       "lives": 3, "bombs_left": 3, "power": 4.0}
        app.summary["new_record"] = app.record_clear(app.summary)
        self.assertTrue(app.summary["new_record"])
        app.set_mode(MODE_RESULTS)
        text = app.render().to_plain()
        self.assertIn("СТАДИЯ ПРОЙДЕНА", text)
        self.assertIn("Финал", text)
        app.update(STEP, ["enter"])
        self.assertEqual(app.mode, MODE_ENDING)
        advance_play(app, 13.0)
        ending_text = app.render().to_plain()
        self.assertIn("Спасибо за игру", ending_text)
        self.assertIn("Enter", ending_text)
        app.update(STEP, ["enter"])
        self.assertEqual(app.mode, MODE_TITLE)

    def test_results_next_stage_option(self) -> None:
        app = self.make_app()
        app.start_stage(1, intro=False)
        app.summary = app.session.summary()
        app.set_mode(MODE_RESULTS)
        app.update(STEP, ["enter"])
        self.assertEqual(app.mode, MODE_INTRO)
        self.assertEqual(app.stage, 2)

    def test_game_over_screen_and_retry(self) -> None:
        app = self.make_app()
        app.start_stage(2, intro=False)
        sess = app.session
        sess.events.clear()
        sess.player.lives = 1
        from game.patterns import spawn_bullet
        spawn_bullet(sess, sess.player.x, sess.player.y, 0.0, 0.0, "red")
        for _ in range(int(4.0 / STEP)):
            app.update(STEP, [])
            if app.mode == MODE_GAMEOVER:
                break
        self.assertEqual(app.mode, MODE_GAMEOVER)
        text = app.render().to_plain()
        self.assertIn("ИГРА ОКОНЧЕНА", text)
        app.update(STEP, ["enter"])  # retry, skipping the intro
        self.assertEqual(app.mode, MODE_PLAY)
        self.assertEqual(app.stage, 2)

    def test_save_file_roundtrip(self) -> None:
        path = tmp_save("save.json")
        app = App(cols=120, rows=40, save_path=path, seed=1)
        summary = {"stage": 1, "score": 500000, "captured": 1, "spells": 2}
        self.assertTrue(app.record_clear(summary))
        self.assertFalse(app.record_clear(summary))  # same score is not a new record
        app.record_clear({"stage": 1, "score": 100, "captured": 0, "spells": 2})
        data = app_mod.load_save(path)
        self.assertEqual(data["highscore"], 500000)
        self.assertEqual(data["stages"]["1"], {"best": 500000, "clears": 3})
        app2 = App(cols=120, rows=40, save_path=path, seed=1)
        self.assertEqual(app2.best_for_stage(1), 500000)
        self.assertEqual(app2.cleared_for_stage(1), 3)
        self.assertEqual(app2.best_for_stage(2), 0)

    def test_corrupt_save_is_ignored(self) -> None:
        path = tmp_save("save.json")
        path.write_text("{not json", encoding="utf-8")
        data = app_mod.load_save(path)
        self.assertEqual(data["highscore"], 0)

    def test_resize_and_too_small_message(self) -> None:
        app = self.make_app()
        app.start_stage(1, intro=False)
        advance_play(app, 0.5)
        app.resize(90, 30)
        self.assertEqual((app.cols, app.rows), (90, 30))
        self.assertEqual((app.session.W, app.session.H), (app.pf_w, app.pf_h))
        for _ in range(20):
            app.update(STEP, [])
        text = app.render().to_plain()
        self.assertNotIn("слишком маленькое", text)
        app.resize(60, 18)
        small = app.render().to_plain()
        self.assertIn("слишком маленькое", small)
        app.resize(120, 40)
        big = app.render().to_plain()
        self.assertNotIn("слишком маленькое", big)

    def test_every_scene_renders_at_several_sizes(self) -> None:
        for cols, rows in ((120, 40), (100, 32), (90, 28), (80, 26), (140, 46)):
            app = App(cols=cols, rows=rows, save_path=tmp_save("s.json"), seed=3)
            scr = app.render()
            self.assertEqual((scr.cols, scr.rows), (cols, rows))
            self.assertGreater(len(scr.to_ansi()), 100)
            app.start_stage(1, intro=False)
            advance_play(app, 0.6, god=True)
            scr = app.render()
            self.assertEqual((scr.cols, scr.rows), (cols, rows))
            # switching modes must not crash
            app.update(STEP, ["p"])
            self.assertGreater(len(app.render().to_ansi()), 100)
            app.set_mode(MODE_TITLE)
            app.render()
            app.set_mode(MODE_HOWTO)
            app.render()
            app.set_mode(MODE_SELECT)
            app.render()
            app.start_stage(2)
            advance_play(app, 0.8)
            app.render()
            app.set_mode(MODE_RESULTS)
            app.summary = app.summary or {"stage": 2, "score": 10}
            app.render()
            app.set_mode(MODE_GAMEOVER)
            app.render()
            app.start_ending()
            advance_play(app, 1.0)
            app.render()

    def test_cli_parser(self) -> None:
        p = app_mod.build_parser()
        args = p.parse_args(["--stage", "2", "--seed", "5", "--reset-save"])
        self.assertEqual((args.stage, args.seed, args.reset_save), (2, 5, True))
        import contextlib
        import io
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                p.parse_args(["--stage", "nope"])

    def test_layout_widths(self) -> None:
        for cols in (80, 90, 100, 112, 120, 140):
            w, h, side_x = app_mod.compute_layout(cols, 40)
            self.assertEqual(side_x, w + 1)
            self.assertGreaterEqual(cols - side_x, 24)
            self.assertLessEqual(w, 72)


# ==========================================================================
# Headless bot playthroughs (slow)
# ==========================================================================
@unittest.skipIf(FAST, "slow bot playthroughs skipped (TOUHOU_FAST_TESTS=1)")
class TestBotClears(unittest.TestCase):
    def _run(self, stage_id: int, seed: int) -> dict:
        from tools.bot import run_stage
        res = run_stage(stage_id, max_seconds=260.0, seed=seed, cols=120, rows=40)
        return res

    def test_stage_1_is_clearable(self) -> None:
        res = self._run(1, 3)
        self.assertEqual(res["mode"], MODE_RESULTS)
        self.assertGreater(res["score"], 50000)
        self.assertGreaterEqual(res["spells"], 2)

    def test_stage_2_is_clearable(self) -> None:
        res = self._run(2, 3)
        self.assertEqual(res["mode"], MODE_RESULTS)
        self.assertGreater(res["score"], 50000)

    def test_stage_3_is_clearable(self) -> None:
        res = self._run(3, 2)
        self.assertEqual(res["mode"], MODE_RESULTS)
        self.assertGreater(res["score"], 50000)


# ==========================================================================
# Real-terminal smoke test via pty
# ==========================================================================
@unittest.skipUnless(sys.platform.startswith("linux"), "pty smoke test is Linux-only")
class TestPtySmoke(unittest.TestCase):
    def test_launch_and_quit_from_title_menu(self) -> None:
        save = tmp_save("pty-save.json")
        master, slave = pty.openpty()
        try:
            fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 40, 120, 0, 0))
            env = dict(os.environ)
            env.update({"TERM": "xterm-256color", "COLORTERM": "truecolor", "LANG": "C.UTF-8"})
            proc = subprocess.Popen(
                [sys.executable, str(ROOT / "touhou.py"), "--save-file", str(save)],
                stdin=slave, stdout=slave, stderr=slave, env=env, close_fds=True, cwd=str(ROOT),
            )
            os.close(slave)
            slave = -1
            out = b""
            deadline = time.time() + 8.0
            sent = False
            while time.time() < deadline:
                r, _, _ = select.select([master], [], [], 0.1)
                if r:
                    try:
                        chunk = os.read(master, 65536)
                    except OSError:
                        chunk = b""
                    if not chunk:
                        break
                    out += chunk
                if not sent and b"\x1b[?1049h" in out and b"38;2;" in out:
                    # navigate to "Выход" (3 downs: s,s,s) and confirm
                    time.sleep(0.25)
                    os.write(master, b"sss\r")
                    sent = True
                if proc.poll() is not None:
                    break
            code = proc.wait(timeout=5)
            self.assertTrue(sent, "game never drew its first frame")
            self.assertEqual(code, 0)
            self.assertIn(b"\x1b[?1049l", out)
            self.assertIn(b"\x1b[?25h", out)
        finally:
            if slave != -1:
                os.close(slave)
            os.close(master)

    def test_non_tty_exits_with_error(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(ROOT / "touhou.py")],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            cwd=str(ROOT), timeout=20,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("терминал", proc.stderr.decode("utf-8", "ignore"))


if __name__ == "__main__":
    unittest.main()
