"""Localization for Touhou Terminal (English, Russian, Simplified Chinese).

English is the default and the canonical language: stage and boss data in
``stages.py`` is written in English and the other languages look up their
translations in ``STRINGS`` by stable keys (``stage.<key>.<field>``).
Spell Card names stay in English in every language, as is the Touhou custom.
"""
from __future__ import annotations

LANGS = ("en", "ru", "zh")
DEFAULT_LANG = "en"
# Order used by the in-game language switcher (English first).
LANG_ORDER = ("en", "zh", "ru")
LANG_NAMES = {"en": "English", "ru": "Русский", "zh": "中文"}

_current = DEFAULT_LANG


def normalize_lang(lang: str | None) -> str:
    if lang is None:
        return DEFAULT_LANG
    code = str(lang).strip().lower().replace("_", "-")
    if code in ("en", "english"):
        return "en"
    if code in ("ru", "russian", "рус", "русский"):
        return "ru"
    if code in ("zh", "cn", "chinese", "zh-cn", "zh-hans", "zh_cn"):
        return "zh"
    return DEFAULT_LANG


def get_lang() -> str:
    return _current


def set_lang(lang: str | None) -> str:
    global _current
    _current = normalize_lang(lang)
    return _current


def next_lang(lang: str | None = None) -> str:
    cur = normalize_lang(lang) if lang is not None else _current
    return LANG_ORDER[(LANG_ORDER.index(cur) + 1) % len(LANG_ORDER)]


class _SafeDict(dict):
    def __missing__(self, key: str) -> str:  # keep unknown placeholders intact
        return "{" + key + "}"


def t(key: str, lang: str | None = None, **kw) -> str:
    code = normalize_lang(lang) if lang is not None else _current
    table = STRINGS.get(code) or STRINGS[DEFAULT_LANG]
    val = table.get(key)
    if val is None:
        val = STRINGS[DEFAULT_LANG].get(key, key)
    if kw:
        try:
            return val.format_map(_SafeDict(kw))
        except (IndexError, ValueError):
            return val
    return val


def quote(s: str, lang: str | None = None) -> str:
    code = normalize_lang(lang) if lang is not None else _current
    if code == "zh":
        return f"“{s}”"
    return f"«{s}»"


def lang_name(code: str) -> str:
    return LANG_NAMES.get(normalize_lang(code), code)


# --------------------------------------------------------------------------
# String tables
# --------------------------------------------------------------------------
STRINGS: dict[str, dict[str, str]] = {}

