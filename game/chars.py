"""Playable shrine maidens, their shot spreads, bombs and selectable skills."""
from __future__ import annotations

from .core import REIMU, SPRITES
from .i18n import t

CHARACTER_ORDER = ("reimu", "marisa", "sakuya")
SKILL_ORDER = ("orb", "spark", "timestop", "slash")

# Each shot entry is (x offset from the player, firing angle in radians, damage).
# Positive angles fan outwards to the right, negative to the left.
CHARACTERS: dict[str, dict] = {
    "reimu": {
        "sprite": REIMU, "shot_kind": "ofuda", "shot_period": 0.085,
        "bomb_time": 2.3, "bomb_invuln": 2.6, "bomb_boss": 55.0, "bomb_enemy": 45.0,
        "levels": {
            1: [(0.0, 0.0, 1.0)],
            2: [(-1.6, 0.0, 1.0), (1.6, 0.0, 1.0)],
            3: [(-3.0, -0.05, 1.0), (0.0, 0.0, 1.0), (3.0, 0.05, 1.0)],
            4: [(-3.7, -0.07, 1.0), (-1.25, 0.0, 1.0), (1.25, 0.0, 1.0), (3.7, 0.07, 1.0)],
        },
    },
    "marisa": {
        "sprite": SPRITES["marisa"], "shot_kind": "star", "shot_period": 0.105,
        "bomb_time": 2.6, "bomb_invuln": 2.8, "bomb_boss": 85.0, "bomb_enemy": 75.0,
        "levels": {
            1: [(0.0, 0.0, 1.7)],
            2: [(-1.1, -0.015, 1.25), (1.1, 0.015, 1.25)],
            3: [(-2.0, -0.03, 1.15), (0.0, 0.0, 1.45), (2.0, 0.03, 1.15)],
            4: [(-3.0, -0.045, 1.05), (-1.0, -0.015, 1.25), (1.0, 0.015, 1.25), (3.0, 0.045, 1.05)],
        },
    },
    "sakuya": {
        "sprite": SPRITES["sakuya_player"], "shot_kind": "knife", "shot_period": 0.062,
        "bomb_time": 3.0, "bomb_invuln": 3.2, "bomb_boss": 50.0, "bomb_enemy": 60.0,
        "levels": {
            1: [(-1.3, -0.10, 0.65), (1.3, 0.10, 0.65)],
            2: [(-2.6, -0.18, 0.60), (-0.9, -0.06, 0.60), (0.9, 0.06, 0.60), (2.6, 0.18, 0.60)],
            3: [(-3.6, -0.25, 0.55), (-1.8, -0.12, 0.60), (0.0, 0.0, 0.65),
                (1.8, 0.12, 0.60), (3.6, 0.25, 0.55)],
            4: [(-4.4, -0.32, 0.55), (-2.7, -0.20, 0.60), (-1.1, -0.08, 0.60),
                (1.1, 0.08, 0.60), (2.7, 0.20, 0.60), (4.4, 0.32, 0.55)],
        },
    },
}

SKILLS: dict[str, dict] = {
    "orb": {"cooldown": 9.0, "sfx": "skill_orb"},
    "spark": {"cooldown": 12.0, "sfx": "skill_spark"},
    "timestop": {"cooldown": 16.0, "duration": 2.5, "sfx": "skill_timestop"},
    "slash": {"cooldown": 10.0, "sfx": "skill_slash"},
}


def char_name(key: str, lang: str | None = None) -> str:
    return t(f"char.{key}.name", lang)


def char_role(key: str, lang: str | None = None) -> str:
    return t(f"char.{key}.role", lang)


def char_bomb(key: str, lang: str | None = None) -> str:
    return t(f"char.{key}.bomb", lang)


def skill_name(key: str, lang: str | None = None) -> str:
    return t(f"skill.{key}.name", lang)


def skill_desc(key: str, lang: str | None = None) -> str:
    return t(f"skill.{key}.desc", lang)


__all__ = [
    "CHARACTERS", "SKILLS", "CHARACTER_ORDER", "SKILL_ORDER",
    "char_name", "char_role", "char_bomb", "skill_name", "skill_desc",
]
