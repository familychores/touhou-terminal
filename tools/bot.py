#!/usr/bin/env python3
"""A tiny heuristic bot that plays Touhou Terminal. Used for demos and difficulty smoke-tests."""
from __future__ import annotations

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

DIRS = [(-1, -1), (0, -1), (1, -1), (-1, 0), (0, 0), (1, 0), (-1, 1), (0, 1), (1, 1)]
DIR_KEYS = {
    (-1, -1): ["left", "up"], (0, -1): ["up"], (1, -1): ["right", "up"],
    (-1, 0): ["left"], (0, 0): [], (1, 0): ["right"],
    (-1, 1): ["left", "down"], (0, 1): ["down"], (1, 1): ["right", "down"],
}


class Bot:
    def __init__(self, seed: int = 1) -> None:
        self.want_focus = False
        self.phase_target = 0.0
        self.last_boss_phase = -1
        self.ticks = 0

    def decide(self, sess) -> list[str]:
        p = sess.player
        keys: list[str] = []
        if p.dead or sess.state != "play":
            return keys
        boss = sess.boss
        if boss is not None and boss.state == "dialog":
            # keep focus state as is; skip dialogue quickly at the start
            return ["enter"] if (self.ticks % 30 == 5) else []
        if boss is not None and boss.phase_no != self.last_boss_phase:
            self.last_boss_phase = boss.phase_no
            self.phase_target = 0.0

        W, H = sess.W, sess.H
        # target x: aim under a boss/mid-boss to deal damage, otherwise centre
        target_x = W * 0.5
        if boss is not None and boss.state in ("active", "phase_end", "dialog", "entering"):
            target_x = boss.x
        else:
            mid = next((e for e in sess.enemies if e.is_midboss and not e.leaving), None)
            if mid is not None:
                target_x = mid.x
            else:
                fairies = [e for e in sess.enemies if not e.leaving and e.phase != "out" and -2 < e.y < H]
                # prefer fairies that are close to the player's column / still dropping power
                if fairies:
                    fairies.sort(key=lambda e: abs(e.x - p.x) + 0.35 * abs(e.y - (p.y - 30)))
                    target_x = fairies[0].x

        # nearby bullets only
        near = []
        for b in sess.bullets:
            if b.gentle:
                continue
            dx, dy = b.x - p.x, b.y - p.y
            if abs(dx) < 34 and abs(dy) < 34:
                near.append((b, b.x, b.y, b.vx, b.vy, b.r))

        speeds = {False: 39.0, True: 17.0}
        horizon = 0.34
        samples = 7
        best = None
        best_cost = 1e18
        current_focus = p.focus
        for focus, spd in speeds.items():
            for dx, dy in DIRS:
                if dx and dy:
                    vx = dx * 0.7071 * spd
                    vy = dy * 0.7071 * spd
                else:
                    vx = dx * spd
                    vy = dy * spd
                cost = 0.0
                # positional preference
                end_x = p.x + vx * horizon
                end_y = p.y + vy * horizon
                cost += 0.9 * abs(end_x - target_x) / W + 0.35 * abs(p.x - target_x) / W
                # slight preference to stay low
                cost += 0.25 * max(0.0, (H * 0.72 - end_y)) / H
                lethal = False
                for s in range(1, samples + 1):
                    t = horizon * s / samples
                    px_ = p.x + vx * t * 0.82  # bot deliberately under-moves a little
                    py_ = p.y + vy * t * 0.82
                    if px_ < 2.5 or px_ > W - 2.5:
                        cost += 5.0
                    if py_ < H * 0.42 or py_ > H - 4.5:
                        cost += 5.0
                    w_t = 1.0 if s < samples else 1.35
                    for b, bx, by, bvx, bvy, br in near:
                        qx = bx + bvx * t
                        qy = by + bvy * t
                        d = math.hypot(qx - px_, qy - py_)
                        safe = br + 3.4
                        if d < safe:
                            k = (safe - d) / safe
                            cost += w_t * (1.2 + 9.0 * k * k)
                            if d < br + 1.8:
                                cost += w_t * 14.0
                        if s <= 4 and d < br + 1.7:
                            lethal = True
                if focus != current_focus:
                    cost += 0.55  # hysteresis so the bot does not flicker focus on/off
                # item attraction
                for it in sess.items:
                    if it.kind == "power" and 0 < it.y < H + 4:
                        near_x = 1.0 - min(1.0, abs(it.x - end_x) / 14.0)
                        near_y = 1.0 if it.y > p.y - 26 else 0.35
                        cost -= 0.42 * near_x * near_y
                if cost < best_cost:
                    best_cost = cost
                    best = (focus, dx, dy, vx, vy, lethal)

        if best is None:
            return keys
        focus, dx, dy, vx, vy, lethal = best
        if focus != current_focus:
            self.want_focus = focus
            keys.append("z")
        keys.extend(DIR_KEYS[(dx, dy)])
        # emergency bomb only when every possible move is predicted to get hit
        if p.bombs > 0 and sess.bomb_t <= 0 and lethal and best_cost > 21.0:
            keys = [k for k in keys if k not in ("left", "right", "up", "down")]
            keys.append("x")
        # use the equipped skill whenever it is ready and useful
        if getattr(sess, "skill_cd", 1.0) <= 0.0:
            skill = getattr(sess, "skill_key", "")
            boss_active = boss is not None and boss.state == "active"
            foes = boss_active or any(not e.leaving and e.phase != "out" for e in sess.enemies)
            if skill == "slash":
                usable = any(
                    not b.gentle and (b.x - p.x) ** 2 + (b.y - p.y) ** 2 < 36.0 ** 2
                    for b in sess.bullets
                )
            elif skill == "timestop":
                usable = len(sess.bullets) >= 18 or boss_active
            else:
                usable = foes
            if usable and "c" not in keys:
                keys.append("c")
        self.ticks += 1
        return keys


