#!/usr/bin/env python3
"""Render headless game frames to SVG/PNG for screenshots, the demo GIF and docs.

Usage:
    python3 tools/capture.py title docs/shot-title.png
    python3 tools/capture.py play 1 12.0 docs/shot-stage1.png
"""
from __future__ import annotations

import argparse
import html
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from game.app import App, MODE_PLAY, MODE_PAUSE, MODE_RESULTS, MODE_GAMEOVER, MODE_SELECT, MODE_INTRO, MODE_HOWTO, MODE_ENDING, MODE_CHAR  # noqa: E402
from game.play import STEP  # noqa: E402

FONT = "Noto Sans Mono, DejaVu Sans Mono, Liberation Mono, monospace"


def hexc(c: int) -> str:
    return f"#{c & 0xFFFFFF:06x}"


def screen_to_svg(scr, cell_w: int = 11, cell_h: int = 22, font_size: float = 18.5) -> str:
    W, H = scr.cols * cell_w, scr.rows * cell_h
    out: list[str] = []
    out.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">')
    out.append(f'<rect width="{W}" height="{H}" fill="#070612"/>')
    rows = scr.compose_rows()
    # batch rects per colour run for compact output
    for cy, row in enumerate(rows):
        y = cy * cell_h
        cx = 0
        while cx < scr.cols:
            ch, fg, bg = row[cx]
            if ch == "▀":
                # batch consecutive half-blocks with same fg/bg
                start = cx
                while cx < scr.cols and row[cx][0] == "▀" and row[cx][1] == fg and row[cx][2] == bg:
                    cx += 1
                n = cx - start
                out.append(f'<rect x="{start * cell_w}" y="{y}" width="{n * cell_w}" height="{cell_h / 2}" fill="{hexc(fg)}"/>')
                out.append(f'<rect x="{start * cell_w}" y="{y + cell_h / 2}" width="{n * cell_w}" height="{cell_h / 2}" fill="{hexc(bg)}"/>')
                continue
            # text cell
            if bg is not None:
                out.append(f'<rect x="{cx * cell_w}" y="{y}" width="{cell_w}" height="{cell_h}" fill="{hexc(bg)}"/>')
            if ch != " ":
                esc = html.escape(ch)
                out.append(
                    f'<text x="{cx * cell_w}" y="{y + cell_h * 0.76:.1f}" font-family="{FONT}" '
                    f'font-size="{font_size}" fill="{hexc(fg)}" xml:space="preserve">{esc}</text>'
                )
            cx += 1
    out.append("</svg>")
    return "\n".join(out)


def screen_to_svg_fast(scr, cell_w: int = 11, cell_h: int = 22, font_size: float = 18.5) -> str:
    """Variant that batches runs of half-block cells (much smaller SVG)."""
    W, H = scr.cols * cell_w, scr.rows * cell_h
    out: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
        f'<rect width="{W}" height="{H}" fill="#070612"/>',
    ]
    rows = scr.compose_rows()
    for cy, row in enumerate(rows):
        y = cy * cell_h
        cx = 0
        while cx < scr.cols:
            ch, fg, bg = row[cx]
            if ch == "▀":
                x0 = cx
                while cx < scr.cols and row[cx][0] == "▀" and row[cx][1] == fg and row[cx][2] == bg:
                    cx += 1
                n = cx - x0
                out.append(f'<rect x="{x0 * cell_w}" y="{y}" width="{n * cell_w}" height="{cell_h / 2}" fill="{hexc(fg)}"/>')
                out.append(f'<rect x="{x0 * cell_w}" y="{y + cell_h / 2}" width="{n * cell_w}" height="{cell_h / 2}" fill="{hexc(bg)}"/>')
                continue
            if bg is not None:
                out.append(f'<rect x="{cx * cell_w}" y="{y}" width="{cell_w}" height="{cell_h}" fill="{hexc(bg)}"/>')
            if ch != " ":
                esc = html.escape(ch)
                out.append(
                    f'<text x="{cx * cell_w}" y="{y + cell_h * 0.76:.1f}" font-family="{FONT}" '
                    f'font-size="{font_size}" fill="{hexc(fg)}" xml:space="preserve">{esc}</text>'
                )
            cx += 1
    out.append("</svg>")
    return "\n".join(out)