STRINGS["en"] = {
    # ---- title -----------------------------------------------------------
    "menu.start": "Start Game",
    "menu.stages": "Stage Select",
    "menu.howto": "How to Play",
    "menu.language": "Language: {name}",
    "menu.quit": "Quit",
    "menu.resume": "Resume",
    "menu.restart": "Restart Stage",
    "menu.totitle": "Back to Title",
    "menu.retry": "Retry Stage",
    "menu.next": "Next Stage",
    "menu.finale": "Ending",
    "title.sub": "~  a bullet hell in your terminal  ~",
    "title.tagline": "Six stages · six bosses · one terminal",
    "title.menu": "* MAIN MENU *",
    "title.footer": "High score: {hi:09d}   |   W/S — select, Enter — OK",
    "title.footer_wide": "High score: {hi:09d}   |   W/S — select · Enter — OK · L — language · M — sound",
    "title.credit": "A Touhou Project fan game · v{version}",
    # ---- too small -------------------------------------------------------
    "small.head": "Terminal window is too small",
    "small.need": "At least {mc}x{mr} needed, {rc}x{rr} recommended",
    "small.now": "Current: {cols}x{rows}",
    # ---- how to play -----------------------------------------------------
    "howto.title": "* HOW TO PLAY *",
    "howto.goal.head": "GOAL",
    "howto.goal.body": "Clear six stages, beat every boss and don't run out of lives.",
    "howto.controls.head": "CONTROLS",
    "howto.controls.move": "Arrows / WASD — move. Hold a key to keep flying.",
    "howto.controls.focus": "Z or Space — toggle FOCUS: slower movement, but your hitbox becomes visible.",
    "howto.controls.shot": "Shots fire on their own. X — bomb: clears bullets, damages enemies, brief invulnerability.",
    "howto.controls.skill": "C — skill: a special move that recharges on a timer. Each girl has her own shots and bomb.",
    "howto.controls.pause": "P / Esc — pause. Enter — confirm or skip dialogue. M — sound on/off.",
    "howto.details.head": "TIPS",
    "howto.details.graze": "Graze: fly close to bullets without getting hit for extra points and a higher graze count.",
    "howto.details.items": "Red P items raise shot power (up to level 4). Blue items are pure score.",
    "howto.details.spell": "Spell Card: beat a boss phase without getting hit or bombing for a big bonus.",
    "howto.details.tip": "Tip: turn on focus in tight spots and look for a gap between volleys.",
    "howto.back": "Enter / Esc — back",
    # ---- stage select ----------------------------------------------------
    "select.title": "* STAGE SELECT *",
    "select.cleared": "CLEARED",
    "select.not_cleared": "not cleared",
    "select.boss": "Boss: {name} — {title}",
    "select.best": "Best: {best:09d}",
    "select.back": "Back",
    "select.hint": "W/S — select, Enter — start, 1-6 — quick pick, Esc — back",
    # ---- character & skill select ---------------------------------------
    "char.title": "* CHOOSE YOUR GIRL & SKILL *",
    "char.characters": "CHARACTER",
    "char.skills": "SKILL  [C]",
    "char.bomb": "Bomb: {name}",
    "char.stage": "Next: Stage {id} — {title}",
    "char.hint": "W/S — select · A/D — switch column · Enter — start · Esc — back",
    # ---- intro -----------------------------------------------------------
    "intro.boss": "BOSS",
    "intro.spell_cards": "SPELL CARDS",
    "intro.attack_suffix": "(attack)",
    "intro.hint": "Enter — start now",
    # ---- pause / results / game over / ending ---------------------------
    "pause.title": "* PAUSED *",
    "pause.stage": "Stage {id}: {title}",
    "pause.hint": "P / Esc — resume",
    "results.title": "* STAGE CLEAR *",
    "results.sub": "STAGE {id} — {title}",
    "results.rank_perfect": "Spell Card Master!",
    "results.rank_great": "Brilliant!",
    "results.rank_clear": "Stage cleared!",
    "results.new_record": "NEW STAGE RECORD!",
    "results.best": "Best: {best:09d}",
    "results.hint": "W/S — select · Enter — OK",
    "stat.score": "Score",
    "stat.graze": "Graze",
    "stat.time": "Time",
    "stat.time_val": "{v:.1f} s",
    "stat.hits": "Hits",
    "stat.bombs": "Bombs",
    "stat.spells": "Spell Cards",
    "gameover.title": "* GAME OVER *",
    "gameover.hint": "Don't give up — try again!",
    "ending.enter": "* Enter — back to title *",
    "ending.credit": "Fan game · Touhou Project belongs to ZUN / Team Shanghai Alice",
    # ---- in-game HUD -----------------------------------------------------
    "hud.score": "SCORE",
    "hud.hiscore": "HI-SCORE",
    "hud.power": "POWER",
    "hud.graze": "GRAZE",
    "hud.boss": "BOSS",
    "hud.midboss": "MID-BOSS",
    "hud.attack": "ATTACK",
    "hud.spellcard": "SPELL CARD",
    "hud.spell_ok": "no-miss",
    "hud.spell_fail": "failed",
    "hud.boss_down": "Defeated!",
    "hud.boss_approaching": "approaching...",
    "hud.boss_dialog": "dialogue...",
    "hud.ahead": "AHEAD",
    "hud.quote_default": "Fly forward and don't get hit!",
    "hud.skill_ready": "READY",
    "hud.muted": "SOUND OFF",
    "hud.sound_on": "SOUND ON",
    "hud.ctrl.move": "MOVE",
    "hud.ctrl.focus": "FOCUS",
    "hud.ctrl.bomb": "BOMB",
    "hud.ctrl.pause": "PAUSE",
    "hud.ctrl.skill": "SKILL",
    "hud.ctrl.move_s": "WASD — move",
    "hud.ctrl.focus_s": "Z — focus",
    "hud.ctrl.bomb_s": "X — bomb",
    "hud.ctrl.pause_s": "P — pause",
    "hud.ctrl.skill_s": "C — skill",
    "hud.spell_caption": "SPELL CARD",
    "hud.nonspell_caption": "NON-SPELL",
    "dialog.hint": "Enter / Z — continue",
    "banner.clear_sub": "VICTORY",
    "banner.attack_sub": "ATTACK",
    "banner.midboss_sub": "MID-BOSS",
    # ---- toasts ----------------------------------------------------------
    "toast.hit": "HIT!",
    "toast.bomb": "BOMB!",
    "toast.midboss_down": "Mid-boss defeated!  +{score}",
    "toast.spell_captured": "Spell Card captured!  +{bonus}",
    "toast.spell_failed": "Spell Card failed",
    "toast.spell_timeout": "Spell Card failed: out of time",
    "toast.boss_timeout": "Time's up — the boss retreats",
    "toast.stage_clear": "Stage clear!  +{bonus}",
    "toast.power": "Power {power}!",
    "toast.skill_cd": "Skill is recharging ({left:.1f} s)",
    # ---- CLI -------------------------------------------------------------
    "cli.desc": "Touhou Terminal — a bullet hell danmaku game in your terminal (truecolor, stdlib only).",
    "cli.help": "show this help message and exit",
    "cli.stage": "start immediately at stage N (1-6)",
    "cli.reset_save": "reset high scores, progress and settings",
    "cli.save_file": "use an alternative save file",
    "cli.seed": "fixed random seed",
    "cli.lang": "interface language: en, ru, zh (default: en)",
    "cli.no_music": "disable music",
    "cli.no_sfx": "disable sound effects",
    'cli.music_dir': 'folder with your own music files (mp3/ogg/wav/flac) that replace built-in tracks',
    "cli.character": "playable girl: reimu, marisa, sakuya",
    "cli.skill": "special skill: orb, spark, timestop, slash",
    "cli.update": 'update the game to the latest version and exit',
    "cli.check_update": 'check GitHub for a newer version and exit',
    'update.checking': 'Checking GitHub for updates...',
    'update.up_to_date': 'Touhou Terminal {version} is already up to date.',
    'update.available': 'Update available: {current} -> {latest}. Run: python3 touhou.py --update',
    'update.updating': 'Updating {current} -> {latest}...',
    'update.updated': 'Updated to Touhou Terminal {version}!',
    'update.restart': 'Run the game again: python3 touhou.py',
    'update.manual': 'To get the latest version, clone it again: git clone {url}',
    'update.err_nogit': 'This copy is not a git repository, so it cannot update itself.',
    'update.err_network': 'Could not reach GitHub to check for updates ({detail}).',
    'update.err_dirty': 'You have uncommitted changes in tracked files. Commit or stash them before updating.',
    'update.err_diverged': 'Local and remote histories have diverged (local commits ahead: {ahead}). Update manually with git pull.',
    'update.err_failed': 'Update failed: {detail}',
    "cli.err_reset": "Could not remove the save file: {exc}",
    "cli.err_tty": "Touhou Terminal must run in a real terminal (stdin/stdout must be a TTY).",
    "cli.err_try": "Try: python3 touhou.py",
    # ---- playable characters ---------------------------------------------
    "char.reimu.name": "Reimu Hakurei",
    "char.reimu.role": "Balanced straight shots",
    "char.reimu.bomb": "Fantasy Seal",
    "char.marisa.name": "Marisa Kirisame",
    "char.marisa.role": "Heavy, narrow fire",
    "char.marisa.bomb": "Master Spark",
    "char.sakuya.name": "Sakuya Izayoi",
    "char.sakuya.role": "Fast, wide knives",
    "char.sakuya.bomb": "Sakuya's World",
    # ---- selectable skills -----------------------------------------------
    "skill.orb.name": "Homing Amulet",
    "skill.orb.desc": "Fires homing amulets at the closest enemy.",
    "skill.spark.name": "Mini Spark",
    "skill.spark.desc": "A piercing laser straight ahead.",
    "skill.timestop.name": "Time Stop",
    "skill.timestop.desc": "Slows enemies and bullets for 2.5 s.",
    "skill.slash.name": "Soul Slash",
    "skill.slash.desc": "A wide slash: wipes nearby bullets and cuts foes.",
    # ---- ending ----------------------------------------------------------
    "ending.line.0": "The scarlet moon slowly fades into the morning sky.",
    "ending.line.1": "The fairies scatter, and birds are singing in the garden again.",
    "ending.line.2": "You walk home under the fading stars, with a story nobody but your terminal will believe.",
    "ending.line.3": "Thanks for playing!",
    # ---- stage 1: ice ----------------------------------------------------
    "stage.ice.title": "Ice Mist",
    "stage.ice.subtitle": "A frozen lake under the winter moon",
    "stage.ice.boss_name": "Cirno",
    "stage.ice.boss_title": "Ice Fairy",
    "stage.ice.boss_line": "Hey, human! I'm gonna freeze you all the way to the sun!",
    "stage.ice.clear_line": "Ugh... fine, you're stronger than you look!",
    "stage.ice.midboss": "Big Ice Fairy",
    "stage.ice.quote": "The self-proclaimed strongest fairy of the lake. Watch out for ice rain and frozen bullets.",
    "stage.ice.phase.0": "Frozen Wind",
    # ---- stage 2: garden -------------------------------------------------
    "stage.garden.title": "Rainbow Garden",
    "stage.garden.subtitle": "A rainbow gate at the edge of the mist",
    "stage.garden.boss_name": "Hong Meiling",
    "stage.garden.boss_title": "Gatekeeper of the Mansion",
    "stage.garden.boss_line": "Welcome! But nobody gets past this gate without a dance first.",
    "stage.garden.clear_line": "Ouch... not bad. Go on in, just keep it down.",
    "stage.garden.midboss": "Rainbow Fairy",
    "stage.garden.quote": "The mansion's gatekeeper. Her fists and rainbow-colored danmaku leave nowhere to hide.",
    "stage.garden.phase.0": "Fist Dance",
    # ---- stage 3: scarlet ------------------------------------------------
    "stage.scarlet.title": "Scarlet Moon",
    "stage.scarlet.subtitle": "A crimson moon rises over the mansion",
    "stage.scarlet.boss_name": "Remilia Scarlet",
    "stage.scarlet.boss_title": "Scarlet Devil",
    "stage.scarlet.boss_line": "What a lovely night... The moon is so red tonight. Did you come to play with me?",
    "stage.scarlet.clear_line": "Hmph... you're a strange human. Fine, I'll let you go tonight.",
    "stage.scarlet.midboss": "Scarlet Fairy",
    "stage.scarlet.quote": "Mistress of the mansion and its crimson moon. Spears, bats and scarlet bullets fill the night.",
    "stage.scarlet.phase.0": "Scarlet Wave",
    # ---- stage 4: voile --------------------------------------------------
    "stage.voile.title": "Voile Library",
    "stage.voile.subtitle": "The library where every book is a spell",
    "stage.voile.boss_name": "Patchouli Knowledge",
    "stage.voile.boss_title": "The Unmoving Great Library",
    "stage.voile.boss_line": "A visitor... how unusual. Let me show you the magic I've collected in these books.",
    "stage.voile.clear_line": "Hmph... you handled that better than I expected. You may pass.",
    "stage.voile.midboss": "Library Fairy",
    "stage.voile.quote": "The library's magician. Fire, water, earth, metal, wood and sun: her spell cards have it all.",
    "stage.voile.phase.0": "Elemental Barrage",
    # ---- stage 5: clock --------------------------------------------------
    "stage.clock.title": "Clock Tower",
    "stage.clock.subtitle": "Midnight in the tower of stopping time",
    "stage.clock.boss_name": "Sakuya Izayoi",
    "stage.clock.boss_title": "Perfect and Elegant Maid",
    "stage.clock.boss_line": "Oh, a guest at this hour? The mistress is resting. I'll see you out. Quickly.",
    "stage.clock.clear_line": "Well played. The mistress will see you now.",
    "stage.clock.midboss": "Clockwork Fairy",
    "stage.clock.quote": "Head maid of the mansion and master of time. Her knives come from every direction, all at once.",
    "stage.clock.phase.0": "Maid's Knives",
    # ---- stage 6: extra --------------------------------------------------
    "stage.extra.title": "Forbidden Game",
    "stage.extra.subtitle": "Behind the mansion door, the last game begins",
    "stage.extra.boss_name": "Flandre Scarlet",
    "stage.extra.boss_title": "Diabolic Wave",
    "stage.extra.boss_line": "Hey, let's play! I've been stuck down here forever. Show me something fun!",
    "stage.extra.clear_line": "That was fun! Come play again sometime, okay?",
    "stage.extra.midboss": "Crystal Fairy",
    "stage.extra.quote": "The mansion's deepest secret. Her crystal wings crush everything within reach, and she never holds back.",
    "stage.extra.phase.0": "Crystal Wing",
}

