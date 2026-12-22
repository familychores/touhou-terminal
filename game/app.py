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

from . import core, i18n
from .background import Background, THEMES, TITLE_THEME
from .chars import (
    CHARACTER_ORDER, CHARACTERS, SKILL_ORDER, SKILLS,
    char_bomb, char_name, char_role, skill_desc, skill_name,
)
from .core import (
    ACCENTS, BG, BORDER, CYAN, DIM, FAINT, GOLD, GREEN, ORANGE, PANEL, PANEL_HI, PINK,
    PURPLE, RED, REIMU, SPRITES, STAR, TEXT, WHITE, draw_pixel_text, draw_pixel_text_outline,
    hx, lerp, scale, text_width,
)
from .engine import Screen, Terminal, clip_width, dwidth, normalize_keys, wrap_text
from .i18n import (
    LANG_ORDER, lang_name, next_lang, normalize_lang, phase_text, quote, set_lang,
    stage_text, t,
)
from .play import PlaySession, STEP
from .stages import ENDING_LINES, STAGES

VERSION = "2.3.0"
MIN_COLS, MIN_ROWS = 80, 26
REC_COLS, REC_ROWS = 120, 40
RENDER_FPS = 30.0
UPDATE_HZ = 60.0

MODE_TITLE, MODE_HOWTO, MODE_SELECT, MODE_INTRO = "title", "howto", "select", "intro"
MODE_PLAY, MODE_PAUSE, MODE_RESULTS, MODE_GAMEOVER, MODE_ENDING = "play", "pause", "results", "gameover", "ending"
MODE_CHAR = "char"

PAUSE_ITEMS = ["menu.resume", "menu.restart", "menu.totitle"]
GAMEOVER_ITEMS = ["menu.retry", "menu.stages", "menu.totitle"]
RESULT_ITEMS_NEXT = ["menu.next", "menu.restart", "menu.totitle"]
RESULT_ITEMS_LAST = ["menu.finale", "menu.restart", "menu.totitle"]

PLAYER_COLORS = {"reimu": RED, "marisa": GOLD, "sakuya": CYAN}


# --------------------------------------------------------------------------
# Save data
# --------------------------------------------------------------------------
def default_save_path() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME")
    root = Path(base) if base else Path.home() / ".config"
    return root / "touhou-terminal" / "save.json"


def _clean_choice(value, choices) -> str | None:
    if isinstance(value, str) and value in choices:
        return value
    return None


def load_save(path: Path) -> dict:
    data = {
        "highscore": 0, "stages": {},
        "lang": i18n.DEFAULT_LANG, "muted": False,
        "character": "reimu", "skill": "orb",
    }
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
            data["lang"] = normalize_lang(raw.get("lang")) if raw.get("lang") is not None else i18n.DEFAULT_LANG
            data["muted"] = bool(raw.get("muted", False))
            ch = _clean_choice(raw.get("character"), CHARACTER_ORDER)
            if ch is not None:
                data["character"] = ch
            sk = _clean_choice(raw.get("skill"), SKILL_ORDER)
            if sk is not None:
                data["skill"] = sk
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


def _boss_track(stage_id: int) -> str:
    if stage_id == 1:
        return "cirno"
    if stage_id == 2:
        return "meiling"
    if stage_id == 3:
        return "remilia"
    if stage_id == 4:
        return "patchouli"
    if stage_id == 5:
        return "sakuya"
    return "final"