def svg_to_png(svg: str, png_path: str | Path, scale: float = 1.0) -> None:
    png_path = Path(png_path)
    png_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".svg", delete=False, encoding="utf-8") as f:
        f.write(svg)
        tmp = f.name
    try:
        cmd = ["rsvg-convert", "-o", str(png_path), tmp]
        if scale != 1.0:
            cmd = ["rsvg-convert", "-z", str(scale), "-o", str(png_path), tmp]
        subprocess.run(cmd, check=True)
    finally:
        os.unlink(tmp)


def advance(app: App, seconds: float, keys: list[str] | None = None) -> None:
    n = int(round(seconds / STEP))
    for i in range(n):
        app.update(STEP, keys if i == 0 and keys else [])


def advance_play(app: App, seconds: float, god: bool = True, keys_each=None) -> None:
    """Advance a play session; in god mode the player simply cannot be hit (for screenshots)."""
    n = int(round(seconds / STEP))
    for i in range(n):
        sess = app.session
        if sess is not None and god:
            sess.player.invuln = 999.0
            sess.player.lives = max(3, sess.player.lives)
        app.update(STEP, keys_each(i) if keys_each else [])


def make_app(cols: int = 120, rows: int = 40, stage: int | None = None, save_path: str | None = None,
             lang: str = "en", character: str | None = None, skill: str | None = None) -> App:
    if save_path is None:
        save_path = str(Path(tempfile.gettempdir()) / "touhou-capture-save.json")
    return App(cols=cols, rows=rows, save_path=Path(save_path), seed=42, start_stage=stage,
               lang=lang, character=character, skill=skill)


def capture_scene(scene: str, stage: int = 1, seconds: float = 10.0, cols: int = 120,
                  rows: int = 40, lang: str = "en", character: str | None = None,
                  skill: str | None = None):
    app = make_app(cols, rows, save_path=str(Path(tempfile.gettempdir()) / "touhou-capture-save.json"),
                   lang=lang, character=character, skill=skill)
    if scene == "title":
        advance(app, 1.2)
    elif scene == "howto":
        app.update(STEP, ["down"])
        app.update(STEP, ["down"])
        app.update(STEP, ["enter"])
        advance(app, 0.5)
    elif scene == "select":
        app.update(STEP, ["down"])
        app.update(STEP, ["enter"])
        advance(app, 0.5)
    elif scene == "char":
        app.idx = 0
        app.update(STEP, ["enter"])  # Start Game -> character & skill select
        advance(app, 0.5)
        # the protagonist and skill passed to capture_scene are already selected
        app.char_col = 0
        advance(app, 0.3)
    elif scene == "intro":
        app.start_stage(stage)
        advance(app, 1.2)
    elif scene in ("play", "play_raw", "pause", "results", "gameover", "ending"):
        app.start_stage(stage, intro=False)
        advance_play(app, seconds)
        if scene == "pause":
            app.update(STEP, ["p"])
            advance(app, 0.2)
        elif scene == "results":
            sess = app.session
            sess.score = 12_345_670
            sess.graze = 321
            sess.captured = 2
            sess.spells_seen = 3
            sess.summary_override = True
            app.summary = sess.summary()
            app.summary["new_record"] = True
            app.set_mode(MODE_RESULTS)
            advance(app, 0.4)
        elif scene == "gameover":
            sess = app.session
            sess.score = 3_450_120
            sess.graze = 154
            sess.hits = 3
            app.summary = sess.summary()
            app.set_mode(MODE_GAMEOVER)
            advance(app, 0.4)
        elif scene == "ending":
            app.stage = 6
            app.summary = {"stage": 6, "score": 99_000_000}
            app.start_ending()
            advance(app, 13.2)
    elif scene == "ending_final":
        app.stage = 6
        app.start_ending()
        advance(app, 13.2)
    return app


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("scene")
    ap.add_argument("-s", "--stage", type=int, default=1)
    ap.add_argument("-t", "--seconds", type=float, default=10.0)
    ap.add_argument("-o", "--out", default="docs/shot.png")
    ap.add_argument("--cols", type=int, default=120)
    ap.add_argument("--rows", type=int, default=40)
    ap.add_argument("--lang", default="en")
    ap.add_argument("--character", default=None)
    ap.add_argument("--skill", default=None)
    args = ap.parse_args()
    app = capture_scene(args.scene, args.stage, args.seconds, args.cols, args.rows,
                        lang=args.lang, character=args.character, skill=args.skill)
    scr = app.render()
    svg = screen_to_svg_fast(scr)
    svg_to_png(svg, args.out)
    print("written", args.out)
