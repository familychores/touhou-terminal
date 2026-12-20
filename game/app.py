"""Application scenes, menus, persistence and the main game loop."""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import sys
import time
from pathlib import Path

from . import core
from .background import Background, THEMES, TITLE_THEME
from .core import (
    ACCENTS, BG, BORDER, CYAN, DIM, FAINT, GOLD, GREEN, ORANGE, PANEL, PANEL_HI, PINK,
    PURPLE, RED, REIMU, SPRITES, STAR, TEXT, WHITE, draw_pixel_text, draw_pixel_text_outline,
    hx, lerp, scale, text_width,
)
from .engine import Screen, Terminal, normalize_keys
from .play import PlaySession, STEP, wrap_text
from .stages import ENDING_LINES, STAGES

VERSION = "1.0.0"
MIN_COLS, MIN_ROWS = 80, 26
REC_COLS, REC_ROWS = 120, 40
RENDER_FPS = 30.0
UPDATE_HZ = 60.0

MODE_TITLE, MODE_HOWTO, MODE_SELECT, MODE_INTRO = "title", "howto", "select", "intro"
MODE_PLAY, MODE_PAUSE, MODE_RESULTS, MODE_GAMEOVER, MODE_ENDING = "play", "pause", "results", "gameover", "ending"

TITLE_ITEMS = ["Начать игру", "Выбор уровня", "Как играть", "Выход"]
PAUSE_ITEMS = ["Продолжить", "Начать заново", "В меню"]
GAMEOVER_ITEMS = ["Повторить стадию", "Выбор уровня", "В меню"]
RESULT_ITEMS_NEXT = ["Следующая стадия", "Повторить", "В меню"]
RESULT_ITEMS_LAST = ["Финал", "Повторить", "В меню"]


# --------------------------------------------------------------------------
# Save data
# --------------------------------------------------------------------------
def default_save_path() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME")
    root = Path(base) if base else Path.home() / ".config"
    return root / "touhou-terminal" / "save.json"


def load_save(path: Path) -> dict:
    data = {"highscore": 0, "stages": {}}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            data["highscore"] = int(raw.get("highscore", 0) or 0)
            stages = raw.get("stages", {})
            if isinstance(stages, dict):
                for k, v in stages.items():
                    if isinstance(v, dict):
                        data["stages"][str(k)] = {
                            "best": int(v.get("best", 0) or 0),
                            "clears": int(v.get("clears", 0) or 0),
                        }
    except Exception:
        pass
    return data


def write_save(path: Path, data: dict) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


# --------------------------------------------------------------------------
# Layout
# --------------------------------------------------------------------------
def compute_layout(cols: int, rows: int) -> tuple[int, int, int]:
    """Return (playfield_px_width, playfield_px_height, sidebar_x_col)."""
    if cols >= 112:
        side_target = 44
    elif cols >= 96:
        side_target = 36
    else:
        side_target = 28
    pf_w = min(72, cols - side_target - 1)
    pf_w = max(36, pf_w)
    if pf_w + 1 + 24 > cols:
        pf_w = max(24, cols - 25)
    side_x = pf_w + 1
    return pf_w, rows * 2, side_x


