#!/usr/bin/env python3
"""Build the demo GIF in docs/demo.gif by letting the bot play a slice of stage 1.

Usage: python3 tools/make_gif.py [--out docs/demo.gif] [--cols 100] [--rows 30]
Requires rsvg-convert and ffmpeg.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import tools.capture as cap  # noqa: E402
from game.app import STEP, App  # noqa: E402
from tools.bot import Bot  # noqa: E402


def render_png(app: App, path: Path, cell_w: int, cell_h: int, font: float) -> None:
    scr = app.render()
    svg = cap.screen_to_svg_fast(scr, cell_w=cell_w, cell_h=cell_h, font_size=font)
    cap.svg_to_png(svg, path)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "docs" / "demo.gif"))
    ap.add_argument("--cols", type=int, default=100)
    ap.add_argument("--rows", type=int, default=30)
    ap.add_argument("--keep", action="store_true", help="keep the temporary PNG frames")
    args = ap.parse_args()
    if shutil.which("rsvg-convert") is None or shutil.which("ffmpeg") is None:
        print("rsvg-convert and ffmpeg are required", file=sys.stderr)
        return 1

    cols, rows = args.cols, args.rows
    cell_w, cell_h, font = 9, 18, 15.0
    tmp = Path(tempfile.mkdtemp(prefix="touhou-gif-"))
    save = tmp / "save.json"
    frames: list[Path] = []

    def shoot(app: App) -> None:
        p = tmp / f"frame_{len(frames):03d}.png"
        render_png(app, p, cell_w, cell_h, font)
        frames.append(p)

    # --- 1) title screen
    app = App(cols=cols, rows=rows, save_path=save, seed=42)
    cap.advance(app, 1.2)
    for _ in range(4):
        shoot(app)
        cap.advance(app, 0.45)

    # --- 2) stage intro card
    app.start_stage(1)
    cap.advance(app, 0.9)
    shoot(app)
    cap.advance(app, 0.7)
    shoot(app)

    # --- 3) opening waves played by the bot (Sakuya with Time Stop)
    app = App(cols=cols, rows=rows, save_path=save, seed=3, lang="en",
              character="sakuya", skill="timestop")
    app.start_stage(1, intro=False)
    bot = Bot(3)
    sess = app.session
    shot_every = 0.62
    next_shot = 0.9
    t = 0.0
    while t < 11.6 and app.mode == "play":
        keys = bot.decide(sess)
        app.update(STEP, keys)
        t += STEP
        if t >= next_shot:
            next_shot += shot_every
            shoot(app)

    # --- 4) boss dialogue + first two spell cards (fast-forward, invulnerable)
    app = App(cols=cols, rows=rows, save_path=save, seed=3)
    app.start_stage(1, intro=False)
    bot = Bot(3)
    sess = app.session
    t = 0.0
    next_shot = 0.0
    while t < 74.0 and app.mode == "play":
        sess.player.invuln = 999.0
        sess.player.lives = max(3, sess.player.lives)
        keys = bot.decide(sess)
        app.update(STEP, keys)
        t += STEP
        boss = sess.boss
        capture_window = False
        if boss is not None and boss.state in ("dialog", "entering"):
            capture_window = 37.5 <= t <= 41.5
        elif boss is not None and boss.state == "active":
            capture_window = boss.phase_no in (0, 1) and 42.0 <= t <= 68.0 and (int((t - 42.0) / 0.5) % 2 == 0)
        if capture_window and t >= next_shot:
            next_shot = t + 0.55
            shoot(app)

    print(f"frames: {len(frames)}")
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    pattern = str(tmp / "frame_%03d.png")
    vf = (
        "split[s0][s1];[s0]palettegen=max_colors=160:stats_mode=diff[p];"
        "[s1][p]paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-framerate", "3", "-i", pattern,
         "-vf", vf, "-loop", "0", str(out)],
        check=True,
    )
    print("written", out, f"({out.stat().st_size // 1024} KB)")
    if not args.keep:
        shutil.rmtree(tmp, ignore_errors=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