STRINGS["ru"] = {
    # ---- title -----------------------------------------------------------
    "menu.start": "Начать игру",
    "menu.stages": "Выбор стадии",
    "menu.howto": "Как играть",
    "menu.language": "Язык: {name}",
    "menu.quit": "Выход",
    "menu.resume": "Продолжить",
    "menu.restart": "Начать заново",
    "menu.totitle": "В главное меню",
    "menu.retry": "Повторить стадию",
    "menu.next": "Следующая стадия",
    "menu.finale": "Финал",
    "title.sub": "~  данмаку в твоём терминале  ~",
    "title.tagline": "Шесть стадий · шесть боссов · один терминал",
    "title.menu": "* ГЛАВНОЕ МЕНЮ *",
    "title.footer": "Рекорд: {hi:09d}   |   W/S — выбор, Enter — ОК",
    "title.footer_wide": "Рекорд: {hi:09d}   |   W/S — выбор · Enter — ОК · L — язык · M — звук",
    "title.credit": "Фанатская игра по мотивам Touhou Project · v{version}",
    # ---- too small -------------------------------------------------------
    "small.head": "Окно терминала слишком маленькое",
    "small.need": "Нужно минимум {mc}x{mr}, лучше {rc}x{rr}",
    "small.now": "Сейчас: {cols}x{rows}",
    # ---- how to play -----------------------------------------------------
    "howto.title": "* КАК ИГРАТЬ *",
    "howto.goal.head": "ЦЕЛЬ",
    "howto.goal.body": "Пройти шесть стадий, победить всех боссов и не растерять жизни.",
    "howto.controls.head": "УПРАВЛЕНИЕ",
    "howto.controls.move": "Стрелки / WASD — движение. Удерживай клавишу, чтобы лететь.",
    "howto.controls.focus": "Z или Пробел — переключить ФОКУС: медленнее, зато видно хитбокс.",
    "howto.controls.shot": "Стрельба идёт сама. X — бомба: чистит пули, бьёт врагов, ненадолго даёт неуязвимость.",
    "howto.controls.skill": "C — навык: особая атака с перезарядкой. У каждой героини свои выстрелы и бомба.",
    "howto.controls.pause": "P / Esc — пауза. Enter — подтвердить или пропустить диалог. M — звук вкл/выкл.",
    "howto.details.head": "ТОНКОСТИ",
    "howto.details.graze": "Graze: пролетай вплотную к пулям, не задевая их, — растут очки и счётчик граза.",
    "howto.details.items": "Красные P — сила выстрелов (до 4 уровня). Синие ромбы — чистые очки.",
    "howto.details.spell": "Spell Card: победи фазу босса без попаданий и бомб — получишь крупный бонус.",
    "howto.details.tip": "Совет: в тесных местах включай фокус и ищи щель между залпами.",
    "howto.back": "Enter / Esc — назад",
    # ---- stage select ----------------------------------------------------
    "select.title": "* ВЫБОР СТАДИИ *",
    "select.cleared": "ПРОЙДЕНА",
    "select.not_cleared": "не пройдена",
    "select.boss": "Босс: {name} — {title}",
    "select.best": "Лучший результат: {best:09d}",
    "select.back": "Назад",
    "select.hint": "W/S — выбор, Enter — старт, 1-6 — быстрый выбор, Esc — назад",
    # ---- character & skill select ---------------------------------------
    "char.title": "* ВЫБОР ГЕРОИНИ И НАВЫКА *",
    "char.characters": "ГЕРОИНЯ",
    "char.skills": "НАВЫК  [C]",
    "char.bomb": "Бомба: {name}",
    "char.stage": "Вперёд: стадия {id} — {title}",
    "char.hint": "W/S — выбор · A/D — сменить колонку · Enter — начать · Esc — назад",
    # ---- intro -----------------------------------------------------------
    "intro.boss": "БОСС",
    "intro.spell_cards": "SPELL CARDS",
    "intro.attack_suffix": "(атака)",
    "intro.hint": "Enter — начать сразу",
    # ---- pause / results / game over / ending ---------------------------
    "pause.title": "* ПАУЗА *",
    "pause.stage": "Стадия {id}: {title}",
    "pause.hint": "P / Esc — вернуться в игру",
    "results.title": "* СТАДИЯ ПРОЙДЕНА *",
    "results.sub": "STAGE {id} — {title}",
    "results.rank_perfect": "Мастер Spell Card!",
    "results.rank_great": "Блестяще!",
    "results.rank_clear": "Стадия очищена!",
    "results.new_record": "НОВЫЙ РЕКОРД СТАДИИ!",
    "results.best": "Лучший результат: {best:09d}",
    "results.hint": "W/S — выбор · Enter — ОК",
    "stat.score": "Очки",
    "stat.graze": "Graze",
    "stat.time": "Время",
    "stat.time_val": "{v:.1f} с",
    "stat.hits": "Попадания",
    "stat.bombs": "Бомбы",
    "stat.spells": "Spell Cards",
    "gameover.title": "* ИГРА ОКОНЧЕНА *",
    "gameover.hint": "Не сдавайся — попробуй ещё раз!",
    "ending.enter": "* Enter — в главное меню *",
    "ending.credit": "Фанатская игра · Touhou Project принадлежит ZUN / Team Shanghai Alice",
    # ---- in-game HUD -----------------------------------------------------
    "hud.score": "ОЧКИ",
    "hud.hiscore": "РЕКОРД",
    "hud.power": "СИЛА",
    "hud.graze": "ГРАЗ",
    "hud.boss": "БОСС",
    "hud.midboss": "МИНИ-БОСС",
    "hud.attack": "АТАКА",
    "hud.spellcard": "SPELL CARD",
    "hud.spell_ok": "без хитов",
    "hud.spell_fail": "провал",
    "hud.boss_down": "Повержен!",
    "hud.boss_approaching": "приближается...",
    "hud.boss_dialog": "диалог...",
    "hud.ahead": "ВПЕРЕДИ",
    "hud.quote_default": "Лети вперёд и не дай себя задеть!",
    "hud.skill_ready": "ГОТОВО",
    "hud.muted": "БЕЗ ЗВУКА",
    "hud.sound_on": "ЗВУК ВКЛ",
    "hud.ctrl.move": "ДВИЖЕНИЕ",
    "hud.ctrl.focus": "ФОКУС",
    "hud.ctrl.bomb": "БОМБА",
    "hud.ctrl.pause": "ПАУЗА",
    "hud.ctrl.skill": "НАВЫК",
    "hud.ctrl.move_s": "WASD — движ.",
    "hud.ctrl.focus_s": "Z — фокус",
    "hud.ctrl.bomb_s": "X — бомба",
    "hud.ctrl.pause_s": "P — пауза",
    "hud.ctrl.skill_s": "C — навык",
    "hud.spell_caption": "SPELL CARD",
    "hud.nonspell_caption": "NON-SPELL",
    "dialog.hint": "Enter / Z — продолжить",
    "banner.clear_sub": "ПОБЕДА",
    "banner.attack_sub": "АТАКА",
    "banner.midboss_sub": "МИНИ-БОСС",
    # ---- toasts ----------------------------------------------------------
    "toast.hit": "ПОПАДАНИЕ!",
    "toast.bomb": "БОМБА!",
    "toast.midboss_down": "Мини-босс повержен!  +{score}",
    "toast.spell_captured": "Spell Card взята!  +{bonus}",
    "toast.spell_failed": "Spell Card провалена",
    "toast.spell_timeout": "Spell Card провалена: время вышло",
    "toast.boss_timeout": "Время вышло — босс отступает",
    "toast.stage_clear": "Стадия пройдена!  +{bonus}",
    "toast.power": "Сила {power}!",
    "toast.skill_cd": "Навык перезаряжается ({left:.1f} с)",
    # ---- CLI -------------------------------------------------------------
    "cli.desc": "Touhou Terminal — данмаку-игра в терминале (truecolor, только стандартная библиотека).",
    "cli.help": "показать эту справку и выйти",
    "cli.stage": "сразу начать со стадии N (1-6)",
    "cli.reset_save": "сбросить рекорды, прогресс и настройки",
    "cli.save_file": "альтернативный файл сохранения",
    "cli.seed": "фиксированный seed случайности",
    "cli.lang": "язык интерфейса: en, ru, zh (по умолчанию en)",
    "cli.no_music": "отключить музыку",
    "cli.no_sfx": "отключить звуковые эффекты",
    'cli.music_dir': 'папка с твоими музыкальными файлами (mp3/ogg/wav/flac), заменяющими встроенные треки',
    "cli.character": "героиня: reimu, marisa, sakuya",
    "cli.skill": "навык: orb, spark, timestop, slash",
    "cli.update": 'обновить игру до последней версии и выйти',
    "cli.check_update": 'проверить на GitHub, есть ли новая версия, и выйти',
    'update.checking': 'Проверяю обновления на GitHub...',
    'update.up_to_date': 'Touhou Terminal {version} — уже последняя версия.',
    'update.available': 'Доступно обновление: {current} -> {latest}. Запусти: python3 touhou.py --update',
    'update.updating': 'Обновляюсь {current} -> {latest}...',
    'update.updated': 'Обновлено до Touhou Terminal {version}!',
    'update.restart': 'Запусти игру снова: python3 touhou.py',
    'update.manual': 'Чтобы получить последнюю версию, склонируй её заново: git clone {url}',
    'update.err_nogit': 'Эта копия — не git-репозиторий, поэтому она не может обновиться сама.',
    'update.err_network': 'Не удалось связаться с GitHub для проверки обновлений ({detail}).',
    'update.err_dirty': 'В отслеживаемых файлах есть незакоммиченные изменения. Закоммить или спрячь их перед обновлением.',
    'update.err_diverged': 'Локальная и удалённая истории разошлись (локальных коммитов впереди: {ahead}). Обновись вручную через git pull.',
    'update.err_failed': 'Обновление не удалось: {detail}',
    "cli.err_reset": "Не удалось удалить сохранение: {exc}",
    "cli.err_tty": "Touhou Terminal нужно запускать в настоящем терминале (stdin/stdout — TTY).",
    "cli.err_try": "Попробуй: python3 touhou.py",
    # ---- playable characters ---------------------------------------------
    "char.reimu.name": "Хакурей Рэйму",
    "char.reimu.role": "Ровный веер выстрелов",
    "char.reimu.bomb": "Фантазм-печать",
    "char.marisa.name": "Мариса Кирисамэ",
    "char.marisa.role": "Мощный узкий огонь",
    "char.marisa.bomb": "Мастер Спарк",
    "char.sakuya.name": "Сайка Идзаёй",
    "char.sakuya.role": "Быстрый веер ножей",
    "char.sakuya.bomb": "Мир Сайки",
    # ---- selectable skills -----------------------------------------------
    "skill.orb.name": "Амулет-самонавод",
    "skill.orb.desc": "Выпускает самонаводящиеся амулеты по ближайшему врагу.",
    "skill.spark.name": "Мини-Спарк",
    "skill.spark.desc": "Пробивающий лазер прямо вперёд.",
    "skill.timestop.name": "Остановка времени",
    "skill.timestop.desc": "Замедляет врагов и пули на 2,5 с.",
    "skill.slash.name": "Взмах души",
    "skill.slash.desc": "Широкий удар: стирает пули рядом и ранит врагов.",
    # ---- ending ----------------------------------------------------------
    "ending.line.0": "Багровая луна медленно тает в утреннем небе.",
    "ending.line.1": "Феи разлетаются, и над садом снова поют птицы.",
    "ending.line.2": "Ты идёшь домой под тающие звёзды — с историей, в которую поверит только твой терминал.",
    "ending.line.3": "Спасибо за игру!",
    # ---- stage 1: ice ----------------------------------------------------
    "stage.ice.title": "Ледяной туман",
    "stage.ice.subtitle": "Замёрзшее озеро под зимней луной",
    "stage.ice.boss_name": "Чирно",
    "stage.ice.boss_title": "Ледяная фея",
    "stage.ice.boss_line": "Эй, человек! Сейчас я заморожу тебя до самого солнца!",
    "stage.ice.clear_line": "Ах... ну ладно, ты сильнее, чем кажешься!",
    "stage.ice.midboss": "Большая ледяная фея",
    "stage.ice.quote": "Самоуверенная фея, что живёт у озера. Осторожнее с ледяным дождём и замёрзшими пулями.",
    "stage.ice.phase.0": "Ледяной ветер",
    # ---- stage 2: garden -------------------------------------------------
    "stage.garden.title": "Радужный сад",
    "stage.garden.subtitle": "Радужные ворота на краю тумана",
    "stage.garden.boss_name": "Хон Мэйлин",
    "stage.garden.boss_title": "Хранительница ворот особняка",
    "stage.garden.boss_line": "Добро пожаловать! Но дальше ворот я тебя не пущу — придётся потанцевать!",
    "stage.garden.clear_line": "Ох... неплохо. Проходи, только не шуми.",
    "stage.garden.midboss": "Радужная фея",
    "stage.garden.quote": "Хранительница ворот особняка. Её кулаки и радужное данмаку не оставляют места для манёвра.",
    "stage.garden.phase.0": "Танец кулаков",
    # ---- stage 3: scarlet ------------------------------------------------
    "stage.scarlet.title": "Багровая луна",
    "stage.scarlet.subtitle": "Алая луна встаёт над особняком",
    "stage.scarlet.boss_name": "Ремилия Скарлет",
    "stage.scarlet.boss_title": "Алый дьявол",
    "stage.scarlet.boss_line": "Какая красивая ночь... Луна сегодня такая алая. Ты пришла поиграть со мной?",
    "stage.scarlet.clear_line": "Хм-хм... Ты и правда интересный человек. Ладно, сегодня я тебя отпущу.",
    "stage.scarlet.midboss": "Багровая фея",
    "stage.scarlet.quote": "Хозяйка особняка и его багровой луны. Копья, летучие мыши и алые пули заполнят ночь.",
    "stage.scarlet.phase.0": "Алая волна",
    # ---- stage 4: voile --------------------------------------------------
    "stage.voile.title": "Библиотека Вуаль",
    "stage.voile.subtitle": "Библиотека, где каждая книга — заклинание",
    "stage.voile.boss_name": "Патчели Нолидж",
    "stage.voile.boss_title": "Недвижимая великая библиотека",
    "stage.voile.boss_line": "Посетитель... какая редкость. Покажу тебе магию, собранную в этих книгах.",
    "stage.voile.clear_line": "Хм... Ты справился лучше, чем я ожидала. Можешь идти.",
    "stage.voile.midboss": "Библиотечная фея",
    "stage.voile.quote": "Волшебница, живущая среди книг. Огонь, вода, земля, металл, дерево и солнце — в её картах есть всё.",
    "stage.voile.phase.0": "Стихийный обстрел",
    # ---- stage 5: clock --------------------------------------------------
    "stage.clock.title": "Часовая башня",
    "stage.clock.subtitle": "Полночь в башне остановленного времени",
    "stage.clock.boss_name": "Сайка Идзаёй",
    "stage.clock.boss_title": "Идеальная и элегантная служанка",
    "stage.clock.boss_line": "Гость в такой час? Госпожа отдыхает. Провожу вас... быстро.",
    "stage.clock.clear_line": "Неплохо сыграно. Госпожа вас примет.",
    "stage.clock.midboss": "Фея-часовщица",
    "stage.clock.quote": "Старшая горничная особняка и повелительница времени. Её ножи летят со всех сторон — и сразу.",
    "stage.clock.phase.0": "Ножи горничной",
    # ---- stage 6: extra --------------------------------------------------
    "stage.extra.title": "Запретная игра",
    "stage.extra.subtitle": "За дверью особняка начинается последняя игра",
    "stage.extra.boss_name": "Фландре Скарлет",
    "stage.extra.boss_title": "Дьявольская волна",
    "stage.extra.boss_line": "Эй, давай поиграем! Я так долго сижу тут внизу — покажи мне что-нибудь весёлое!",
    "stage.extra.clear_line": "Вот это было весело! Приходи поиграть ещё, ладно?",
    "stage.extra.midboss": "Хрустальная фея",
    "stage.extra.quote": "Самая тёмная тайна особняка. Её хрустальные крылья сметают всё вокруг, а сдерживаться она так и не научилась.",
    "stage.extra.phase.0": "Хрустальные крылья",
}