# --------------------------------------------------------------------------
# App
# --------------------------------------------------------------------------
class App:
    def __init__(self, cols: int = REC_COLS, rows: int = REC_ROWS, save_path: Path | None = None,
                 start_stage: int | None = None, seed: int | None = None) -> None:
        self.cols, self.rows = cols, rows
        self.save_path = save_path or default_save_path()
        self.save = load_save(self.save_path)
        self.seed = seed
        self.rng = random.Random(1234)
        self.running = True
        self.mode = MODE_TITLE
        self.mode_t = 0.0
        self.idx = 0
        self.stage: int = 1
        self.session: PlaySession | None = None
        self.bg_title = Background(cols, rows * 2, TITLE_THEME, seed=11)
        self.bg_scene: Background | None = None
        self.summary: dict | None = None
        self.new_record = False
        self.pf_w, self.pf_h, self.side_x = compute_layout(cols, rows)
        self.ending_t = 0.0
        self.ending_fx: list[dict] = []
        self.ending_fx_t = 0.0
        self.ending_shown = 0
        if start_stage is not None:
            self.idx = 0
            self.start_stage(max(1, min(len(STAGES), start_stage)))

    # ------------------------------------------------------------ small helpers
    def bg_for_stage(self, stage_id: int, cols: int, rows: int) -> Background:
        st = STAGES[stage_id - 1]
        return Background(cols, rows * 2, THEMES[st.theme], seed=50 + stage_id)

    def resize(self, cols: int, rows: int) -> None:
        if (cols, rows) == (self.cols, self.rows):
            return
        old_cols, old_rows = self.cols, self.rows
        self.cols, self.rows = cols, rows
        if cols < MIN_COLS or rows < MIN_ROWS:
            return
        # rebuild backgrounds at new size
        t = self.bg_title.t
        self.bg_title = Background(cols, rows * 2, TITLE_THEME, seed=11)
        self.bg_title.t = t
        if self.bg_scene is not None:
            old = self.bg_scene
            self.bg_scene = Background(cols, rows * 2, old.theme, seed=50 + self.stage)
            self.bg_scene.t = old.t
        self.pf_w, self.pf_h, self.side_x = compute_layout(cols, rows)
        if self.session is not None:
            self.session.set_bounds(self.pf_w, self.pf_h)

    def set_mode(self, mode: str) -> None:
        self.mode = mode
        self.mode_t = 0.0
        self.idx = 0

    def start_stage(self, stage_id: int, intro: bool = True) -> None:
        self.stage = max(1, min(len(STAGES), stage_id))
        self.session = None
        self.summary = None
        if intro:
            self.set_mode(MODE_INTRO)
            self.bg_scene = self.bg_for_stage(self.stage, self.cols, self.rows)
        else:
            self.begin_play()

    def begin_play(self) -> None:
        self.session = PlaySession(
            STAGES[self.stage - 1], self.pf_w, self.pf_h,
            best_score=int(self.save.get("highscore", 0)), seed=self.seed,
        )
        self.set_mode(MODE_PLAY)

    def best_for_stage(self, stage_id: int) -> int:
        return int(self.save.get("stages", {}).get(str(stage_id), {}).get("best", 0))

    def cleared_for_stage(self, stage_id: int) -> int:
        return int(self.save.get("stages", {}).get(str(stage_id), {}).get("clears", 0))

    def record_clear(self, summary: dict) -> bool:
        sid = str(summary["stage"])
        st = self.save.setdefault("stages", {}).setdefault(sid, {"best": 0, "clears": 0})
        new_record = summary["score"] > int(st.get("best", 0))
        st["best"] = max(int(st.get("best", 0)), summary["score"])
        st["clears"] = int(st.get("clears", 0)) + 1
        self.save["highscore"] = max(int(self.save.get("highscore", 0)), summary["score"])
        write_save(self.save_path, self.save)
        return new_record

    def record_gameover(self, summary: dict) -> None:
        self.save["highscore"] = max(int(self.save.get("highscore", 0)), summary["score"])
        write_save(self.save_path, self.save)

    # ================================================================== update
    def update(self, dt: float, keys: list[str]) -> None:
        keys = normalize_keys(keys)
        if "ctrl-c" in keys:
            self.running = False
            return
        if self.cols < MIN_COLS or self.rows < MIN_ROWS:
            return
        self.mode_t += dt
        mode = self.mode
        if mode == MODE_TITLE:
            self.bg_title.update(dt)
            self._menu_keys(keys, TITLE_ITEMS, self._title_confirm)
        elif mode == MODE_HOWTO:
            self.bg_title.update(dt)
            if any(k in keys for k in ("esc", "enter", "space", "backspace", "q")):
                self.set_mode(MODE_TITLE)
        elif mode == MODE_SELECT:
            self.bg_title.update(dt)
            items = [f"stage_{i}" for i in range(1, len(STAGES) + 1)] + ["back"]
            before = self.idx
            self._menu_keys(keys, items, self._select_confirm)
            if self.idx != before:
                pass
        elif mode == MODE_INTRO:
            if self.bg_scene is not None:
                self.bg_scene.update(dt)
            if any(k in keys for k in ("enter", "space", "z")):
                self.mode_t = 99.0
            if self.mode_t >= 2.9:
                self.begin_play()
        elif mode == MODE_PLAY:
            self._update_play(dt, keys)
        elif mode == MODE_PAUSE:
            self._update_pause(dt, keys)
        elif mode == MODE_RESULTS:
            if self.bg_scene is not None:
                self.bg_scene.update(dt)
            items = RESULT_ITEMS_NEXT if self.stage < len(STAGES) else RESULT_ITEMS_LAST
            self._menu_keys(keys, items, self._results_confirm)
        elif mode == MODE_GAMEOVER:
            if self.bg_scene is not None:
                self.bg_scene.update(dt)
            self._menu_keys(keys, GAMEOVER_ITEMS, self._gameover_confirm)
        elif mode == MODE_ENDING:
            self._update_ending(dt, keys)

    def _menu_keys(self, keys: list[str], items: list, confirm) -> None:
        n = len(items)
        changed = False
        for k in keys:
            if k in ("up", "w"):
                self.idx = (self.idx - 1) % n
                changed = True
            elif k in ("down", "s"):
                self.idx = (self.idx + 1) % n
                changed = True
            elif k in ("enter", "space", "z"):
                confirm(self.idx)
                return
            elif k in ("esc", "q", "backspace"):
                if self.mode in (MODE_SELECT, MODE_HOWTO):
                    self.set_mode(MODE_TITLE)
                return
            elif k.isdigit() and self.mode == MODE_SELECT:
                di = int(k) - 1
                if 0 <= di < len(STAGES):
                    self.start_stage(di + 1)
                    return

    def _title_confirm(self, i: int) -> None:
        if i == 0:
            self.start_stage(1)
        elif i == 1:
            self.set_mode(MODE_SELECT)
            self.idx = 0
        elif i == 2:
            self.set_mode(MODE_HOWTO)
        elif i == 3:
            self.running = False

    def _select_confirm(self, i: int) -> None:
        if i < len(STAGES):
            self.start_stage(i + 1)
        else:
            self.set_mode(MODE_TITLE)

    def _update_play(self, dt: float, keys: list[str]) -> None:
        sess = self.session
        if sess is None:
            self.set_mode(MODE_TITLE)
            return
        if "p" in keys or "esc" in keys:
            self.set_mode(MODE_PAUSE)
            return
        if "q" in keys and "shift" in keys:
            self.set_mode(MODE_PAUSE)
            return
        # keep bounds in sync (covers resizes)
        if (sess.W, sess.H) != (self.pf_w, self.pf_h):
            sess.set_bounds(self.pf_w, self.pf_h)
        sess.update(dt, keys)
        if sess.state == "stage_clear":
            self.summary = sess.summary()
            self.summary["new_record"] = self.record_clear(self.summary)
            self.bg_scene = self.bg_for_stage(self.stage, self.cols, self.rows)
            self.bg_scene.t = sess.time
            self.set_mode(MODE_RESULTS)
        elif sess.state == "game_over":
            self.summary = sess.summary()
            self.record_gameover(self.summary)
            self.bg_scene = self.bg_for_stage(self.stage, self.cols, self.rows)
            self.bg_scene.t = sess.time
            self.set_mode(MODE_GAMEOVER)

    def _update_pause(self, dt: float, keys: list[str]) -> None:
        sess = self.session
        if sess is None:
            self.set_mode(MODE_TITLE)
            return
        for k in keys:
            if k in ("p", "esc"):
                self.set_mode(MODE_PLAY)
                return
            if k in ("up", "w"):
                self.idx = (self.idx - 1) % len(PAUSE_ITEMS)
            elif k in ("down", "s"):
                self.idx = (self.idx + 1) % len(PAUSE_ITEMS)
            elif k in ("enter", "space", "z"):
                if self.idx == 0:
                    self.set_mode(MODE_PLAY)
                elif self.idx == 1:
                    self.begin_play()
                else:
                    self.session = None
                    self.bg_title.t = self.bg_title.t
                    self.set_mode(MODE_TITLE)
                return

    def _results_confirm(self, i: int) -> None:
        if i == 0:
            if self.stage < len(STAGES):
                self.start_stage(self.stage + 1)
            else:
                self.start_ending()
        elif i == 1:
            self.start_stage(self.stage)
        else:
            self.session = None
            self.set_mode(MODE_TITLE)

    def _gameover_confirm(self, i: int) -> None:
        if i == 0:
            self.start_stage(self.stage, intro=False)
        elif i == 1:
            self.session = None
            self.set_mode(MODE_SELECT)
            self.idx = self.stage - 1
        else:
            self.session = None
            self.set_mode(MODE_TITLE)

    # ----------------------------------------------------------------- ending
    def start_ending(self) -> None:
        self.set_mode(MODE_ENDING)
        self.ending_t = 0.0
        self.ending_shown = 0
        self.ending_fx = []
        self.ending_fx_t = 0.0
        self.bg_scene = Background(self.cols, self.rows * 2, TITLE_THEME, seed=77)
        self.bg_scene.t = 2.0

    def _update_ending(self, dt: float, keys: list[str]) -> None:
        if self.bg_scene is not None:
            self.bg_scene.update(dt)
        self.ending_t += dt
        # reveal lines
        acc = 0.0
        shown = 0
        for _, dur in ENDING_LINES:
            if self.ending_t >= acc:
                shown += 1
            acc += dur if dur < 50 else 2.5
        self.ending_shown = shown
        # fireworks particles
        self.ending_fx_t -= dt
        if self.ending_fx_t <= 0 and self.ending_t < 13.0:
            self.ending_fx_t = self.rng.uniform(0.25, 0.5)
            cx = self.rng.uniform(self.cols * 0.15, self.cols * 0.85)
            cy = self.rng.uniform(self.rows * 0.15, self.rows * 0.7) * 2
            col = self.rng.choice((GOLD, PINK, CYAN, GREEN, ORANGE, PURPLE))
            for _ in range(26):
                a = self.rng.uniform(0, math.tau)
                sp = self.rng.uniform(10, 38)
                self.ending_fx.append({
                    "x": cx, "y": cy, "vx": math.cos(a) * sp, "vy": math.sin(a) * sp + 8,
                    "life": self.rng.uniform(0.7, 1.3), "max": 1.3,
                    "c": lerp(col, WHITE, self.rng.uniform(0, 0.5)),
                })
        alive = []
        for pt in self.ending_fx:
            pt["life"] -= dt
            if pt["life"] <= 0:
                continue
            pt["x"] += pt["vx"] * dt
            pt["y"] += pt["vy"] * dt
            pt["vy"] += 12 * dt
            pt["vx"] *= max(0.0, 1 - 1.2 * dt)
            alive.append(pt)
        self.ending_fx = alive
        if "esc" in keys or ("enter" in keys and self.ending_t > 12.0):
            self.set_mode(MODE_TITLE)

    # ================================================================== render
    def render(self, cols: int | None = None, rows: int | None = None) -> Screen:
        cols = self.cols if cols is None else cols
        rows = self.rows if rows is None else rows
        if cols < 10 or rows < 3:
            scr = Screen(max(10, cols), max(3, rows))
            scr.clear(PANEL)
            return scr
        if cols < MIN_COLS or rows < MIN_ROWS:
            return self._render_too_small(cols, rows)
        scr = Screen(cols, rows)
        mode = self.mode
        if mode == MODE_TITLE:
            self._render_title(scr)
        elif mode == MODE_HOWTO:
            self._render_howto(scr)
        elif mode == MODE_SELECT:
            self._render_select(scr)
        elif mode == MODE_INTRO:
            self._render_intro(scr)
        elif mode == MODE_PLAY:
            if self.session is not None:
                self.session.render(scr, self.side_x)
        elif mode == MODE_PAUSE:
            if self.session is not None:
                self.session.render(scr, self.side_x)
            self._render_pause(scr)
        elif mode == MODE_RESULTS:
            self._render_results(scr)
        elif mode == MODE_GAMEOVER:
            self._render_gameover(scr)
        elif mode == MODE_ENDING:
            self._render_ending(scr)
        return scr

    # ------------------------------------------------------------- primitives
    def _render_too_small(self, cols: int, rows: int) -> Screen:
        scr = Screen(cols, rows)
        scr.clear(PANEL)
        scr.text_center(rows // 2 - 2, "TOUHOU TERMINAL", RED)
        scr.text_center(rows // 2 - 1, "Окно терминала слишком маленькое", GOLD)
        scr.text_center(rows // 2 + 1, f"Нужно минимум {MIN_COLS}x{MIN_ROWS}, лучше {REC_COLS}x{REC_ROWS}", TEXT)
        scr.text_center(rows // 2 + 2, f"Сейчас: {cols}x{rows}", DIM)
        return scr

    def _dim(self, scr, alpha: float = 0.6) -> None:
        scr.fill_rect_blend(0, 0, scr.w, scr.h, 0x05040C, alpha)

    def _pixel_panel(self, scr, x_col: int, y_row: int, w_cols: int, h_rows: int, accent: int,
                     bg: int = 0x0A0918, inner: bool = True) -> None:
        x_col = max(0, min(x_col, scr.cols - 2))
        w_cols = min(w_cols, scr.cols - x_col)
        y_row = max(0, min(y_row, scr.rows - 2))
        h_rows = min(h_rows, scr.rows - y_row)
        scr.fill_rect_blend(x_col, y_row * 2, w_cols, h_rows * 2, 0x020208, 0.35)
        scr.fill_rect(x_col + 1, y_row * 2 + 1, w_cols - 1, h_rows * 2, 0x020208, 0.4)
        scr.fill_rect(x_col, y_row * 2, w_cols, h_rows * 2, bg)
        scr.outline_rect(x_col, y_row * 2, w_cols, h_rows * 2, accent)
        if inner and w_cols > 4 and h_rows > 3:
            scr.outline_rect(x_col + 1, y_row * 2 + 1, w_cols - 2, h_rows * 2 - 2, scale(accent, 0.3))

    def _render_menu(self, scr, x_col: int, y_row: int, w_cols: int, items: list[str], idx: int,
                     accent: int, bg: int = 0x0A0918, pad: int = 2) -> None:
        for i, item in enumerate(items):
            row = y_row + i
            selected = i == idx
            if selected:
                scr.fill_rect(x_col, row * 2, w_cols, 2, lerp(bg, accent, 0.28))
                scr.fill_rect(x_col, row * 2, 1, 2, accent)
                scr.fill_rect(x_col + w_cols - 1, row * 2, 1, 2, accent)
                label = f"> {item} <"
                scr.text_center(row, label[:w_cols - 2], lerp(accent, WHITE, 0.45), lerp(bg, accent, 0.28),
                                w_cols, x_col)
            else:
                scr.text_center(row, item[:w_cols - 2], TEXT, bg, w_cols, x_col)

    # ---------------------------------------------------------------- title
    def _render_title(self, scr) -> None:
        cols, rows, W, H = scr.cols, scr.rows, scr.w, scr.h
        self.bg_title.update(0)
        self.bg_title.w, self.bg_title.h = cols, rows * 2
        self.bg_title.draw(scr)

        # giant moon behind logo is part of bg; draw characters
        t = self.bg_title.t
        k = 3 if cols >= 104 and rows >= 34 else 2
        if k == 3 and cols < 112:
            k = 2
        # side characters
        reimu_k = 3 if (H >= 72 and cols >= 104) else 2
        remi_k = reimu_k
        ry = H * 0.7 + math.sin(t * 1.4) * 1.5
        rx = cols * 0.15 if reimu_k == 3 else cols * 0.13
        REIMU.scaled(reimu_k).draw_centered(scr, rx, ry)
        remi = SPRITES["remilia"].scaled(remi_k)
        remi.draw_centered(scr, cols - rx, ry + math.sin(t * 1.4 + 1.3) * 1.5)


        # logo
        y_logo = max(3, int(H * 0.055))
        scale1 = 3 if (cols >= 104 and rows >= 34) else 2
        sp1 = 2 if scale1 == 3 else 1
        w1 = text_width("TOUHOU", scale1, sp1)
        x1 = max(0, (cols - w1) // 2)
        grad1 = [0xFFFFFF, 0xFFF0F6, 0xFFD1E2, 0xFF9DBF, 0xFF6B93, 0xFF476E, 0xD92B57]
        draw_pixel_text_outline(scr, x1, y_logo, "TOUHOU", grad1, 0x2A0716, scale1, sp1)
        y2 = y_logo + 7 * scale1 + (4 if scale1 == 3 else 3)
        scale2 = 2 if cols >= 100 else 1
        sp2 = 1
        w2 = text_width("TERMINAL", scale2, sp2)
        x2 = max(0, (cols - w2) // 2)
        grad2 = [0xE9FBFF, 0xB8F3FF, 0x8FE7FF, 0x7BDBFF, 0x6FCBFF, 0x66B8FF, 0x5A9CFF]
        draw_pixel_text_outline(scr, x2, y2, "TERMINAL", grad2, 0x061326, scale2, sp2)
        sub_row = (y2 + 7 * scale2) // 2 + 1
        sub = "~  данмаку в твоём терминале  ~"
        if sub_row + 8 < rows:
            scr.text_center(sub_row, sub, TEXT, None)
            scr.text_center(sub_row + 1, "Три стадии · три босса · один терминал", DIM, None)

        # menu panel
        mw = min(36, cols - 6)
        mh = len(TITLE_ITEMS) + 4
        mx = (cols - mw) // 2
        my = max(sub_row + 4, int(rows * 0.5))
        my = min(my, rows - mh - 3)
        accent = lerp(RED, PINK, 0.35 + 0.2 * math.sin(t * 2.0))
        self._pixel_panel(scr, mx, my, mw, mh, accent, bg=0x0A0818)
        scr.text_center(my, " ✦ ГЛАВНОЕ МЕНЮ ✦ ".replace("✦", "*")[: mw - 4], accent, 0x0A0818, mw, mx)
        self._render_menu(scr, mx + 2, my + 2, mw - 4, TITLE_ITEMS, self.idx, accent, 0x0A0818)

        # footer
        hi = int(self.save.get("highscore", 0))
        foot = f"Рекорд: {hi:09d}   |   W/S или стрелки — выбор, Enter — ОК"
        if rows - 1 >= my + mh + 1:
            scr.text_center(rows - 2, foot[: cols - 2], DIM, None)
            scr.text_center(rows - 1, "Фанатская игра по мотивам Touhou Project · v" + VERSION, FAINT, None)

    # ---------------------------------------------------------------- howto
    def _render_howto(self, scr) -> None:
        self.bg_title.draw(scr)
        self._dim(scr, 0.72)
        cols, rows = scr.cols, scr.rows
        pw = min(cols - 4, 86)
        ph = min(rows - 2, 24)
        px = (cols - pw) // 2
        py = max(1, (rows - ph) // 2)
        accent = CYAN
        self._pixel_panel(scr, px, py, pw, ph, accent, bg=0x090817)
        scr.text_center(py, " * КАК ИГРАТЬ * ", accent, 0x090817, pw, px)
        lines: list[tuple[str, int]] = [
            ("ЦЕЛЬ", GOLD),
            ("Пройти три стадии, победить боссов и не потерять все жизни.", TEXT),
            ("", TEXT),
            ("УПРАВЛЕНИЕ", GOLD),
            ("Стрелки / WASD — движение. Удерживай клавишу для полёта.", TEXT),
            ("Z или Пробел — переключить ФОКУС: медленно, зато видно хитбокс.", CYAN),
            ("Стрельба идёт сама. X — бомба: чистит экран, бьёт врагов, даёт неуязвимость.", TEXT),
            ("P / Esc — пауза. Enter — подтвердить или пропустить диалог.", TEXT),
            ("", TEXT),
            ("ТОНКОСТИ", GOLD),
            ("Graze: пролетай вплотную к пулям — растут очки и счётчик граза.", TEXT),
            ("Красные P — сила выстрелов (до 4 уровня). Синие ромбы — очки.", TEXT),
            ("Spell Card: победи фазу босса без попаданий и бомб — крупный бонус!", PINK),
            ("", TEXT),
            ("Совет: в тесных местах включай фокус и ищи щель между залпами.", DIM),
        ]
        inner_w = pw - 6
        row = py + 2
        for text, col in lines:
            if row >= py + ph - 3:
                break
            if text == "":
                row += 1
                continue
            if col == GOLD and text.isupper():
                scr.text(px + 3, row, text, col, 0x090817)
                scr.text(px + 3 + len(text), row, " " + "─" * max(0, inner_w - len(text) - 1), scale(col, 0.35), 0x090817)
                row += 1
                continue
            for ln in wrap_text(text, inner_w):
                if row >= py + ph - 2:
                    break
                scr.text(px + 3, row, ln, col, 0x090817)
                row += 1
        scr.text_center(py + ph - 2, "Enter / Esc — назад", DIM, 0x090817, pw, px)

    # ---------------------------------------------------------------- stage select
    def _render_select(self, scr) -> None:
        self.bg_title.draw(scr)
        self._dim(scr, 0.72)
        cols, rows = scr.cols, scr.rows
        pw = min(cols - 4, 84)
        ph = min(rows - 2, 22)
        px = (cols - pw) // 2
        py = max(1, (rows - ph) // 2)
        accent = GOLD
        self._pixel_panel(scr, px, py, pw, ph, accent, bg=0x090817)
        scr.text_center(py, " * ВЫБОР УРОВНЯ * ", accent, 0x090817, pw, px)
        card_y = py + 2
        card_w = pw - 4
        card_h = 4
        for i, st in enumerate(STAGES):
            y = card_y + i * (card_h + 1)
            col = ACCENTS.get(st.boss_color, CYAN)
            sel = i == self.idx
            card_bg = lerp(0x090817, col, 0.2) if sel else 0x090817
            if sel:
                scr.fill_rect(px + 2, y * 2, card_w, card_h * 2, card_bg)
                scr.outline_rect(px + 2, y * 2, card_w, card_h * 2, col)
            else:
                scr.outline_rect(px + 2, y * 2, card_w, card_h * 2, scale(BORDER, 0.85))
            marker = ">" if sel else " "
            # opaque background keeps the text readable where a row shares a
            # pixel line with the card's top border
            scr.text(px + 4, y, f"{marker} {st.id}. {st.title}", lerp(col, WHITE, 0.45) if sel else TEXT, card_bg)
            scr.text_right(px + 2 + card_w - 2, y, f"STAGE {st.id}", col if sel else DIM, card_bg)
            best = self.best_for_stage(st.id)
            clears = self.cleared_for_stage(st.id)
            clear_mark = "ПРОЙДЕНА" if clears else "не пройдена"
            line2 = f"   Босс: {st.boss_name} — {st.boss_title}   |   {clear_mark}"
            scr.text(px + 4, y + 1, line2[: card_w - 4], DIM, card_bg)
            line3 = f"   Лучший результат: {best:09d}"
            scr.text(px + 4, y + 2, line3[: card_w - 4], GOLD if sel else FAINT, card_bg)
        back_y = card_y + len(STAGES) * (card_h + 1) + 1
        sel_back = self.idx == len(STAGES)
        back_bg = lerp(0x090817, accent, 0.22) if sel_back else 0x090817
        if sel_back:
            scr.fill_rect(px + 2, back_y * 2, card_w, 2, back_bg)
        scr.text_center(back_y, "> Назад <" if sel_back else "Назад", GOLD if sel_back else DIM, back_bg, card_w, px + 2)
        scr.text_center(py + ph - 2, "W/S — выбор, Enter — старт, 1-3 — быстрый выбор, Esc — назад", DIM, 0x090817, pw, px)

    # ---------------------------------------------------------------- intro
    def _render_intro(self, scr) -> None:
        cols, rows, W, H = scr.cols, scr.rows, scr.w, scr.h
        st = STAGES[self.stage - 1]
        accent = ACCENTS.get(st.theme, CYAN)
        if self.bg_scene is None or self.bg_scene.w != cols or self.bg_scene.h != rows * 2:
            t = self.bg_scene.t if self.bg_scene is not None else 0.0
            self.bg_scene = Background(cols, rows * 2, THEMES[st.theme], seed=50 + self.stage)
            self.bg_scene.t = t
        self.bg_scene.draw(scr)
        self._dim(scr, 0.35)
        t = self.mode_t
        k = min(1.0, t / 0.35, (2.9 - t) / 0.35) if t < 2.9 else 1.0
        k = max(0.0, k)

        # big decorative moon ring behind title
        cx, cy = cols / 2.0, H * 0.36
        rr = min(cols, H) * 0.26
        scr.circle(cx, cy, rr, accent, alpha=0.07 * k, soft=rr * 0.5)
        for i in range(3):
            a0 = self.bg_scene.t * 0.6 + i * math.tau / 3
            scr.circle(cx + math.cos(a0) * rr, cy + math.sin(a0) * rr * 0.55, 1.6, accent, alpha=0.8 * k, soft=1.5)

        # STAGE N in pixel font, picking the biggest size that fits the window
        label = f"STAGE {st.id}"
        sc, sp = 1, 1
        for cand_sc, cand_sp in ((3, 2), (3, 1), (2, 2), (2, 1), (1, 1)):
            if text_width(label, cand_sc, cand_sp) <= cols - 8:
                sc, sp = cand_sc, cand_sp
                break
        w1 = text_width(label, sc, sp)
        x1 = max(0, (cols - w1) // 2)
        y_px = max(3, int(H * 0.065))
        grad = [WHITE, lerp(WHITE, accent, 0.35), accent, lerp(accent, st_color_dark(st), 0.35), st_color_dark(st), lerp(accent, PURPLE, 0.4), accent]
        draw_pixel_text_outline(scr, x1, y_px, label, grad, 0x05040C, sc, sp)

        # title in spaced letters
        title = st.title.upper()
        spaced = " ".join(title)
        row_t = (y_px + 7 * sc) // 2 + 2
        if len(spaced) > cols - 4:
            spaced = title
        if row_t + 3 < rows:
            scr.text_center(row_t, spaced, WHITE, None)
            scr.text_center(row_t + 1, st.subtitle, accent, None)
            dw = min(cols - 12, 44)
            dx = (cols - dw) // 2
            scr.text(dx, row_t + 2, "─" * dw, scale(accent, 0.6), None)

        # boss card
        by = row_t + 4
        box_w = min(cols - 6, 76)
        bx = (cols - box_w) // 2
        big_card = box_w >= 58 and rows - by >= 18
        box_h = 17 if big_card else 10
        if by + box_h < rows:
            self._pixel_panel(scr, bx, by, box_w, box_h, scale(accent, 0.8), bg=0x090817)
            spr = SPRITES.get(st.boss_sprite)
            boss_col = lerp(ACCENTS.get(st.boss_color, accent), WHITE, 0.35)
            if big_card:
                tx = bx + 19
                inner_w = bx + box_w - 3 - tx
                if spr is not None:
                    spr.scaled(2).draw_centered(scr, bx + 9, (by + box_h / 2.0) * 2 - 1 + math.sin(t * 2.0) * 1.5)
                scr.text(tx, by + 2, "БОСС", DIM, 0x090817)
                scr.text(tx, by + 3, st.boss_name, boss_col, 0x090817)
                scr.text(tx, by + 4, st.boss_title, DIM, 0x090817)
                qlines = wrap_text(f"«{st.boss_line}»", inner_w)
                for i, ln in enumerate(qlines[:3]):
                    scr.text(tx, by + 6 + i, ln, TEXT, 0x090817)
                scr.text(tx, by + 10, "SPELL CARDS", accent, 0x090817)
                scr.text(tx + 11, by + 10, " " + "─" * max(0, inner_w - 12), scale(accent, 0.35), 0x090817)
                _, spec = st.build()
                for i, phase in enumerate(spec.phases[:4]):
                    if phase.spell:
                        scr.text(tx, by + 11 + i, ("* " + phase.name)[:inner_w], lerp(accent, WHITE, 0.3), 0x090817)
                    else:
                        scr.text(tx, by + 11 + i, ("- " + phase.name + "  (атака)")[:inner_w], DIM, 0x090817)
            else:
                tx = bx + 8
                inner_w = bx + box_w - 2 - tx
                if spr is not None:
                    spr.draw_centered(scr, bx + 4, (by + box_h / 2.0) * 2 - 1)
                scr.text(tx, by + 1, st.boss_name, boss_col, 0x090817)
                scr.text(tx, by + 2, st.boss_title, DIM, 0x090817)
                qlines = wrap_text(f"«{st.boss_line}»", inner_w)
                for i, ln in enumerate(qlines[:3]):
                    scr.text(tx, by + 4 + i, ln, TEXT, 0x090817)
        hint = "Enter — начать сразу"
        if rows - 2 > by + box_h:
            scr.text_center(rows - 2, hint, DIM, None)

    # ---------------------------------------------------------------- pause overlay
    def _render_pause(self, scr) -> None:
        self._dim(scr, 0.62)
        cols, rows = scr.cols, scr.rows
        pw = min(44, cols - 6)
        ph = len(PAUSE_ITEMS) + 6
        px = (cols - pw) // 2
        py = (rows - ph) // 2
        accent = GOLD
        self._pixel_panel(scr, px, py, pw, ph, accent, bg=0x0A0918)
        scr.text_center(py, " * ПАУЗА * ", accent, 0x0A0918, pw, px)
        scr.text_center(py + 1, f"Стадия {self.stage}: {STAGES[self.stage - 1].title}", DIM, 0x0A0918, pw, px)
        self._render_menu(scr, px + 2, py + 3, pw - 4, PAUSE_ITEMS, self.idx, accent, 0x0A0918)
        scr.text_center(py + ph - 2, "P / Esc — вернуться в игру", DIM, 0x0A0918, pw, px)

    # ---------------------------------------------------------------- results
    def _render_results(self, scr) -> None:
        cols, rows, W, H = scr.cols, scr.rows, scr.w, scr.h
        st = STAGES[self.stage - 1]
        accent = ACCENTS.get(st.theme, CYAN)
        if self.bg_scene is not None:
            if self.bg_scene.w != cols or self.bg_scene.h != rows * 2:
                t = self.bg_scene.t
                self.bg_scene = Background(cols, rows * 2, THEMES[st.theme], seed=50 + self.stage)
                self.bg_scene.t = t
            self.bg_scene.draw(scr)
        self._dim(scr, 0.58)
        sm = self.summary or {}
        pw = min(cols - 4, 74)
        ph = min(rows - 2, 21)
        px = (cols - pw) // 2
        py = max(1, (rows - ph) // 2)
        self._pixel_panel(scr, px, py, pw, ph, accent, bg=0x090817)
        scr.text_center(py, " * СТАДИЯ ПРОЙДЕНА * ", lerp(accent, WHITE, 0.35), 0x090817, pw, px)
        scr.text_center(py + 1, f"STAGE {st.id} — {st.title}", DIM, 0x090817, pw, px)
        title = "Spell Card Master!" if sm.get("spell_all") else ("Блестяще!" if sm.get("captured", 0) >= max(1, sm.get("spells", 1) - 1) else "Стадия очищена!")
        scr.text_center(py + 3, title, GOLD, 0x090817, pw, px)

        # stats two columns
        lines = [
            ("Очки", f"{sm.get('score', 0):09d}", GOLD, True),
            ("Graze", f"{sm.get('graze', 0)}", CYAN, False),
            ("Время", f"{sm.get('time', 0):.1f} с", TEXT, False),
            ("Попадания", f"{sm.get('hits', 0)}", RED if sm.get("hits", 0) else GREEN, False),
            ("Бомбы", f"{sm.get('bombs', 0)}", PINK if sm.get("bombs", 0) else GREEN, False),
            ("Spell Cards", f"{sm.get('captured', 0)} / {sm.get('spells', 0)}", GOLD, False),
        ]
        col_w = (pw - 8) // 2
        for i, (label, val, col, big) in enumerate(lines):
            col_i = i % 2
            row_i = i // 2
            cx = px + 4 + col_i * (col_w + 2)
            ry = py + 5 + row_i
            scr.text(cx, ry, label, DIM, 0x090817)
            scr.text_right(cx + col_w, ry, val, col, 0x090817)
        # separator
        scr.text(px + 3, py + 9, "─" * (pw - 6), scale(BORDER, 1.0), 0x090817)
        if sm.get("new_record"):
            scr.text_center(py + 10, "НОВЫЙ РЕКОРД СТАДИИ!", GOLD, 0x090817, pw, px)
        else:
            best = self.best_for_stage(self.stage)
            scr.text_center(py + 10, f"Лучший результат: {best:09d}", DIM, 0x090817, pw, px)
        items = RESULT_ITEMS_NEXT if self.stage < len(STAGES) else RESULT_ITEMS_LAST
        menu_y = py + 12
        self._render_menu(scr, px + 8, menu_y, pw - 16, items, self.idx, accent, 0x090817)
        scr.text_center(py + ph - 2, "W/S — выбор, Enter — ОК", FAINT, 0x090817, pw, px)

    # ---------------------------------------------------------------- game over
    def _render_gameover(self, scr) -> None:
        cols, rows = scr.cols, scr.rows
        st = STAGES[self.stage - 1]
        accent = RED
        if self.bg_scene is not None:
            if self.bg_scene.w != cols or self.bg_scene.h != rows * 2:
                t = self.bg_scene.t
                self.bg_scene = Background(cols, rows * 2, THEMES[st.theme], seed=50 + self.stage)
                self.bg_scene.t = t
            self.bg_scene.draw(scr)
        self._dim(scr, 0.68)
        sm = self.summary or {}
        pw = min(cols - 4, 62)
        ph = min(rows - 2, 19)
        px = (cols - pw) // 2
        py = max(1, (rows - ph) // 2)
        self._pixel_panel(scr, px, py, pw, ph, accent, bg=0x0C0714)
        # (footer goes on the row just above the bottom border)
        scr.text_center(py, " * ИГРА ОКОНЧЕНА * ", lerp(accent, PINK, 0.4), 0x0C0714, pw, px)
        scr.text_center(py + 1, f"STAGE {st.id} — {st.title}", DIM, 0x0C0714, pw, px)
        scr.text_center(py + 3, f"«{STAGES[self.stage - 1].boss_line}»"[: pw - 6], FAINT, 0x0C0714, pw, px)
        rows_s = [
            ("Очки", f"{sm.get('score', 0):09d}", GOLD),
            ("Graze", f"{sm.get('graze', 0)}", CYAN),
            ("Попадания", f"{sm.get('hits', 0)}", RED),
            ("Spell Cards", f"{sm.get('captured', 0)} / {sm.get('spells', 0)}", GOLD),
        ]
        for i, (label, val, col) in enumerate(rows_s):
            ry = py + 5 + i
            scr.text(px + 5, ry, label, DIM, 0x0C0714)
            scr.text_right(px + pw - 5, ry, val, col, 0x0C0714)
        scr.text(px + 3, py + 9, "─" * (pw - 6), BORDER, 0x0C0714)
        self._render_menu(scr, px + 8, py + 10, pw - 16, GAMEOVER_ITEMS, self.idx, accent, 0x0C0714)
        scr.text_center(py + ph - 2, "Не сдавайся — попробуй ещё раз!", DIM, 0x0C0714, pw, px)

    # ---------------------------------------------------------------- ending
    def _render_ending(self, scr) -> None:
        cols, rows, W, H = scr.cols, scr.rows, scr.w, scr.h
        if self.bg_scene is not None:
            if self.bg_scene.w != cols or self.bg_scene.h != rows * 2:
                t = self.bg_scene.t
                self.bg_scene = Background(cols, rows * 2, TITLE_THEME, seed=77)
                self.bg_scene.t = t
            self.bg_scene.draw(scr)
        # fireworks
        for pt in self.ending_fx:
            x, y = int(pt["x"]), int(pt["y"])
            kk = max(0.0, pt["life"] / pt["max"])
            c = scale(pt["c"], 0.4 + 0.6 * kk)
            scr.add(x, y, c, 1.0)
            scr.add(x + 1, y, c, 0.45 * kk)
            scr.add(x - 1, y, c, 0.45 * kk)
            scr.add(x, y + 1, c, 0.45 * kk)
            scr.add(x, y - 1, c, 0.45 * kk)
        self._dim(scr, 0.25)

        # cast: hero + three bosses on the right half
        rx = cols * 0.74 if cols >= 100 else cols * 0.78
        REIMU.scaled(2).draw_centered(scr, rx, H * 0.70 + math.sin(self.ending_t * 1.4) * 1.5)
        s2 = 2 if (cols >= 100 and rows >= 34) else 1
        cirno = SPRITES["cirno"].scaled(s2)
        meiling = SPRITES["meiling"].scaled(s2)
        remi = SPRITES["remilia"].scaled(s2)
        c_mid = cols * 0.56 if cols >= 100 else cols * 0.66
        cirno.draw_centered(scr, c_mid, H * 0.34 + math.sin(self.ending_t * 1.8) * 1.5)
        meiling.draw_centered(scr, cols * 0.84, H * 0.26 + math.sin(self.ending_t * 1.6 + 1.0) * 1.5)
        remi.draw_centered(scr, cols * 0.93, H * 0.50 + math.sin(self.ending_t * 1.5 + 2.0) * 1.5)

        grad = [WHITE, 0xFFC2DC, 0xFF7BA8, 0xFF4D7A, 0xFF3D6A, 0xD92B57, 0xB01F48]
        grad2 = [0xE9FBFF, 0xB8F3FF, 0x8FE7FF, 0x7BDBFF, 0x6FCBFF, 0x66B8FF, 0x5A9CFF]
        tall = rows >= 34 and cols >= 90
        if tall:
            # pixel logo stacked in the top-left corner
            x_logo = max(2, int(cols * 0.04))
            y_logo = 3
            draw_pixel_text_outline(scr, x_logo, y_logo, "TOUHOU", grad, 0x1A0612, 2, 1)
            y_t = y_logo + 14 + 2
            draw_pixel_text_outline(scr, x_logo, y_t, "TERMINAL", grad2, 0x061326, 1, 2)
            py = max(y_t // 2 + 5, int(rows * 0.40))
        else:
            logo = "TOUHOU TERMINAL"
            lw = text_width(logo, 1, 1)
            draw_pixel_text_outline(scr, max(0, (cols - lw) // 2), 2, logo, grad, 0x1A0612, 1, 1)
            py = 7

        # text panel
        px = max(2, int(cols * 0.04))
        left_w = max(30, min(56, int(cols * 0.5)))
        ph = max(8, min(rows - py - 3, 17))
        self._pixel_panel(scr, px, py, left_w, ph, PINK, bg=0x090817)
        row = py + 2
        max_row = py + ph - 4
        acc = 0.0
        for i, (line, dur) in enumerate(ENDING_LINES):
            if self.ending_t < acc:
                break
            for ln in wrap_text(line, left_w - 6):
                if row > max_row:
                    break
                fade = min(1.0, (self.ending_t - acc) / 0.6)
                scr.text(px + 3, row, ln, lerp(0x090817, TEXT if i < 3 else GOLD, fade), 0x090817)
                row += 1
            row += 1
            acc += dur if dur < 50 else 2.5
        if self.ending_t > 12.0:
            scr.text_center(py + ph - 2, "* Enter — в главное меню *", GOLD, 0x090817, left_w, px)
        scr.text_center(rows - 1, "Фанатская игра · Touhou Project принадлежит ZUN / Team Shanghai Alice", FAINT, None)


def st_color_dark(st) -> int:
    return {"ice": 0x1F4F9A, "garden": 0x8A5A1A, "scarlet": 0x7A1028}.get(st.theme, 0x333333)


# --------------------------------------------------------------------------
# Main loop
# --------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="touhou.py",
        description="Touhou Terminal — данмаку-игра в терминале (truecolor, без зависимостей).",
    )
    p.add_argument("--version", action="version", version=f"Touhou Terminal {VERSION}")
    p.add_argument("--stage", type=int, metavar="N", help="сразу начать с указанной стадии (1-3)")
    p.add_argument("--reset-save", action="store_true", help="сбросить рекорды и прогресс")
    p.add_argument("--save-file", metavar="PATH", help="альтернативный файл сохранения")
    p.add_argument("--seed", type=int, help="фиксированный seed случайности")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    save_path = Path(args.save_file).expanduser() if args.save_file else default_save_path()
    if args.reset_save:
        try:
            save_path.unlink()
        except FileNotFoundError:
            pass
        except OSError as exc:
            print(f"Не удалось удалить сохранение: {exc}", file=sys.stderr)
    if not sys.stdout.isatty() or not sys.stdin.isatty():
        print("Touhou Terminal нужно запускать в настоящем терминале (stdin/stdout — TTY).", file=sys.stderr)
        print("Попробуй: python3 touhou.py", file=sys.stderr)
        return 2

    term = Terminal()
    app = App(save_path=save_path, start_stage=args.stage, seed=args.seed)
    cols, rows = term.size()
    app.resize(cols, rows)

    last_time = time.monotonic()
    next_update = last_time
    next_render = last_time
    pending: list[str] = []
    frame_prev = None

    def _leave(signum=None, frame=None):
        raise KeyboardInterrupt

    import signal
    try:
        signal.signal(signal.SIGTERM, _leave)
        signal.signal(signal.SIGHUP, _leave)
    except Exception:
        pass

    try:
        term.enter()
        while app.running:
            now = time.monotonic()
            # 1) poll input every iteration (never starve it, even if drawing is slow)
            wait = max(0.0, min(0.05, next_update - now))
            pending.extend(term.poll_keys(wait))
            # resize check
            ncols, nrows = term.size()
            if (ncols, nrows) != (app.cols, app.rows):
                app.resize(ncols, nrows)
                term.out.write("\x1b[2J")
                term.out.flush()
                frame_prev = None
                cols, rows = ncols, nrows
            now = time.monotonic()
            if now < next_update:
                continue
            # 2) fixed-step logic updates, capped so a slow terminal cannot
            #    spiral into an ever-growing backlog
            steps = 0
            while now >= next_update and steps < 5:
                keys = pending
                pending = []
                app.update(STEP, keys)
                next_update += STEP
                steps += 1
            if next_update < now - 0.12:
                next_update = now
            if not app.running:
                break
            # 3) render at RENDER_FPS
            if now >= next_render:
                scr = app.render()
                frame = scr.to_ansi()
                term.draw(frame)
                next_render = now + 1.0 / RENDER_FPS
                if now - next_render > 0.25:
                    next_render = now + 1.0 / RENDER_FPS
    except KeyboardInterrupt:
        pass
    finally:
        term.leave()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