def run_stage(stage_id: int = 1, max_seconds: float = 240.0, seed: int = 1, verbose: bool = False,
              cols: int = 120, rows: int = 40, character: str = "reimu",
              skill: str = "orb", lang: str = "en") -> dict:
    from game.app import App, MODE_PLAY, MODE_RESULTS, MODE_GAMEOVER, STEP
    from game.chars import CHARACTERS, SKILLS
    app = App(cols=cols, rows=rows, save_path=Path("/tmp/touhou-bot-save.json"), seed=seed, lang=lang)
    if character in CHARACTERS:
        app.character = character
    if skill in SKILLS:
        app.skill = skill
    app.start_stage(stage_id, intro=False)
    bot = Bot(seed)
    sess = app.session
    t = 0.0
    last_log = -1
    while t < max_seconds and app.mode == MODE_PLAY:
        keys = bot.decide(sess)
        # release movement keys that are no longer wanted each tick: bot re-sends them every tick
        app.update(STEP, keys)
        t += STEP
        if verbose and int(t) != last_log and int(t) % 5 == 0:
            last_log = int(t)
            b = sess.boss
            st = f"boss={b.state} phase={b.phase_no} hp={b.hp:.0f}/{b.max_hp:.0f} t={b.boss_t:.1f}" if b else "no-boss"
            print(f"  t={t:5.1f} bullets={len(sess.bullets):4d} lives={sess.player.lives} bombs={sess.player.bombs} power={sess.player.power:.1f} score={sess.score} {st}")
    if app.mode == MODE_RESULTS:
        sm = app.summary
    else:
        sm = sess.summary()
        sm["result"] = app.mode
    sm["wall_time"] = t
    sm["mode"] = app.mode
    return sm


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", nargs="?", type=int, default=1)
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--max", type=float, default=240.0)
    ap.add_argument("--character", default="reimu")
    ap.add_argument("--skill", default="orb")
    ap.add_argument("--lang", default="en")
    a = ap.parse_args()
    res = run_stage(a.stage, a.max, a.seed, a.verbose, character=a.character,
                    skill=a.skill, lang=a.lang)
    print(res)