STRINGS["zh"] = {
    # ---- title -----------------------------------------------------------
    "menu.start": "开始游戏",
    "menu.stages": "选择关卡",
    "menu.howto": "游戏说明",
    "menu.language": "语言：{name}",
    "menu.quit": "退出游戏",
    "menu.resume": "继续游戏",
    "menu.restart": "重新开始本关",
    "menu.totitle": "返回标题",
    "menu.retry": "重试本关",
    "menu.next": "下一关",
    "menu.finale": "结局",
    "title.sub": "~  终端里的弹幕地狱  ~",
    "title.tagline": "六个关卡 · 六位首领 · 一个终端",
    "title.menu": "* 主菜单 *",
    "title.footer": "最高分：{hi:09d}   |   W/S —— 选择，Enter —— 确认",
    "title.footer_wide": "最高分：{hi:09d}   |   W/S —— 选择 · Enter —— 确认 · L —— 语言 · M —— 声音",
    "title.credit": "东方Project同人游戏 · v{version}",
    # ---- too small -------------------------------------------------------
    "small.head": "终端窗口太小了",
    "small.need": "至少需要 {mc}x{mr}，推荐 {rc}x{rr}",
    "small.now": "当前：{cols}x{rows}",
    # ---- how to play -----------------------------------------------------
    "howto.title": "* 游戏说明 *",
    "howto.goal.head": "目标",
    "howto.goal.body": "通关六个关卡，击败所有首领，别把命用完。",
    "howto.controls.head": "操作",
    "howto.controls.move": "方向键 / WASD —— 移动。按住方向键可持续飞行。",
    "howto.controls.focus": "Z 或空格 —— 切换「低速」：移动变慢，但能看到判定点。",
    "howto.controls.shot": "自机会自动射击。X —— 炸弹：清除子弹、伤害敌人，并短暂无敌。",
    "howto.controls.skill": "C —— 技能：有冷却时间的特殊招式。每位少女的弹幕和炸弹都不同。",
    "howto.controls.pause": "P / Esc —— 暂停。Enter —— 确认或跳过对话。M —— 开关声音。",
    "howto.details.head": "技巧",
    "howto.details.graze": "擦弹：贴着子弹飞过而不被击中，可获得额外分数并提升擦弹数。",
    "howto.details.items": "红色 P 提升火力（最高 4 级）。蓝色道具只换分数。",
    "howto.details.spell": "符卡：无伤且不放炸弹地击破首领的符卡阶段，可获得高额奖励。",
    "howto.details.tip": "提示：弹幕密集时开启低速，在弹幕之间寻找缝隙。",
    "howto.back": "Enter / Esc —— 返回",
    # ---- stage select ----------------------------------------------------
    "select.title": "* 选择关卡 *",
    "select.cleared": "已通关",
    "select.not_cleared": "未通关",
    "select.boss": "首领：{name} —— {title}",
    "select.best": "最高分：{best:09d}",
    "select.back": "返回",
    "select.hint": "W/S —— 选择，Enter —— 开始，1-6 —— 快速选择，Esc —— 返回",
    # ---- character & skill select ---------------------------------------
    "char.title": "* 选择角色与技能 *",
    "char.characters": "角色",
    "char.skills": "技能  [C]",
    "char.bomb": "炸弹：{name}",
    "char.stage": "下一关：第 {id} 关 —— {title}",
    "char.hint": "W/S —— 选择 · A/D —— 切换栏 · Enter —— 开始 · Esc —— 返回",
    # ---- intro -----------------------------------------------------------
    "intro.boss": "首领",
    "intro.spell_cards": "符卡",
    "intro.attack_suffix": "（通常攻击）",
    "intro.hint": "Enter —— 立即开始",
    # ---- pause / results / game over / ending ---------------------------
    "pause.title": "* 暂停 *",
    "pause.stage": "第 {id} 关：{title}",
    "pause.hint": "P / Esc —— 继续游戏",
    "results.title": "* 关卡通过 *",
    "results.sub": "STAGE {id} —— {title}",
    "results.rank_perfect": "符卡大师！",
    "results.rank_great": "精彩绝伦！",
    "results.rank_clear": "关卡完成！",
    "results.new_record": "新的关卡纪录！",
    "results.best": "最高分：{best:09d}",
    "results.hint": "W/S —— 选择 · Enter —— 确认",
    "stat.score": "分数",
    "stat.graze": "擦弹",
    "stat.time": "用时",
    "stat.time_val": "{v:.1f} 秒",
    "stat.hits": "被弹",
    "stat.bombs": "炸弹",
    "stat.spells": "符卡",
    "gameover.title": "* 游戏结束 *",
    "gameover.hint": "别放弃，再试一次！",
    "ending.enter": "* Enter —— 返回标题画面 *",
    "ending.credit": "同人游戏 · 东方Project版权归 ZUN / 上海爱丽丝幻乐团所有",
    # ---- in-game HUD -----------------------------------------------------
    "hud.score": "分数",
    "hud.hiscore": "最高分",
    "hud.power": "火力",
    "hud.graze": "擦弹",
    "hud.boss": "首领",
    "hud.midboss": "中首领",
    "hud.attack": "通常攻击",
    "hud.spellcard": "符卡",
    "hud.spell_ok": "无伤中",
    "hud.spell_fail": "已失败",
    "hud.boss_down": "已击破！",
    "hud.boss_approaching": "正在登场……",
    "hud.boss_dialog": "对话中……",
    "hud.ahead": "即将登场",
    "hud.quote_default": "向前飞，别被弹幕打中！",
    "hud.skill_ready": "就绪",
    "hud.muted": "已静音",
    "hud.sound_on": "声音开启",
    "hud.ctrl.move": "移动",
    "hud.ctrl.focus": "低速",
    "hud.ctrl.bomb": "炸弹",
    "hud.ctrl.pause": "暂停",
    "hud.ctrl.skill": "技能",
    "hud.ctrl.move_s": "WASD —— 移动",
    "hud.ctrl.focus_s": "Z —— 低速",
    "hud.ctrl.bomb_s": "X —— 炸弹",
    "hud.ctrl.pause_s": "P —— 暂停",
    "hud.ctrl.skill_s": "C —— 技能",
    "hud.spell_caption": "符卡",
    "hud.nonspell_caption": "通常攻击",
    "dialog.hint": "Enter / Z —— 继续",
    "banner.clear_sub": "胜利",
    "banner.attack_sub": "通常攻击",
    "banner.midboss_sub": "中首领",
    # ---- toasts ----------------------------------------------------------
    "toast.hit": "被弹！",
    "toast.bomb": "炸弹！",
    "toast.midboss_down": "中首领击破！  +{score}",
    "toast.spell_captured": "符卡收取成功！  +{bonus}",
    "toast.spell_failed": "符卡收取失败",
    "toast.spell_timeout": "符卡收取失败：时间耗尽",
    "toast.boss_timeout": "时间到 —— 首领撤退了",
    "toast.stage_clear": "关卡通过！  +{bonus}",
    "toast.power": "火力 {power}！",
    "toast.skill_cd": "技能冷却中（{left:.1f} 秒）",
    # ---- CLI -------------------------------------------------------------
    "cli.desc": "Touhou Terminal —— 终端里的弹幕射击游戏（真彩色，仅用标准库）。",
    "cli.help": "显示此帮助信息并退出",
    "cli.stage": "直接从第 N 关开始（1-6）",
    "cli.reset_save": "重置最高分、进度和设置",
    "cli.save_file": "使用其他存档文件",
    "cli.seed": "固定随机种子",
    "cli.lang": "界面语言：en、ru、zh（默认 en）",
    "cli.no_music": "关闭音乐",
    "cli.no_sfx": "关闭音效",
    'cli.music_dir': '放置自定义音乐文件的文件夹（mp3/ogg/wav/flac），用于替换内置曲目',
    "cli.character": "可选角色：reimu、marisa、sakuya",
    "cli.skill": "可选技能：orb、spark、timestop、slash",
    "cli.update": '将游戏更新到最新版本并退出',
    "cli.check_update": '检查 GitHub 上是否有新版本并退出',
    'update.checking': '正在检查 GitHub 上的更新……',
    'update.up_to_date': 'Touhou Terminal {version} 已是最新版本。',
    'update.available': '有可用更新：{current} -> {latest}。请运行：python3 touhou.py --update',
    'update.updating': '正在更新 {current} -> {latest}……',
    'update.updated': '已更新到 Touhou Terminal {version}！',
    'update.restart': '请重新运行游戏：python3 touhou.py',
    'update.manual': '要获取最新版本，请重新克隆：git clone {url}',
    'update.err_nogit': '这份副本不是 git 仓库，因此无法自动更新。',
    'update.err_network': '无法连接 GitHub 检查更新（{detail}）。',
    'update.err_dirty': '已跟踪的文件中有未提交的修改，请先提交或暂存后再更新。',
    'update.err_diverged': '本地与远程提交历史已分叉（本地多出 {ahead} 个提交）。请手动执行 git pull 更新。',
    'update.err_failed': '更新失败：{detail}',
    "cli.err_reset": "无法删除存档：{exc}",
    "cli.err_tty": "Touhou Terminal 需要在真正的终端中运行（stdin/stdout 必须是 TTY）。",
    "cli.err_try": "试试：python3 touhou.py",
    # ---- playable characters ---------------------------------------------
    "char.reimu.name": "博丽灵梦",
    "char.reimu.role": "均衡的直线弹幕",
    "char.reimu.bomb": "梦想封印",
    "char.marisa.name": "雾雨魔理沙",
    "char.marisa.role": "高威力窄射角",
    "char.marisa.bomb": "极限火花",
    "char.sakuya.name": "十六夜咲夜",
    "char.sakuya.role": "高速广角飞刀",
    "char.sakuya.bomb": "咲夜的世界",
    # ---- selectable skills -----------------------------------------------
    "skill.orb.name": "追踪御札",
    "skill.orb.desc": "向最近的敌人发射追踪御札。",
    "skill.spark.name": "迷你魔炮",
    "skill.spark.desc": "向前发射贯穿激光。",
    "skill.timestop.name": "时间停止",
    "skill.timestop.desc": "令敌人与子弹减速 2.5 秒。",
    "skill.slash.name": "断魂斩",
    "skill.slash.desc": "大范围斩击：清除周围子弹并伤害敌人。",
    # ---- ending ----------------------------------------------------------
    "ending.line.0": "绯红的月亮在晨空中缓缓淡去。",
    "ending.line.1": "妖精们四散而去，花园里又响起了鸟鸣。",
    "ending.line.2": "你带着一身星光走回家，这段经历说给谁听都不会信——除了你的终端。",
    "ending.line.3": "感谢游玩！",
    # ---- stage 1: ice ----------------------------------------------------
    "stage.ice.title": "冰之雾",
    "stage.ice.subtitle": "冬日明月下的冰封之湖",
    "stage.ice.boss_name": "琪露诺",
    "stage.ice.boss_title": "冰之妖精",
    "stage.ice.boss_line": "喂，人类！我要把你冻到太阳那里去！",
    "stage.ice.clear_line": "呜……好吧，你比看上去厉害嘛！",
    "stage.ice.midboss": "大冰妖精",
    "stage.ice.quote": "自称湖畔最强的妖精。小心冰雨和冻结的子弹。",
    "stage.ice.phase.0": "冰之风",
    # ---- stage 2: garden -------------------------------------------------
    "stage.garden.title": "彩虹花园",
    "stage.garden.subtitle": "雾之湖畔的彩虹门",
    "stage.garden.boss_name": "红美铃",
    "stage.garden.boss_title": "红魔馆的门卫",
    "stage.garden.boss_line": "欢迎光临！不过想进这扇门，先陪我跳支舞吧！",
    "stage.garden.clear_line": "哎呀……身手不错。进去吧，别吵到大小姐。",
    "stage.garden.midboss": "彩虹妖精",
    "stage.garden.quote": "红魔馆的门卫。她的拳脚和彩虹弹幕让你无处可躲。",
    "stage.garden.phase.0": "拳法之舞",
    # ---- stage 3: scarlet ------------------------------------------------
    "stage.scarlet.title": "绯红之月",
    "stage.scarlet.subtitle": "红月升起在洋馆之上",
    "stage.scarlet.boss_name": "蕾米莉亚·斯卡蕾特",
    "stage.scarlet.boss_title": "鲜红恶魔",
    "stage.scarlet.boss_line": "多美的夜晚……今晚的月亮真红啊。你是来陪我玩的吗？",
    "stage.scarlet.clear_line": "哼……你倒是个有趣的人类。好吧，今晚就放你一马。",
    "stage.scarlet.midboss": "绯红妖精",
    "stage.scarlet.quote": "洋馆的主人，统领绯红之月。长枪、蝙蝠与猩红的子弹将填满夜空。",
    "stage.scarlet.phase.0": "猩红之潮",
    # ---- stage 4: voile --------------------------------------------------
    "stage.voile.title": "巴瓦鲁图书馆",
    "stage.voile.subtitle": "每一本书都是咒语的图书馆",
    "stage.voile.boss_name": "帕秋莉·诺蕾姬",
    "stage.voile.boss_title": "不动的大图书馆",
    "stage.voile.boss_line": "居然有客人……真少见。让你见识一下这些书里记载的魔法吧。",
    "stage.voile.clear_line": "哼……比我想的还能干。过去吧。",
    "stage.voile.midboss": "图书馆妖精",
    "stage.voile.quote": "住在书堆里的魔法使。火、水、土、金、木、日——她的符卡样样俱全。",
    "stage.voile.phase.0": "元素弹幕",
    # ---- stage 5: clock --------------------------------------------------
    "stage.clock.title": "钟楼",
    "stage.clock.subtitle": "时间停止之塔的午夜",
    "stage.clock.boss_name": "十六夜咲夜",
    "stage.clock.boss_title": "完美而潇洒的从者",
    "stage.clock.boss_line": "这个时间还有客人？大小姐正在休息。请回吧——很快的。",
    "stage.clock.clear_line": "身手不凡。大小姐同意见您了。",
    "stage.clock.midboss": "钟表妖精",
    "stage.clock.quote": "洋馆的女仆长，操纵时间之人。她的飞刀会从四面八方同时袭来。",
    "stage.clock.phase.0": "女仆的飞刀",
    # ---- stage 6: extra --------------------------------------------------
    "stage.extra.title": "禁忌游戏",
    "stage.extra.subtitle": "洋馆门后，最后的游戏开始了",
    "stage.extra.boss_name": "芙兰朵露·斯卡蕾特",
    "stage.extra.boss_title": "恶魔之妹",
    "stage.extra.boss_line": "喂，来玩吧！我在下面憋了好久了——给我看点有意思的嘛！",
    "stage.extra.clear_line": "真有意思！下次再来陪我玩，好不好？",
    "stage.extra.midboss": "水晶妖精",
    "stage.extra.quote": "洋馆最深处的秘密。她的水晶之翼会碾碎触手可及的一切，而且她从不懂什么叫手下留情。",
    "stage.extra.phase.0": "水晶之翼",
}

def stage_text(obj, field: str, **kw) -> str:
    """Localized text for a stage/boss field (``obj`` is a Stage-like or a key)."""
    key = obj if isinstance(obj, str) else getattr(obj, "key", str(obj))
    return t(f"stage.{key}.{field}", **kw)


def phase_text(stage_key: str, phases: list, i: int, lang: str | None = None) -> str:
    """Display name of boss phase *i*: Spell Cards stay English, the rest localize."""
    phase = phases[i]
    if getattr(phase, "spell", True):
        return phase.name
    return t(f"stage.{stage_key}.phase.{i}", lang)


# Sanity: make sure every language has every key (filled in below the tables).
for _code, _table in STRINGS.items():
    _missing = [k for k in STRINGS[DEFAULT_LANG] if k not in _table]
    if _missing:  # pragma: no cover - guarded by tests
        raise RuntimeError(f"i18n: {_code} is missing keys: {_missing[:8]}")
__all__ = [
    "LANGS", "DEFAULT_LANG", "LANG_ORDER", "LANG_NAMES", "STRINGS",
    "normalize_lang", "get_lang", "set_lang", "next_lang", "t", "quote", "lang_name",
    "stage_text", "phase_text",
]