# --------------------------------------------------------------------------
# App
# --------------------------------------------------------------------------
class App:
    def __init__(self, cols: int = REC_COLS, rows: int = REC_ROWS, save_path: Path | None = None,
                 start_stage: int | None = None, seed: int | None = None, audio=None,
                 lang: str | None = None, character: str | None = None,
                 skill: str | None = None) -> None:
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
        self.audio = audio

        # language: explicit arg > saved setting > English
        if lang is not None:
            code = normalize_lang(lang)
        else:
            code = normalize_lang(self.save.get("lang", i18n.DEFAULT_LANG))
        self.lang: str = code
        set_lang(code)

        # character & skill
        ch = _clean_choice(character, CHARACTER_ORDER)
        if ch is None:
            ch = _clean_choice(self.save.get("character"), CHARACTER_ORDER) or "reimu"
        sk = _clean_choice(skill, SKILL_ORDER)
        if sk is None:
            sk = _clean_choice(self.save.get("skill"), SKILL_ORDER) or "orb"
        self.character = ch
        self.skill = sk
        self.char_idx = CHARACTER_ORDER.index(ch)
        self.skill_idx = SKILL_ORDER.index(sk)
        self.char_col = 0
        self.pending_stage = 1
        self.char_back = MODE_TITLE
        self.char_return_idx = 0

        self.muted = bool(self.save.get("muted", False))
        self._apply_mute()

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
        else:
            self._sync_music()

    # ------------------------------------------------------------ localization
    def _t(self, key: str, **kw) -> str:
        return t(key, self.lang, **kw)

    def _st(self, stage, field_name: str, **kw) -> str:
        return stage_text(stage, field_name, lang=self.lang, **kw)

    def _stage_title(self, st) -> str:
        return self._st(st, "title")

    # ------------------------------------------------------------ audio helpers
    def _ui_sfx(self, name: str) -> None:
        if self.audio is not None:
            try:
                self.audio.sfx(name)
            except Exception:
                pass

    def _apply_mute(self) -> None:
        if self.audio is not None:
            try:
                self.audio.set_muted(self.muted)
            except Exception:
                pass

    def toggle_mute(self) -> None:
        self.muted = not self.muted
        self._apply_mute()
        self.save["muted"] = self.muted
        write_save(self.save_path, self.save)

    def _sync_music(self) -> None:
        a = self.audio
        if a is None:
            return
        mode = self.mode
        key: str | None
        if mode in (MODE_TITLE, MODE_HOWTO, MODE_SELECT, MODE_CHAR):
            key = "title"
        elif mode in (MODE_INTRO, MODE_PLAY, MODE_PAUSE, MODE_RESULTS):
            key = f"stage{self.stage}"
            sess = self.session
            boss = sess.boss if sess is not None else None
            if boss is not None and boss.state in ("entering", "dialog", "active", "phase_end"):
                key = _boss_track(self.stage)
        elif mode == MODE_GAMEOVER:
            key = "gameover"
        elif mode == MODE_ENDING:
            key = "ending"
        else:
            key = None
        try:
            a.play_music(key)
        except Exception:
            pass

    def cycle_language(self) -> None:
        self.lang = next_lang(self.lang)
        set_lang(self.lang)
        self.save["lang"] = self.lang
        write_save(self.save_path, self.save)
        self._ui_sfx("menu_ok")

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
        t_ = self.bg_title.t
        self.bg_title = Background(cols, rows * 2, TITLE_THEME, seed=11)
        self.bg_title.t = t_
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
        self._sync_music()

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
            character=self.character, skill=self.skill, audio=self.audio,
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

    # ------------------------------------------------------------ menu helpers
    def _title_items(self) -> list[str]:
        return [
            self._t("menu.start"),
            self._t("menu.stages"),
            self._t("menu.howto"),
            self._t("menu.language", name=lang_name(self.lang)),
            self._t("menu.quit"),
        ]

    def _pause_items(self) -> list[str]:
        return [self._t(k) for k in PAUSE_ITEMS]

    def _gameover_items(self) -> list[str]:
        return [self._t(k) for k in GAMEOVER_ITEMS]

    def _result_items(self) -> list[str]:
        keys = RESULT_ITEMS_NEXT if self.stage < len(STAGES) else RESULT_ITEMS_LAST
        return [self._t(k) for k in keys]

    def _persist_settings(self) -> None:
        self.save["lang"] = self.lang
        self.save["muted"] = self.muted
        self.save["character"] = self.character
        self.save["skill"] = self.skill
        write_save(self.save_path, self.save)

    def _open_char(self, stage_id: int, back: str) -> None:
        self.pending_stage = max(1, min(len(STAGES), stage_id))
        self.char_back = back
        self.char_return_idx = self.idx
        self.char_idx = CHARACTER_ORDER.index(self.character)
        self.skill_idx = SKILL_ORDER.index(self.skill)
        self.char_col = 0
        self.set_mode(MODE_CHAR)

    # ================================================================== update
    def update(self, dt: float, keys: list[str]) -> None:
        keys = normalize_keys(keys)
        if "ctrl-c" in keys:
            self.running = False
            return
        if self.cols < MIN_COLS or self.rows < MIN_ROWS:
            return
        i18n.set_lang(self.lang)
        self.mode_t += dt
        if "m" in keys:
            self.toggle_mute()
        mode = self.mode
        if mode == MODE_TITLE:
            self.bg_title.update(dt)
            self._menu_keys(keys, self._title_items(), self._title_confirm)
            if self.mode == MODE_TITLE and "l" in keys:
                self.cycle_language()
        elif mode == MODE_HOWTO:
            self.bg_title.update(dt)
            if any(k in keys for k in ("esc", "enter", "space", "backspace", "q")):
                self._ui_sfx("menu_back")
                self.set_mode(MODE_TITLE)
        elif mode == MODE_SELECT:
            self.bg_title.update(dt)
            items = [f"stage_{i}" for i in range(1, len(STAGES) + 1)] + ["back"]
            self._menu_keys(keys, items, self._select_confirm)
        elif mode == MODE_CHAR:
            self.bg_title.update(dt)
            self._update_char(dt, keys)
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
            self._menu_keys(keys, self._result_items(), self._results_confirm)
        elif mode == MODE_GAMEOVER:
            if self.bg_scene is not None:
                self.bg_scene.update(dt)
            self._menu_keys(keys, self._gameover_items(), self._gameover_confirm)
        elif mode == MODE_ENDING:
            self._update_ending(dt, keys)

    def _menu_keys(self, keys: list[str], items: list, confirm) -> None:
        n = len(items)
        for k in keys:
            if k in ("up", "w"):
                self.idx = (self.idx - 1) % n
                self._ui_sfx("menu_move")
            elif k in ("down", "s"):
                self.idx = (self.idx + 1) % n
                self._ui_sfx("menu_move")
            elif k in ("enter", "space", "z"):
                self._ui_sfx("menu_ok")
                confirm(self.idx)
                return
            elif k in ("esc", "q", "backspace"):
                if self.mode in (MODE_SELECT, MODE_HOWTO):
                    self._ui_sfx("menu_back")
                    self.set_mode(MODE_TITLE)
                return
            elif k.isdigit() and self.mode == MODE_SELECT:
                di = int(k) - 1
                if 0 <= di < len(STAGES):
                    self._ui_sfx("menu_ok")
                    self.start_stage(di + 1)
                    return

    def _update_char(self, dt: float, keys: list[str]) -> None:
        n = len(CHARACTER_ORDER) if self.char_col == 0 else len(SKILL_ORDER)
        for k in keys:
            if k in ("up", "w"):
                if self.char_col == 0:
                    self.char_idx = (self.char_idx - 1) % len(CHARACTER_ORDER)
                else:
                    self.skill_idx = (self.skill_idx - 1) % len(SKILL_ORDER)
                self._ui_sfx("menu_move")
            elif k in ("down", "s"):
                if self.char_col == 0:
                    self.char_idx = (self.char_idx + 1) % len(CHARACTER_ORDER)
                else:
                    self.skill_idx = (self.skill_idx + 1) % len(SKILL_ORDER)
                self._ui_sfx("menu_move")
            elif k in ("left", "a"):
                self.char_col = 0
                self._ui_sfx("menu_move")
            elif k in ("right", "d"):
                self.char_col = 1
                self._ui_sfx("menu_move")
            elif k in ("enter", "space", "z"):
                self._ui_sfx("menu_ok")
                self._char_confirm()
                return
            elif k in ("esc", "q", "backspace"):
                self._ui_sfx("menu_back")
                back = self.char_back
                self.set_mode(back)
                if back == MODE_SELECT:
                    self.idx = self.char_return_idx
                return

    def _char_confirm(self) -> None:
        self.character = CHARACTER_ORDER[self.char_idx]
        self.skill = SKILL_ORDER[self.skill_idx]
        self._persist_settings()
        self.start_stage(self.pending_stage)

    def _title_confirm(self, i: int) -> None:
        if i == 0:
            self._open_char(1, MODE_TITLE)
        elif i == 1:
            self.set_mode(MODE_SELECT)
        elif i == 2:
            self.set_mode(MODE_HOWTO)
        elif i == 3:
            self.cycle_language()
        elif i == 4:
            self.running = False

    def _select_confirm(self, i: int) -> None:
        if i < len(STAGES):
            self._open_char(i + 1, MODE_SELECT)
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
        else:
            self._sync_music()

    def _update_pause(self, dt: float, keys: list[str]) -> None:
        sess = self.session
        if sess is None:
            self.set_mode(MODE_TITLE)
            return
        items = self._pause_items()
        for k in keys:
            if k in ("p", "esc"):
                self.set_mode(MODE_PLAY)
                return
            if k in ("up", "w"):
                self.idx = (self.idx - 1) % len(items)
                self._ui_sfx("menu_move")
            elif k in ("down", "s"):
                self.idx = (self.idx + 1) % len(items)
                self._ui_sfx("menu_move")
            elif k in ("enter", "space", "z"):
                self._ui_sfx("menu_ok")
                if self.idx == 0:
                    self.set_mode(MODE_PLAY)
                elif self.idx == 1:
                    self.begin_play()
                else:
                    self.session = None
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

    def _ending_dur(self, dur: float) -> float:
        return dur if dur < 50 else 2.5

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
            acc += self._ending_dur(dur)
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
        i18n.set_lang(self.lang)
        scr = Screen(cols, rows)
        mode = self.mode
        if mode == MODE_TITLE:
            self._render_title(scr)
        elif mode == MODE_HOWTO:
            self._render_howto(scr)
        elif mode == MODE_SELECT:
            self._render_select(scr)
        elif mode == MODE_CHAR:
            self._render_char(scr)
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
        scr.text_center(rows // 2 - 1, clip_width(self._t("small.head"), max(1, cols - 1)), GOLD)
        scr.text_center(rows // 2, clip_width(self._t("small.need", mc=MIN_COLS, mr=MIN_ROWS, rc=REC_COLS, rr=REC_ROWS), max(1, cols - 1)), TEXT)
        scr.text_center(rows // 2 + 1, clip_width(self._t("small.now", cols=cols, rows=rows), max(1, cols - 1)), DIM)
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
                label = clip_width(f"> {item} <", w_cols - 2)
                scr.text_center(row, label, lerp(accent, WHITE, 0.45), lerp(bg, accent, 0.28),
                                w_cols, x_col)
            else:
                scr.text_center(row, clip_width(item, w_cols - 2), TEXT, bg, w_cols, x_col)

    # ---------------------------------------------------------------- title
    def _render_title(self, scr) -> None:
        cols, rows, W, H = scr.cols, scr.rows, scr.w, scr.h
        self.bg_title.update(0)
        self.bg_title.w, self.bg_title.h = cols, rows * 2
        self.bg_title.draw(scr)

        # giant moon behind logo is part of bg; draw characters
        t_ = self.bg_title.t
        k = 3 if cols >= 104 and rows >= 34 else 2
        if k == 3 and cols < 112:
            k = 2
        # side characters
        reimu_k = 3 if (H >= 72 and cols >= 104) else 2
        remi_k = reimu_k
        ry = H * 0.7 + math.sin(t_ * 1.4) * 1.5
        rx = cols * 0.15 if reimu_k == 3 else cols * 0.13
        REIMU.scaled(reimu_k).draw_centered(scr, rx, ry)
        remi = SPRITES["remilia"].scaled(remi_k)
        remi.draw_centered(scr, cols - rx, ry + math.sin(t_ * 1.4 + 1.3) * 1.5)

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
        sub = self._t("title.sub")
        if sub_row + 8 < rows:
            scr.text_center(sub_row, sub, TEXT, None)
            scr.text_center(sub_row + 1, clip_width(self._t("title.tagline"), cols - 2), DIM, None)

        # menu panel
        items = self._title_items()
        mw = min(40, cols - 6)
        mh = len(items) + 4
        mx = (cols - mw) // 2
        my = max(sub_row + 4, int(rows * 0.5))
        my = min(my, rows - mh - 3)
        my = max(1, my)
        accent = lerp(RED, PINK, 0.35 + 0.2 * math.sin(t_ * 2.0))
        self._pixel_panel(scr, mx, my, mw, mh, accent, bg=0x0A0818)
        head = clip_width(self._t("title.menu"), mw - 4)
        scr.text_center(my, head, accent, 0x0A0818, mw, mx)
        self._render_menu(scr, mx + 2, my + 2, mw - 4, items, self.idx, accent, 0x0A0818)

        # footer
        hi = int(self.save.get("highscore", 0))
        foot_key = "title.footer_wide" if cols >= 96 else "title.footer"
        foot = self._t(foot_key, hi=hi)
        if rows - 1 >= my + mh + 1:
            scr.text_center(rows - 2, clip_width(foot, cols - 2), DIM, None)
            scr.text_center(rows - 1, clip_width(self._t("title.credit", version=VERSION), cols - 2), FAINT, None)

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
        scr.text_center(py, clip_width(self._t("howto.title"), pw - 4), accent, 0x090817, pw, px)
        blocks: list[tuple[str, str, int]] = [
            ("head", self._t("howto.goal.head"), GOLD),
            ("text", self._t("howto.goal.body"), TEXT),
            ("gap", "", TEXT),
            ("head", self._t("howto.controls.head"), GOLD),
            ("text", self._t("howto.controls.move"), TEXT),
            ("text", self._t("howto.controls.focus"), CYAN),
            ("text", self._t("howto.controls.shot"), TEXT),
            ("text", self._t("howto.controls.skill"), PINK),
            ("text", self._t("howto.controls.pause"), TEXT),
            ("gap", "", TEXT),
            ("head", self._t("howto.details.head"), GOLD),
            ("text", self._t("howto.details.graze"), TEXT),
            ("text", self._t("howto.details.items"), TEXT),
            ("text", self._t("howto.details.spell"), PINK),
            ("gap", "", TEXT),
            ("text", self._t("howto.details.tip"), DIM),
        ]
        inner_w = pw - 6
        # wrap first, then drop blank spacer rows if the panel is too short
        wrapped: list[tuple[str, object, int]] = []
        for kind, text, col in blocks:
            if kind == "gap":
                wrapped.append(("gap", "", col))
            elif kind == "head":
                wrapped.append(("head", text, col))
            else:
                for ln in wrap_text(text, inner_w):
                    wrapped.append(("text", ln, col))
        capacity = ph - 5  # rows py+2 .. py+ph-4 inclusive before the hint row
        gaps = [i for i, e in enumerate(wrapped) if e[0] == "gap"]
        while len(wrapped) > capacity and gaps:
            wrapped.pop(gaps.pop())
        row = py + 2
        last_row = py + ph - 4
        for kind, text, col in wrapped:
            if row > last_row:
                break
            if kind == "gap":
                row += 1
                continue
            if kind == "head":
                tx = str(text)
                scr.text(px + 3, row, tx, col, 0x090817)
                ul = " " + "─" * max(0, inner_w - dwidth(tx) - 1)
                scr.text(px + 3 + dwidth(tx), row, ul, scale(col, 0.35), 0x090817)
                row += 1
                continue
            scr.text(px + 3, row, str(text), col, 0x090817)
            row += 1
        scr.text_center(py + ph - 2, clip_width(self._t("howto.back"), pw - 4), DIM, 0x090817, pw, px)

    # ---------------------------------------------------------------- stage select
    def _render_select(self, scr) -> None:
        self.bg_title.draw(scr)
        self._dim(scr, 0.72)
        cols, rows = scr.cols, scr.rows
        pw = min(cols - 4, 88)
        ph = min(rows - 2, 24)
        px = (cols - pw) // 2
        py = max(1, (rows - ph) // 2)
        accent = GOLD
        self._pixel_panel(scr, px, py, pw, ph, accent, bg=0x090817)
        scr.text_center(py, clip_width(self._t("select.title"), pw - 4), accent, 0x090817, pw, px)
        card_w = (pw - 6) // 2
        gap = 2
        x_left = px + 3
        y0 = py + 2
        card_h = 5
        for i, st in enumerate(STAGES):
            col_i, row_i = i % 2, i // 2
            cx0 = x_left + col_i * (card_w + gap)
            y = y0 + row_i * (card_h + 1)
            col = ACCENTS.get(st.boss_color, CYAN)
            sel = i == self.idx
            card_bg = lerp(0x090817, col, 0.18) if sel else 0x090817
            scr.fill_rect(cx0, y * 2, card_w, card_h * 2, card_bg)
            scr.outline_rect(cx0, y * 2, card_w, card_h * 2, col if sel else scale(BORDER, 0.85))
            marker = ">" if sel else " "
            title = self._stage_title(st)
            clears = self.cleared_for_stage(st.id)
            clear_mark = self._t("select.cleared") if clears else self._t("select.not_cleared")
            head = clip_width(f"{marker} {st.id}. {title}", card_w - 4)
            scr.text(cx0 + 2, y + 1, head, lerp(col, WHITE, 0.45) if sel else TEXT, card_bg)
            scr.text_right(cx0 + card_w - 2, y + 1, clip_width(clear_mark, max(1, card_w - 6 - dwidth(head))), col if sel else DIM, card_bg)
            boss_line = self._t("select.boss", name=self._st(st, "boss_name"), title=self._st(st, "boss_title"))
            scr.text(cx0 + 3, y + 2, clip_width(boss_line, card_w - 5), DIM, card_bg)
            best = self.best_for_stage(st.id)
            scr.text(cx0 + 3, y + 3, clip_width(self._t("select.best", best=best), card_w - 5), GOLD if sel else FAINT, card_bg)
            quote = self._st(st, "quote")
            scr.text(cx0 + 3, y + 4, clip_width(quote, card_w - 5), FAINT, card_bg)
        back_y = y0 + 3 * (card_h + 1)
        sel_back = self.idx == len(STAGES)
        back_bg = lerp(0x090817, accent, 0.22) if sel_back else 0x090817
        if sel_back:
            scr.fill_rect(px + 3, back_y * 2, pw - 6, 2, back_bg)
        back_txt = self._t("select.back")
        label = f"> {back_txt} <" if sel_back else back_txt
        scr.text_center(back_y, clip_width(label, pw - 8), GOLD if sel_back else DIM, back_bg, pw - 6, px + 3)
        scr.text_center(py + ph - 2, clip_width(self._t("select.hint"), pw - 4), DIM, 0x090817, pw, px)

    # ---------------------------------------------------------------- character & skill
    def _render_char(self, scr) -> None:
        self.bg_title.draw(scr)
        self._dim(scr, 0.74)
        cols, rows = scr.cols, scr.rows
        pw = min(cols - 4, 84)
        ph = min(rows - 2, 24)
        px = (cols - pw) // 2
        py = max(1, (rows - ph) // 2)
        accent = GOLD
        bg = 0x090817
        self._pixel_panel(scr, px, py, pw, ph, accent, bg=bg)
        scr.text_center(py, clip_width(self._t("char.title"), pw - 4), accent, bg, pw, px)
        col_w = (pw - 8) // 2
        xl = px + 3
        xr = xl + col_w + 2
        # column headers
        lsel = self.char_col == 0
        rsel = self.char_col == 1
        scr.fill_rect(xl, (py + 2) * 2, col_w, 2, lerp(bg, RED, 0.28 if lsel else 0.12))
        scr.fill_rect(xr, (py + 2) * 2, col_w, 2, lerp(bg, CYAN, 0.28 if rsel else 0.12))
        scr.text(xl + 1, py + 2, clip_width(self._t("char.characters"), col_w - 2), lerp(RED, WHITE, 0.45) if lsel else TEXT, lerp(bg, RED, 0.28 if lsel else 0.12))
        scr.text(xr + 1, py + 2, clip_width(self._t("char.skills"), col_w - 2), lerp(CYAN, WHITE, 0.45) if rsel else TEXT, lerp(bg, CYAN, 0.28 if rsel else 0.12))
        ct = py + 4
        # characters column: name / role / bomb, 4 rows per entry
        for i, key in enumerate(CHARACTER_ORDER):
            y = ct + i * 4
            col = PLAYER_COLORS.get(key, RED)
            sel = lsel and i == self.char_idx
            hl = lerp(bg, col, 0.30) if sel else bg
            if sel:
                scr.fill_rect(xl, y * 2, col_w, 2, hl)
            name_txt = ("* " if sel else "  ") + char_name(key, self.lang)
            scr.text(xl + 1, y, clip_width(name_txt, col_w - 2), lerp(col, WHITE, 0.5) if sel else lerp(col, WHITE, 0.2), hl if sel else bg)
            scr.text(xl + 3, y + 1, clip_width(char_role(key, self.lang), col_w - 4), TEXT if sel else DIM, bg)
            bomb_txt = self._t("char.bomb", name=char_bomb(key, self.lang))
            scr.text(xl + 3, y + 2, clip_width(bomb_txt, col_w - 4), FAINT if not sel else lerp(col, WHITE, 0.3), bg)
        # skills column: name + wrapped description, dynamic height
        y = ct
        limit = py + ph - 4
        for i, key in enumerate(SKILL_ORDER):
            if y > limit:
                break
            col = CYAN
            sel = rsel and i == self.skill_idx
            hl = lerp(bg, col, 0.30) if sel else bg
            if sel:
                scr.fill_rect(xr, y * 2, col_w, 2, hl)
            name_txt = ("* " if sel else "  ") + skill_name(key, self.lang)
            scr.text(xr + 1, y, clip_width(name_txt, col_w - 2), lerp(col, WHITE, 0.5) if sel else lerp(col, WHITE, 0.2), hl if sel else bg)
            y += 1
            dlines = wrap_text(skill_desc(key, self.lang), col_w - 4)[:2]
            for ln in dlines:
                if y > limit:
                    break
                scr.text(xr + 3, y, clip_width(ln, col_w - 4), TEXT if sel else DIM, bg)
                y += 1
            y += 1
        # next stage + hint
        stage = STAGES[self.pending_stage - 1]
        next_txt = self._t("char.stage", id=stage.id, title=self._stage_title(stage))
        scr.text_center(py + ph - 3, clip_width(next_txt, pw - 6), lerp(accent, WHITE, 0.3), bg, pw - 6, px + 3)
        scr.text_center(py + ph - 2, clip_width(self._t("char.hint"), pw - 4), DIM, bg, pw, px)

    # ---------------------------------------------------------------- intro
    def _render_intro(self, scr) -> None:
        cols, rows, W, H = scr.cols, scr.rows, scr.w, scr.h
        st = STAGES[self.stage - 1]
        accent = ACCENTS.get(st.theme, CYAN)
        if self.bg_scene is None or self.bg_scene.w != cols or self.bg_scene.h != rows * 2:
            t_ = self.bg_scene.t if self.bg_scene is not None else 0.0
            self.bg_scene = Background(cols, rows * 2, THEMES[st.theme], seed=50 + self.stage)
            self.bg_scene.t = t_
        self.bg_scene.draw(scr)
        self._dim(scr, 0.35)
        t_ = self.mode_t
        k = min(1.0, t_ / 0.35, (2.9 - t_) / 0.35) if t_ < 2.9 else 1.0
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
        title = self._stage_title(st)
        spaced = " ".join(title.upper()) if title.isascii() else title
        row_t = (y_px + 7 * sc) // 2 + 2
        if dwidth(spaced) > cols - 4:
            spaced = title
        if row_t + 3 < rows:
            scr.text_center(row_t, clip_width(spaced, cols - 2), WHITE, None)
            scr.text_center(row_t + 1, clip_width(self._st(st, "subtitle"), cols - 2), accent, None)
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
            boss_name = self._st(st, "boss_name")
            boss_title = self._st(st, "boss_title")
            boss_line = self._st(st, "boss_line")
            if big_card:
                tx = bx + 19
                inner_w = bx + box_w - 3 - tx
                if spr is not None:
                    spr.scaled(2).draw_centered(scr, bx + 9, (by + box_h / 2.0) * 2 - 1 + math.sin(t_ * 2.0) * 1.5)
                scr.text(tx, by + 2, self._t("intro.boss"), DIM, 0x090817)
                scr.text(tx, by + 3, clip_width(boss_name, inner_w), boss_col, 0x090817)
                scr.text(tx, by + 4, clip_width(boss_title, inner_w), DIM, 0x090817)
                qlines = wrap_text(quote(boss_line, self.lang), inner_w)
                for i, ln in enumerate(qlines[:3]):
                    scr.text(tx, by + 6 + i, clip_width(ln, inner_w), TEXT, 0x090817)
                heads = self._t("intro.spell_cards")
                scr.text(tx, by + 10, clip_width(heads, inner_w), accent, 0x090817)
                if inner_w > dwidth(heads) + 2:
                    scr.text(tx + dwidth(heads) + 1, by + 10, "─" * (inner_w - dwidth(heads) - 1), scale(accent, 0.35), 0x090817)
                _, spec = st.build()
                n_show = max(0, min(len(spec.phases), box_h - 12))
                for i, phase in enumerate(spec.phases[:n_show]):
                    if phase.spell:
                        txt = "* " + phase.name
                        cin = lerp(accent, WHITE, 0.3)
                    else:
                        txt = "- " + phase_text(st.key, spec.phases, i, lang=self.lang) + "  (" + self._t("intro.attack_suffix") + ")"
                        cin = DIM
                    scr.text(tx, by + 11 + i, clip_width(txt, inner_w), cin, 0x090817)
            else:
                tx = bx + 8
                inner_w = bx + box_w - 2 - tx
                if spr is not None:
                    spr.draw_centered(scr, bx + 4, (by + box_h / 2.0) * 2 - 1)
                scr.text(tx, by + 1, clip_width(boss_name, inner_w), boss_col, 0x090817)
                scr.text(tx, by + 2, clip_width(boss_title, inner_w), DIM, 0x090817)
                qlines = wrap_text(quote(boss_line, self.lang), inner_w)
                for i, ln in enumerate(qlines[:3]):
                    scr.text(tx, by + 4 + i, clip_width(ln, inner_w), TEXT, 0x090817)
        hint = self._t("intro.hint")
        if rows - 2 > by + box_h:
            scr.text_center(rows - 2, hint, DIM, None)

    # ---------------------------------------------------------------- pause overlay
    def _render_pause(self, scr) -> None:
        self._dim(scr, 0.62)
        cols, rows = scr.cols, scr.rows
        items = self._pause_items()
        pw = min(46, cols - 6)
        ph = len(items) + 6
        px = (cols - pw) // 2
        py = (rows - ph) // 2
        accent = GOLD
        self._pixel_panel(scr, px, py, pw, ph, accent, bg=0x0A0918)
        scr.text_center(py, clip_width(self._t("pause.title"), pw - 4), accent, 0x0A0918, pw, px)
        st = STAGES[self.stage - 1]
        scr.text_center(py + 1, clip_width(self._t("pause.stage", id=self.stage, title=self._stage_title(st)), pw - 4), DIM, 0x0A0918, pw, px)
        self._render_menu(scr, px + 2, py + 3, pw - 4, items, self.idx, accent, 0x0A0918)
        scr.text_center(py + ph - 2, clip_width(self._t("pause.hint"), pw - 4), DIM, 0x0A0918, pw, px)

    # ---------------------------------------------------------------- results
    def _render_results(self, scr) -> None:
        cols, rows, W, H = scr.cols, scr.rows, scr.w, scr.h
        st = STAGES[self.stage - 1]
        accent = ACCENTS.get(st.theme, CYAN)
        if self.bg_scene is not None:
            if self.bg_scene.w != cols or self.bg_scene.h != rows * 2:
                t_ = self.bg_scene.t
                self.bg_scene = Background(cols, rows * 2, THEMES[st.theme], seed=50 + self.stage)
                self.bg_scene.t = t_
            self.bg_scene.draw(scr)
        self._dim(scr, 0.58)
        sm = self.summary or {}
        pw = min(cols - 4, 74)
        ph = min(rows - 2, 21)
        px = (cols - pw) // 2
        py = max(1, (rows - ph) // 2)
        bg = 0x090817
        self._pixel_panel(scr, px, py, pw, ph, accent, bg=bg)
        scr.text_center(py, clip_width(self._t("results.title"), pw - 4), lerp(accent, WHITE, 0.35), bg, pw, px)
        scr.text_center(py + 1, clip_width(self._t("results.sub", id=st.id, title=self._stage_title(st)), pw - 4), DIM, bg, pw, px)
        captured = sm.get("captured", 0)
        spells = sm.get("spells", 0)
        if sm.get("spell_all") or (spells > 0 and captured >= spells):
            rank_key = "results.rank_perfect"
        elif captured >= max(1, spells - 1):
            rank_key = "results.rank_great"
        else:
            rank_key = "results.rank_clear"
        scr.text_center(py + 3, clip_width(self._t(rank_key), pw - 4), GOLD, bg, pw, px)

        # stats two columns
        lines = [
            (self._t("stat.score"), f"{sm.get('score', 0):09d}", GOLD, True),
            (self._t("stat.graze"), f"{sm.get('graze', 0)}", CYAN, False),
            (self._t("stat.time"), self._t("stat.time_val", v=sm.get("time", 0)), TEXT, False),
            (self._t("stat.hits"), f"{sm.get('hits', 0)}", RED if sm.get("hits", 0) else GREEN, False),
            (self._t("stat.bombs"), f"{sm.get('bombs', 0)}", PINK if sm.get("bombs", 0) else GREEN, False),
            (self._t("stat.spells"), f"{sm.get('captured', 0)} / {sm.get('spells', 0)}", GOLD, False),
        ]
        col_w = (pw - 8) // 2
        for i, (label, val, col, big) in enumerate(lines):
            col_i = i % 2
            row_i = i // 2
            cx = px + 4 + col_i * (col_w + 2)
            ry = py + 5 + row_i
            scr.text(cx, ry, clip_width(label, col_w - 2), DIM, bg)
            scr.text_right(cx + col_w, ry, clip_width(val, col_w), col, bg)
        # separator
        scr.text(px + 3, py + 9, "─" * (pw - 6), scale(BORDER, 1.0), bg)
        if sm.get("new_record"):
            scr.text_center(py + 10, clip_width(self._t("results.new_record"), pw - 4), GOLD, bg, pw, px)
        else:
            best = self.best_for_stage(self.stage)
            scr.text_center(py + 10, clip_width(self._t("results.best", best=best), pw - 6), DIM, bg, pw, px)
        items = self._result_items()
        menu_y = py + 12
        self._render_menu(scr, px + 8, menu_y, pw - 16, items, self.idx, accent, bg)
        scr.text_center(py + ph - 2, clip_width(self._t("results.hint"), pw - 4), FAINT, bg, pw, px)

    # ---------------------------------------------------------------- game over
    def _render_gameover(self, scr) -> None:
        cols, rows = scr.cols, scr.rows
        st = STAGES[self.stage - 1]
        accent = RED
        if self.bg_scene is not None:
            if self.bg_scene.w != cols or self.bg_scene.h != rows * 2:
                t_ = self.bg_scene.t
                self.bg_scene = Background(cols, rows * 2, THEMES[st.theme], seed=50 + self.stage)
                self.bg_scene.t = t_
            self.bg_scene.draw(scr)
        self._dim(scr, 0.68)
        sm = self.summary or {}
        pw = min(cols - 4, 62)
        ph = min(rows - 2, 19)
        px = (cols - pw) // 2
        py = max(1, (rows - ph) // 2)
        bg = 0x0C0714
        self._pixel_panel(scr, px, py, pw, ph, accent, bg=bg)
        # (footer goes on the row just above the bottom border)
        scr.text_center(py, clip_width(self._t("gameover.title"), pw - 4), lerp(accent, PINK, 0.4), bg, pw, px)
        scr.text_center(py + 1, clip_width(f"STAGE {st.id} — {self._stage_title(st)}", pw - 4), DIM, bg, pw, px)
        quoted = quote(self._st(st, "boss_line"), self.lang)
        scr.text_center(py + 3, clip_width(quoted, pw - 6), FAINT, bg, pw, px)
        rows_s = [
            (self._t("stat.score"), f"{sm.get('score', 0):09d}", GOLD),
            (self._t("stat.graze"), f"{sm.get('graze', 0)}", CYAN),
            (self._t("stat.hits"), f"{sm.get('hits', 0)}", RED),
            (self._t("stat.spells"), f"{sm.get('captured', 0)} / {sm.get('spells', 0)}", GOLD),
        ]
        for i, (label, val, col) in enumerate(rows_s):
            ry = py + 5 + i
            scr.text(px + 5, ry, clip_width(label, pw - 14), DIM, bg)
            scr.text_right(px + pw - 5, ry, val, col, bg)
        scr.text(px + 3, py + 9, "─" * (pw - 6), BORDER, bg)
        self._render_menu(scr, px + 8, py + 10, pw - 16, self._gameover_items(), self.idx, accent, bg)
        scr.text_center(py + ph - 2, clip_width(self._t("gameover.hint"), pw - 4), DIM, bg, pw, px)

    # ---------------------------------------------------------------- ending
    def _render_ending(self, scr) -> None:
        cols, rows, W, H = scr.cols, scr.rows, scr.w, scr.h
        if self.bg_scene is not None:
            if self.bg_scene.w != cols or self.bg_scene.h != rows * 2:
                t_ = self.bg_scene.t
                self.bg_scene = Background(cols, rows * 2, TITLE_THEME, seed=77)
                self.bg_scene.t = t_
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

        tall = rows >= 34 and cols >= 90
        grad = [WHITE, 0xFFC2DC, 0xFF7BA8, 0xFF4D7A, 0xFF3D6A, 0xD92B57, 0xB01F48]
        grad2 = [0xE9FBFF, 0xB8F3FF, 0x8FE7FF, 0x7BDBFF, 0x6FCBFF, 0x66B8FF, 0x5A9CFF]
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

        # cast: hero + six bosses on the right half
        s2 = 2 if (cols >= 100 and rows >= 34) else 1
        if tall:
            hero_x, hero_y = cols * 0.73, H * 0.74 + math.sin(self.ending_t * 1.4) * 1.5
            cast = [
                ("cirno", cols * 0.535, H * 0.16),
                ("meiling", cols * 0.72, H * 0.13),
                ("remilia", cols * 0.90, H * 0.16),
                ("patchouli", cols * 0.585, H * 0.44),
                ("sakuya", cols * 0.755, H * 0.41),
                ("flandre", cols * 0.905, H * 0.44),
            ]
        else:
            hero_x, hero_y = cols * 0.78, H * 0.74 + math.sin(self.ending_t * 1.4) * 1.5
            cast = [
                ("cirno", cols * 0.56, H * 0.11),
                ("meiling", cols * 0.72, H * 0.09),
                ("remilia", cols * 0.88, H * 0.11),
                ("patchouli", cols * 0.62, H * 0.33),
                ("sakuya", cols * 0.77, H * 0.31),
                ("flandre", cols * 0.92, H * 0.33),
            ]
        for i, (name, x, y) in enumerate(cast):
            spr = SPRITES.get(name)
            if spr is not None:
                spr.scaled(s2).draw_centered(scr, x, y + math.sin(self.ending_t * 1.6 + i * 0.9) * 1.5)
        REIMU.scaled(s2).draw_centered(scr, hero_x, hero_y)

        # text panel
        px = max(2, int(cols * 0.04))
        left_w = max(30, min(56, int(cols * 0.5)))
        ph = max(8, min(rows - py - 3, 17))
        self._pixel_panel(scr, px, py, left_w, ph, PINK, bg=0x090817)
        row = py + 2
        max_row = py + ph - 4
        acc = 0.0
        bg = 0x090817
        for i, (line, dur) in enumerate(ENDING_LINES):
            if self.ending_t < acc:
                break
            text = self._t(f"ending.line.{i}")
            for ln in wrap_text(text, left_w - 6):
                if row > max_row:
                    break
                fade = min(1.0, (self.ending_t - acc) / 0.6)
                scr.text(px + 3, row, clip_width(ln, left_w - 6), lerp(bg, TEXT if i < 3 else GOLD, fade), bg)
                row += 1
            row += 1
            acc += self._ending_dur(dur)
        if self.ending_t > 12.0:
            scr.text_center(py + ph - 2, clip_width(self._t("ending.enter"), left_w - 4), GOLD, bg, left_w, px)
        scr.text_center(rows - 1, clip_width(self._t("ending.credit"), cols - 2), FAINT, None)


def st_color_dark(st) -> int:
    return {
        "ice": 0x1F4F9A, "garden": 0x8A5A1A, "scarlet": 0x7A1028,
        "voile": 0x3A1A72, "clock": 0x1E4A6A, "extra": 0x5A0A1E,
    }.get(st.theme, 0x333333)


# --------------------------------------------------------------------------
# Main loop
# --------------------------------------------------------------------------
def _scan_lang(argv: list[str]) -> str | None:
    for i, tok in enumerate(argv):
        if tok == "--lang" and i + 1 < len(argv):
            return normalize_lang(argv[i + 1])
        if tok.startswith("--lang="):
            return normalize_lang(tok.split("=", 1)[1])
    return None


def build_parser(lang: str | None = None) -> argparse.ArgumentParser:
    code = normalize_lang(lang) if lang is not None else i18n.DEFAULT_LANG
    p = argparse.ArgumentParser(
        prog="touhou.py",
        description=t("cli.desc", code),
        add_help=True,
    )
    p.add_argument("--version", action="version", version=f"Touhou Terminal {VERSION}")
    p.add_argument("--stage", type=int, metavar="N", help=t("cli.stage", code))
    p.add_argument("--lang", choices=list(LANG_ORDER), default=None, help=t("cli.lang", code))
    p.add_argument("--character", choices=list(CHARACTER_ORDER), default=None, help=t("cli.character", code))
    p.add_argument("--skill", choices=list(SKILL_ORDER), default=None, help=t("cli.skill", code))
    p.add_argument("--no-music", action="store_true", help=t("cli.no_music", code))
    p.add_argument("--no-sfx", action="store_true", help=t("cli.no_sfx", code))
    p.add_argument("--music-dir", metavar="PATH", help=t("cli.music_dir", code))
    p.add_argument("--reset-save", action="store_true", help=t("cli.reset_save", code))
    p.add_argument("--save-file", metavar="PATH", help=t("cli.save_file", code))
    p.add_argument("--seed", type=int, help=t("cli.seed", code))
    p.add_argument("--update", action="store_true", help=t("cli.update", code))
    p.add_argument("--check-update", action="store_true", help=t("cli.check_update", code))
    return p


def main(argv: list[str] | None = None) -> int:
    argv_list = list(sys.argv[1:] if argv is None else argv)
    lang_hint = _scan_lang(argv_list)
    args = build_parser(lang_hint).parse_args(argv_list)
    save_path = Path(args.save_file).expanduser() if args.save_file else default_save_path()
    if args.lang is not None:
        lang = normalize_lang(args.lang)
    else:
        lang = normalize_lang(load_save(save_path).get("lang", i18n.DEFAULT_LANG))
    if args.update or args.check_update:
        from . import updater
        return updater.run(check=args.check_update and not args.update, lang=lang,
                           current_version=VERSION)
    if args.reset_save:
        try:
            save_path.unlink()
        except FileNotFoundError:
            pass
        except OSError as exc:
            print(t("cli.err_reset", lang, exc=exc), file=sys.stderr)
    if not sys.stdout.isatty() or not sys.stdin.isatty():
        print(t("cli.err_tty", lang), file=sys.stderr)
        print(t("cli.err_try", lang), file=sys.stderr)
        return 2

    from .music import Audio
    audio = None
    if not args.no_music or not args.no_sfx:
        audio = Audio(music=not args.no_music, sfx=not args.no_sfx,
                      music_dir=Path(args.music_dir).expanduser() if args.music_dir else None)

    term = Terminal()
    app = App(save_path=save_path, start_stage=args.stage, seed=args.seed, audio=audio,
              lang=args.lang, character=args.character, skill=args.skill)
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
        if audio is not None:
            try:
                audio.shutdown()
            except Exception:
                pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
