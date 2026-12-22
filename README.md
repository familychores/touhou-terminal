# Touhou Terminal

**A Touhou Project-style bullet hell (danmaku) that runs right in your terminal.**

**English** · [Русский](#русский) · [中文](#中文)

Six stages, six bosses, three playable girls, four skills and thousands of bullets — drawn with `▀` half-block characters in true 24-bit color. No engine, no image files, no dependencies: just Python and your terminal.

Screenshots and the demo GIF live on the project page: <https://familychores.github.io/touhou-terminal/>

![Title screen](docs/screenshots/title.png)

## Features

- **Half-block pixel art.** Every `▀` cell is two pixels: the top half is the foreground color, the bottom half the background. A 72×80 pixel canvas fills a 120×40 terminal, with a regular text layer on top.
- **60 Hz physics, 30 fps rendering.** Logic runs in fixed steps; output is only the changed lines via ANSI diffing, so the picture never flickers or floods the terminal.
- **Real danmaku mechanics:** focus mode with a visible hitbox, grazing, bombs, shot power up to level 4, Spell Card bonuses and per-stage high scores.
- **Three playable characters.** Reimu (balanced straight shots), Marisa (heavy, narrow fire) and Sakuya (fast, wide knives) — each with her own shot pattern, bomb and stats.
- **Four equippable skills** on a cooldown (`C`): Homing Amulet, Mini Spark, Time Stop and Soul Slash.
- **Six stages:** Ice Mist, Rainbow Garden, Scarlet Moon, Voile Library, Clock Tower and the extra stage Forbidden Game, each with original backgrounds, mid-bosses, dialogues, boss phases and 17 Spell Cards.
- **Three interface languages:** English (default), 中文 and Русский. Menus, HUD, dialogue, stage data, error messages and this README are localized; Spell Card names stay in English in every language.
- **Original chiptune soundtrack and sound effects.** All 13 music tracks and 21 SFX are synthesized from scratch in pure Python and cached as WAV files — no copyrighted audio is shipped. You can drop your own local music files (for example your own copy of *U.N. Owen Was Her?*) into `~/.config/touhou-terminal/music/` to replace any built-in track — see [Custom music](#custom-music). Music and SFX can be toggled in-game with `M` or disabled with `--no-music` / `--no-sfx`; without a supported audio player the game runs silently.
- **Adaptive layout:** works from 80×26, resizes on the fly; 120×40 or larger recommended.
- **Progress saved** to `~/.config/touhou-terminal/save.json` (records, unlocked stages, language, character, skill, sound).
- **Russian keyboard layout supported:** `ЦФЫВ` move, `Я` — focus, `Ч` — bomb, `З` — pause, `Щ` — quit.

## Requirements

- **Python 3.14+** (standard library only).
- A truecolor terminal (`COLORTERM=truecolor`): kitty, WezTerm, Alacritty, Foot, Konsole, GNOME Terminal, Windows Terminal, etc.
- A monospace font with half-blocks `▀`, Cyrillic and CJK glyphs (for 中文).
- A terminal of at least **80×26** cells; **120×40** gives the best experience.
- Optional, for sound: one of `ffplay`, `paplay` or `pw-play`, and `ffmpeg` for generating the WAV cache.

## Run

```bash
git clone https://github.com/familychores/touhou-terminal.git
cd touhou-terminal
python3 touhou.py
```

Command-line options:

| Option | Action |
|---|---|
| `--lang {en,zh,ru}` | interface language: English (default), 中文, Русский |
| `--character {reimu,marisa,sakuya}` | playable girl |
| `--skill {orb,spark,timestop,slash}` | equipped skill |
| `--stage N` | start immediately at stage 1–6 (skipping the menus) |
| `--no-music` | disable music |
| `--no-sfx` | disable sound effects |
| `--music-dir PATH` | folder with your own music files (default `~/.config/touhou-terminal/music`) |
| `--reset-save` | reset records, progress and settings |
| `--save-file PATH` | use a different save file |
| `--seed N` | fixed random seed |
| `--version` | print the version |
| `--check-update` | check GitHub for a newer version and exit |
| `--update` | update the game to the latest version and exit |
| `-h`, `--help` | show help |

If stdin/stdout is not a terminal, the game exits with a clear message and code 2.

### Updating

```bash
python3 touhou.py --check-update   # is there a newer version?
python3 touhou.py --update         # fast-forward to the latest version
python3 touhou.py                  # launch the updated game
```

`--update` runs `git fetch` + `git merge --ff-only` on your clone, so it never overwrites local edits: if tracked files have uncommitted changes, it stops and tells you to commit or stash them first. Copies downloaded as a ZIP (without `.git`) can't self-update — the command prints the `git clone` line to make a fresh checkout. Re-run `--update` any time a new version ships.

### Custom music

The repository ships only original chiptune, so no ZUN soundtrack or fan remix is bundled. You can still play your **own** music in the game: put audio files you legally have into `~/.config/touhou-terminal/music/` (or any folder passed with `--music-dir PATH`, or `$TOUHOU_MUSIC_DIR`). Supported formats: `.mp3`, `.flac`, `.ogg`, `.opus`, `.wav`, `.m4a`, `.aac`.

Name a file after the track, stage or heroine it should replace — matching ignores case, spaces, punctuation and leading track numbers like `02. `:

```text
~/.config/touhou-terminal/music/
├── 02. Beloved Tomboyish Girl.mp3              # Cirno — stage 1 and her boss fight
├── 04. Shanghai Teahouse ~ Chinese Tea.flac    # Meiling — stage 2 and her boss fight
├── 06. Septette for the Dead Princess.ogg      # Remilia — stage 3 and her boss fight
├── 08. Locked Girl ~ The Girl's Secret Room.mp3  # Patchouli — stage 4 and her boss fight
├── 10. Lunar Clock ~ Luna Dial.mp3             # Sakuya — stage 5 and her boss fight
├── U.N. Owen Was Her?.ogg                      # Flandre — stage 6 and the final boss
├── stage1.mp3 ... stage6.mp3                   # per-stage themes
├── title.flac                                  # title screen / menus
└── ending.mp3                                  # ending / credits
```

**Every heroine has her own boss slot.** If no custom file matches, the slot falls back to a built-in synthesized boss theme:

| Girl | Stage | Boss slot | File names that work (case/punctuation-insensitive) |
|---|---|---|---|
| Cirno | 1 | `cirno` (builtin `boss1`) | `cirno`, `beloved_tomboyish_girl`, `otenba`, `おてんば恋娘` |
| Meiling | 2 | `meiling` (builtin `boss1`) | `meiling`, `chinese_tea`, `shanghai_teahouse`, `上海紅茶館` |
| Remilia | 3 | `remilia` (builtin `boss2`) | `remilia`, `septette`, `septette_for_the_dead_princess`, `亡き王女の為のセプテット` |
| Patchouli | 4 | `patchouli` (builtin `boss2`) | `patchouli`, `locked_girl`, `locked_girl_the_girls_secret_room`, `ラクトガール` |
| Sakuya | 5 | `sakuya` (builtin `boss3`) | `sakuya`, `lunar_clock`, `luna_dial`, `flowering_night`, `月時計` |
| Flandre | 6 | `final` | `flandre`, `un_owen`, `un_owen_was_her`, `owen` |

A stage file can also be named after its heroine (`cirno.mp3` plays through all of stage 1 including the boss, `remilia.mp3` through stage 3, and so on). Stage, title and ending slots also accept the official Touhou 6 titles:

| Slot | Official track aliases |
|---|---|
| `title` | `a_dream_more_scarlet_than_red`, `赤より紅い夢` |
| `stage1` | `a_soul_as_red_as_a_ground_cherry`, `hoozuki`, `ほおずきみたいに紅い魂` |
| `stage2` | `lunate_elf`, `ルーネイトエルフ` |
| `stage3` | `shanghai_alice_of_meiji_17`, `明治十七年の上海アリス` |
| `stage4` | `voile_the_magic_library`, `ヴワル魔法図書館` |
| `stage5` | `maid_and_the_pocketwatch_of_blood`, `メイドと血の懐中時計` |
| `stage6` | `the_centennial_festival_for_magical_girls`, `魔法少女達の百年祭` |
| `final` | `un_owen_was_her`, `U.N.オーエンは彼女なのか` |
| `ending` | `eternity_more_transient_than_scarlet`, `crimson_belvedere`, `紅より儚い永遠`, `紅楼` |

Rules of thumb: a file named exactly after the slot (for example `stage6.mp3` or `remilia.mp3`) beats alias matches; alias matches prefer `.mp3`/`.flac`/`.ogg` over `.wav`; a custom file always replaces the built-in track for that slot, and deleting it restores the chiptune. The generic keys `boss1`, `boss2`, `boss3` still work as fallbacks for both girls of their group. Playback needs one of `ffplay`, `pw-play` or `paplay`.

## Controls

| Keys | Action |
|---|---|
| Arrows / `W` `A` `S` `D` | move (hold a key to keep flying) |
| `Z` or `Space` | toggle focus: slower movement, visible hitbox |
| `X` | bomb: clears bullets, damages enemies, brief invulnerability |
| `C` | use the equipped skill (recharges on its own timer) |
| `P` / `Esc` | pause menu |
| `Enter` / `Z` / `Space` | confirm, advance dialogue, skip the intro card |
| `W` `S` / arrows | navigate menus |
| `A` `D` | switch column on the character select screen |
| `1`–`6` | quick-pick a stage on the stage select screen |
| `L` (title screen) | cycle interface language: English → 中文 → Русский |
| `M` | toggle all sound on/off |
| `Ctrl+C` | quit at any time |

On the Russian layout `Ц` `Ф` `Ы` `В` act as arrows, `Я` is `Z`, `Ч` is `X`, `З` is `P`, `Щ` is `Q`.

## Characters and skills

Pick any girl and any skill on the character select screen (`--character` and `--skill` skip the menus). Shots fire automatically — a character defines their shape, firing rate and damage, plus bomb power and duration. The skill is an extra active ability with its own cooldown.

| Character | Shot style | Bomb |
|---|---|---|
| **Reimu Hakurei** | Balanced straight shots, 4-way spread at max power | Fantasy Seal |
| **Marisa Kirisame** | Slower, heavier shots; narrow and strong | Master Spark |
| **Sakuya Izayoi** | Fast knives, widest spread | Sakuya's World |

| Skill | Cooldown | Effect |
|---|---|---|
| **Homing Amulet** (`orb`) | 9 s | Fires six homing amulets at the nearest enemy |
| **Mini Spark** (`spark`) | 12 s | Piercing laser straight ahead |
| **Time Stop** (`timestop`) | 16 s | Slows enemies and bullets for 2.5 s |
| **Soul Slash** (`slash`) | 10 s | Wipes nearby bullets and cuts foes around you |

## Stages

| # | Stage | Boss | Spell Cards |
|---|---|---|---|
| 1 | **Ice Mist** — a frozen lake under the winter moon | Cirno, Ice Fairy | Ice Sign «Icicle Fall» · Freeze Sign «Perfect Freeze» |
| 2 | **Rainbow Garden** — a rainbow gate at the edge of the mist | Hong Meiling, Gatekeeper of the Mansion | Rainbow Sign «Rainbow Wind Chime» · Colorful Sign «Colorful Light Wind Chime» |
| 3 | **Scarlet Moon** — a crimson moon rises over the mansion | Remilia Scarlet, Scarlet Devil | Scarlet Sign «Scarlet Shoot» · Curse «Vlad Tepes' Curse» · Divine Spear «Spear of the Non-Existent God» |
| 4 | **Voile Library** — the library where every book is a spell | Patchouli Knowledge, The Unmoving Great Library | Fire Sign «Agni Shine» · Sun Sign «Royal Flare» · Five Elements «Philosopher's Stone» |
| 5 | **Clock Tower** — midnight in the tower of stopping time | Sakuya Izayoi, Perfect and Elegant Maid | Illusion Sign «Jack the Ripper» · Time Sign «Sakuya's World» · Silver Sign «Silver Bound» |
| 6 | **Forbidden Game** — behind the mansion door, the last game begins | Flandre Scarlet, Diabolic Wave | Taboo «Four of a Kind» · Taboo «Kagome, Kagome» · Taboo «Maze of Love» · QED «477» |

Each stage starts with streaming, sweeping and hovering fairies, a mid-boss and a pre-boss rush before the boss dialogue. A boss fight is a chain of phases: a non-spell opener, then the Spell Cards. The sixth stage is the extra stage and the hardest; it is unlocked together with the others so you can practise any stage from the start.

## Tips

- **Shots are automatic.** Focus on the bullets: with focus held (`Z`) the hitbox is tiny and movement is precise.
- **Graze.** Passing close to a bullet gives points and raises your graze count — without costing a life. Don't get greedy.
- **Spell Cards.** Clear a boss phase without getting hit or bombing to capture it: a big score bonus and a star in the results. A timeout gives no bonus.
- **Bombs are for saving runs.** `X` clears bullets, hits the boss and makes you briefly invulnerable; in a tight spot a bomb is cheaper than a life.
- **Red P items** raise shot power (up to level 4); **blue items** are pure score.
- **Use your skill.** Each girl carries one of four skills on a short cooldown — Homing Amulet for steady damage, Mini Spark for bosses, Time Stop and Soul Slash for escaping dense patterns.

## How it works

| File | Purpose |
|---|---|
| `touhou.py` | entry point |
| `game/app.py` | scenes and menus: title, How to Play, stage select, character select, intro, play, pause, results, game over, ending; CLI and save handling |
| `game/play.py` | game session: player, shots, enemies, boss phases, grazing, collisions, bombs, skills, HUD |
| `game/chars.py` | playable characters, shots, bombs and skills |
| `game/stages.py` | six stages: waves, dialogues, bosses, mid-bosses, Spell Cards |
| `game/patterns.py` | bullets and patterns: rings, fans, aimed volleys, palettes, rainbow cycle |
| `game/core.py` | colors, 5×7 pixel font, character sprites and icons |
| `game/background.py` | procedural backgrounds: sky, moon, fog, garden, library, clock tower, crystals |
| `game/engine.py` | `Screen` (pixel + text layer), ANSI diffing, wide-character aware text, terminal I/O |
| `game/i18n.py` | English, 中文 and Русский strings, language helpers |
| `game/soundtrack.py` | original melodies and sound-effect definitions (13 tracks, 21 SFX) |
| `game/music.py` | pure-Python chiptune synth, custom local track resolution, WAV cache and audio playback |
| `game/updater.py` | self-update via git (`--check-update`, `--update`) with localized messages |
| `tools/bot.py` | heuristic bot for clearability checks and demos |
| `tools/capture.py` | render any scene to PNG (via SVG and `rsvg-convert`) |
| `tools/make_gif.py` | build `docs/demo.gif` from bot-played frames |
| `tests/test_game.py` | 95 `unittest` tests |

## Tests

```bash
python3 -m unittest discover -s tests -v
# fast run without the slow bot playthroughs and full soundtrack render:
TOUHOU_FAST_TESTS=1 python3 -m unittest discover -s tests -v
```

The suite covers the font and sprites, rendering and ANSI diffing, wide-character text, localization parity across all three languages, character and skill rules, bullet physics and patterns, collisions, grazing, bombs, skills, boss phases, saves, menu navigation, the self-updater against a temporary git remote, per-heroine boss slots, official-title aliases and custom-music override, the real process via pty in every language, bot clearability of all six stages and rendering of all 13 music tracks.

## Screenshots and demo

| | |
|---|---|
| ![Stage 1](docs/screenshots/stage1.png) | ![Stage 4](docs/screenshots/stage4.png) |
| ![Stage 5](docs/screenshots/stage5.png) | ![Stage 6](docs/screenshots/stage6.png) |
| ![Character select](docs/screenshots/char.png) | ![Ending](docs/screenshots/ending.png) |

Demo recording: [`docs/demo.gif`](docs/demo.gif). It shows the title, an intro card and the opening waves of stage 1 played by the bot as Sakuya with Time Stop.

Screenshots are generated with `python3 tools/capture.py <scene>`; building PNG, GIF and the WAV cache requires `rsvg-convert`, `ffmpeg` and `lame` (none of them are needed to play).

## License and disclaimer

Code is released under the [MIT](LICENSE) license.

This is a non-commercial fan game based on Touhou Project. All rights to the original characters and world belong to **ZUN / Team Shanghai Alice**. This project is not affiliated with or endorsed by the rights holders.

---

## Русский

**Фанатская данмаку-игра в духе Touhou Project, которая работает прямо в терминале.**

Шесть стадий, шесть боссов, три играбельные героини, четыре навыка и тысячи пуль — нарисованные полублоками `▀` в настоящем 24-битном цвете. Без движка, без картинок, без зависимостей: только Python и твой терминал.

Скриншоты и демо-запись — на странице проекта: <https://familychores.github.io/touhou-terminal/>

![Титульный экран](docs/screenshots/title.png)

### Возможности

- **Пиксель-арт из полублоков.** Каждый символ `▀` — это два пикселя: верхняя половина красится цветом текста, нижняя — цветом фона. Экран 72×80 «пикселей» складывается в 120×40 ячеек терминала; поверх работает обычный текстовый слой.
- **60 Гц физика и 30 fps рендер.** Логика идёт фиксированными шагами, вывод — только изменившимися строками через ANSI-дифф, поэтому картинка не мерцает и не грузит терминал.
- **Настоящие механики данмаку:** фокус-режим с видимым хитбоксом, graze, бомбы, сила выстрелов до 4 уровня, бонусы за Spell Cards, отдельные рекорды по стадиям.
- **Три играбельные героини:** Рейму (ровные прямые выстрелы), Мариса (тяжёлый узкий огонь) и Сакуя (быстрые широкие ножи) — у каждой свой рисунок выстрелов, бомба и характеристики.
- **Четыре сменных навыка** с перезарядкой (`C`): Самонаводящийся амулет, Мини-спарк, Остановка времени и Удар души.
- **Шесть стадий:** Ледяной туман, Радужный сад, Багровая луна, Библиотека Вуаль, Часовая башня и extra-стадия Запретная игра — у каждой свои фоны, мини-боссы, диалоги, фазы боссов и 17 Spell Cards.
- **Три языка интерфейса:** English (по умолчанию), 中文 и Русский. Меню, HUD, диалоги, данные стадий, сообщения об ошибках и этот README локализованы; названия Spell Cards везде остаются на английском.
- **Оригинальный чиптюн-саундтрек и звуки.** Все 13 музыкальных тем и 21 SFX синтезируются с нуля на чистом Python и кэшируются в WAV — никакого чужого аудио в поставке нет. Но можно положить свою локальную музыку (например, собственный файл *U.N. Owen Was Her?*) в `~/.config/touhou-terminal/music/` и заменить любую встроенную тему — см. [Своя музыка](#своя-музыка). Звук переключается клавишей `M` или ключами `--no-music` / `--no-sfx`; если подходящего аудиоплеера нет, игра идёт молча.
- **Адаптивная вёрстка:** окно не меньше 80×26, при изменении размера игра подстраивается на лету; рекомендуется 120×40 или больше.
- **Сохранение прогресса** в `~/.config/touhou-terminal/save.json` (рекорды, открытые стадии, язык, героиня, навык, звук).
- **Работает на русской раскладке:** `ЦФЫВ` двигают, `Я` — фокус, `Ч` — бомба, `З` — пауза, `Щ` — выход.

### Требования

- **Python 3.14+** (используется только стандартная библиотека).
- Настоящий терминал с **truecolor** (`COLORTERM=truecolor`): kitty, WezTerm, Alacritty, Foot, Konsole, GNOME Terminal, Windows Terminal и т. п.
- Моноширинный шрифт с полублоками `▀`, кириллицей и иероглифами CJK (для 中文).
- Окно не меньше **80×26** символов; лучший опыт — **120×40**.
- Необязательно, для звука: один из `ffplay`, `paplay`, `pw-play` и `ffmpeg` для генерации WAV-кэша.

### Запуск

```bash
git clone https://github.com/familychores/touhou-terminal.git
cd touhou-terminal
python3 touhou.py
```

Ключи командной строки:

| Ключ | Действие |
|---|---|
| `--lang {en,zh,ru}` | язык интерфейса: английский (по умолчанию), 中文, русский |
| `--character {reimu,marisa,sakuya}` | играбельная героиня |
| `--skill {orb,spark,timestop,slash}` | выбранный навык |
| `--stage N` | сразу начать со стадии 1–6 (минуя меню) |
| `--no-music` | выключить музыку |
| `--no-sfx` | выключить звуковые эффекты |
| `--music-dir PATH` | папка с твоими музыкальными файлами (по умолчанию `~/.config/touhou-terminal/music`) |
| `--reset-save` | сбросить рекорды, прогресс и настройки |
| `--save-file PATH` | использовать другой файл сохранения |
| `--seed N` | фиксированный seed случайности |
| `--version` | показать версию |
| `--check-update` | проверить на GitHub, есть ли новая версия, и выйти |
| `--update` | обновить игру до последней версии и выйти |
| `-h`, `--help` | справка |

Если stdin/stdout — не терминал, игра завершится с понятным сообщением и кодом 2.

### Обновление

```bash
python3 touhou.py --check-update   # есть ли новая версия?
python3 touhou.py --update         # обновиться до последней версии
python3 touhou.py                  # запустить обновлённую игру
```

`--update` выполняет `git fetch` + `git merge --ff-only` для твоего клона и никогда не затирает локальные правки: если в отслеживаемых файлах есть незакоммиченные изменения, команда остановится и попросит закоммитить или спрятать их. Копии, скачанные ZIP-архивом (без `.git`), обновиться сами не могут — команда выведет строку `git clone` для свежего клона. Запускай `--update` каждый раз, когда выходит новая версия.

### Своя музыка

В репозитории лежит только оригинальный чиптюн — ни саундтрек ZUN, ни фанатские ремиксы в поставку не входят. Но свою музыку можно подключить самому: положи легально имеющиеся у тебя аудиофайлы в `~/.config/touhou-terminal/music/` (или в папку из `--music-dir PATH`, или в `$TOUHOU_MUSIC_DIR`). Форматы: `.mp3`, `.flac`, `.ogg`, `.opus`, `.wav`, `.m4a`, `.aac`.

Назови файл по треку, стадии или героине, которую он заменяет — регистр, пробелы, знаки препинания и ведущие номера вроде `02. ` не важны:

```text
~/.config/touhou-terminal/music/
├── 02. Beloved Tomboyish Girl.mp3              # Чирно — стадия 1 и бой с ней
├── 04. Shanghai Teahouse ~ Chinese Tea.flac    # Мэйлин — стадия 2 и бой с ней
├── 06. Septette for the Dead Princess.ogg      # Ремилия — стадия 3 и бой с ней
├── 08. Locked Girl ~ The Girl's Secret Room.mp3  # Патчули — стадия 4 и бой с ней
├── 10. Lunar Clock ~ Luna Dial.mp3             # Сакуя — стадия 5 и бой с ней
├── U.N. Owen Was Her?.ogg                      # Фландре — стадия 6 и финальный босс
├── stage1.mp3 ... stage6.mp3                   # темы стадий
├── title.flac                                  # титульный экран / меню
└── ending.mp3                                  # финал / титры
```

**У каждой героини свой слот босса.** Если пользовательский файл не найден, слот берёт встроенную синтезированную тему босса:

| Героиня | Стадия | Слот | Подходящие имена файлов (без учёта регистра и знаков) |
|---|---|---|---|
| Чирно | 1 | `cirno` (встроенная `boss1`) | `cirno`, `beloved_tomboyish_girl`, `otenba`, `おてんば恋娘` |
| Мэйлин | 2 | `meiling` (встроенная `boss1`) | `meiling`, `chinese_tea`, `shanghai_teahouse`, `上海紅茶館` |
| Ремилия | 3 | `remilia` (встроенная `boss2`) | `remilia`, `septette`, `septette_for_the_dead_princess`, `亡き王女の為のセプテット` |
| Патчули | 4 | `patchouli` (встроенная `boss2`) | `patchouli`, `locked_girl`, `locked_girl_the_girls_secret_room`, `ラクトガール` |
| Сакуя | 5 | `sakuya` (встроенная `boss3`) | `sakuya`, `lunar_clock`, `luna_dial`, `flowering_night`, `月時計` |
| Фландре | 6 | `final` | `flandre`, `un_owen`, `un_owen_was_her`, `owen` |

Файл темы стадии можно назвать и именем её героини (`cirno.mp3` звучит всю стадию 1 вместе с боссом, `remilia.mp3` — всю стадию 3 и т. д.). Слоты стадий, титула и финала также понимают официальные названия тем из Touhou 6:

| Слот | Официальные названия-алиасы |
|---|---|
| `title` | `a_dream_more_scarlet_than_red`, `赤より紅い夢` |
| `stage1` | `a_soul_as_red_as_a_ground_cherry`, `hoozuki`, `ほおずきみたいに紅い魂` |
| `stage2` | `lunate_elf`, `ルーネイトエルフ` |
| `stage3` | `shanghai_alice_of_meiji_17`, `明治十七年の上海アリス` |
| `stage4` | `voile_the_magic_library`, `ヴワル魔法図書館` |
| `stage5` | `maid_and_the_pocketwatch_of_blood`, `メイドと血の懐中時計` |
| `stage6` | `the_centennial_festival_for_magical_girls`, `魔法少女達の百年祭` |
| `final` | `un_owen_was_her`, `U.N.オーエンは彼女なのか` |
| `ending` | `eternity_more_transient_than_scarlet`, `crimson_belvedere`, `紅より儚い永遠`, `紅楼` |

Полезно помнить: файл, названный точно по слоту (например, `stage6.mp3` или `remilia.mp3`), важнее совпадения по алиасу; среди алиасов `.mp3`/`.flac`/`.ogg` предпочтительнее `.wav`; свой файл всегда заменяет встроенную тему слота, а удаление файла возвращает чиптюн. Общие ключи `boss1`, `boss2`, `boss3` по-прежнему работают как запасные для обеих героинь своей группы. Для воспроизведения нужен один из `ffplay`, `pw-play` или `paplay`.

### Управление

| Клавиши | Действие |
|---|---|
| `←` `↑` `↓` `→` / `W` `A` `S` `D` | движение (удерживай для плавного полёта) |
| `Z` или `Пробел` | переключить фокус: медленнее, зато виден хитбокс |
| `X` | бомба: очищает экран от пуль, бьёт врагов, даёт неуязвимость |
| `C` | применить навык (перезаряжается сам по таймеру) |
| `P` / `Esc` | пауза (в игре `Esc` открывает меню паузы) |
| `Enter` / `Z` / `Пробел` | подтвердить, пропустить диалог или заставку |
| `W` `S` / стрелки | навигация по меню |
| `A` `D` | переключение колонки в выборе героини |
| `1`–`6` | быстрый выбор стадии в экране выбора уровня |
| `L` (титульный экран) | переключить язык: English → 中文 → Русский |
| `M` | включить/выключить весь звук |
| `Ctrl+C` | выход из игры в любой момент |

На русской раскладке: `Ц` `Ф` `Ы` `В` — стрелки, `Я` — `Z`, `Ч` — `X`, `З` — `P`, `Щ` — `Q`.

### Героини и навыки

Героиня и навык выбираются на экране выбора персонажа (или ключами `--character` и `--skill`, минуя меню). Стрельба идёт сама: героиня задаёт форму выстрелов, скорострельность, урон, а также силу и длительность бомбы. Навык — активная способность с собственной перезарядкой.

| Героиня | Стрельба | Бомба |
|---|---|---|
| **Рейму Хакурей** | Ровные прямые выстрелы, на максимуме — 4 полосы | Fantasy Seal |
| **Мариса Кирисаме** | Медленнее, но тяжелее и уже | Master Spark |
| **Сакуя Идзаёй** | Быстрые ножи, самый широкий разброс | Sakuya's World |

| Навык | Перезарядка | Эффект |
|---|---|---|
| **Самонаводящийся амулет** (`orb`) | 9 с | Шесть самонаводящихся амулетов в ближайшего врага |
| **Мини-спарк** (`spark`) | 12 с | Прошивающий лазер вперёд |
| **Остановка времени** (`timestop`) | 16 с | Замедляет врагов и пули на 2,5 с |
| **Удар души** (`slash`) | 10 с | Стирает пули рядом и режет врагов вокруг |

### Стадии

| # | Стадия | Босс | Spell Cards |
|---|---|---|---|
| 1 | **Ледяной туман** — замёрзшее озеро под зимней луной | Чирно, Ледяная фея | Ice Sign «Icicle Fall» · Freeze Sign «Perfect Freeze» |
| 2 | **Радужный сад** — радужные ворота на краю тумана | Хон Мэйлин, Хранительница ворот | Rainbow Sign «Rainbow Wind Chime» · Colorful Sign «Colorful Light Wind Chime» |
| 3 | **Багровая луна** — алая луна встаёт над особняком | Ремилия Скарлет, Алая луна | Scarlet Sign «Scarlet Shoot» · Curse «Vlad Tepes' Curse» · Divine Spear «Spear of the Non-Existent God» |
| 4 | **Библиотека Вуаль** — библиотека, где каждая книга — заклинание | Пачули Нолидж, Великая неподвижная библиотека | Fire Sign «Agni Shine» · Sun Sign «Royal Flare» · Five Elements «Philosopher's Stone» |
| 5 | **Часовая башня** — полночь в башне остановленного времени | Сакуя Идзаёй, Идеальная и элегантная служанка | Illusion Sign «Jack the Ripper» · Time Sign «Sakuya's World» · Silver Sign «Silver Bound» |
| 6 | **Запретная игра** — за дверью особняка начинается последняя игра | Фландре Скарлет, Дьявольская волна | Taboo «Four of a Kind» · Taboo «Kagome, Kagome» · Taboo «Maze of Love» · QED «477» |

Каждая стадия начинается с потоков, проходов и зависающих фей, мини-босса и рывка перед боссом, а затем идёт диалог. Бой с боссом — цепочка фаз: обычная атака, потом Spell Cards. Шестая стадия — extra и самая сложная; она открыта сразу вместе с остальными, чтобы любую стадию можно было тренировать с самого начала.

### Советы

- **Стрельба идёт сама.** Сосредоточься на пулях: при зажатом фокусе (`Z`) хитбокс крошечный, а движение точное.
- **Graze.** Пролетая вплотную к пуле, получаешь очки и счётчик graze — но не жизни. Не увлекайся.
- **Spell Cards.** Пройди фазу босса, не получив урона и не потратив бомбу, — получишь крупный бонус и звёздочку в итогах. За истёкшее время бонус не дают.
- **Бомба — это не только спасение.** `X` очищает экран от пуль, бьёт босса и даёт короткую неуязвимость; в плотный момент бомба дешевле жизни.
- **Красные P** повышают силу выстрелов (до 4 уровня), **синие предметы** дают только очки.
- **Не забывай про навык.** У каждой героини один из четырёх навыков с короткой перезарядкой: амулет — для стабильного урона, спарк — по боссам, остановка времени и удар души — чтобы вырваться из плотного узора.

### Как это устроено

| Файл | Назначение |
|---|---|
| `touhou.py` | точка входа |
| `game/app.py` | сцены и меню: титул, «Как играть», выбор стадии, выбор героини, заставка, игра, пауза, итоги, game over, концовка; CLI и сохранения |
| `game/play.py` | игровая сессия: игрок, выстрелы, враги, фазы боссов, graze, столкновения, бомбы, навыки, HUD |
| `game/chars.py` | играбельные героини, выстрелы, бомбы и навыки |
| `game/stages.py` | шесть стадий: волны, диалоги, боссы, мини-боссы, Spell Cards |
| `game/patterns.py` | пули и паттерны: кольца, веера, прицельные залпы, палитры, радужный цикл |
| `game/core.py` | цвета, пиксельный шрифт 5×7, спрайты персонажей и иконки |
| `game/background.py` | процедурные фоны: небо, луна, туман, сад, библиотека, часовая башня, кристаллы |
| `game/engine.py` | `Screen` (пиксельный и текстовый слой), ANSI-дифф, текст с широкими символами, ввод-вывод терминала |
| `game/i18n.py` | строки на английском, 中文 и русском, языковые помощники |
| `game/soundtrack.py` | оригинальные мелодии и определения звуков (13 треков, 21 SFX) |
| `game/music.py` | чиптюн-синтезатор на чистом Python, подхват своей музыки, WAV-кэш и воспроизведение |
| `game/updater.py` | самообновление через git (`--check-update`, `--update`) с локализованными сообщениями |
| `tools/bot.py` | эвристический бот для проверки проходимости и демо |
| `tools/capture.py` | снимок любой сцены в PNG (через SVG и `rsvg-convert`) |
| `tools/make_gif.py` | сборка `docs/demo.gif` из кадров, сыгранных ботом |
| `tests/test_game.py` | 95 тестов на `unittest` |

### Тесты

```bash
python3 -m unittest discover -s tests -v
# быстрый прогон без медленных прохождений ботом и полного рендера саундтрека:
TOUHOU_FAST_TESTS=1 python3 -m unittest discover -s tests -v
```

Тесты покрывают шрифт и спрайты, рендер и ANSI-дифф, широкие символы, совпадение всех строк локализации, правила героинь и навыков, физику пуль и паттерны, столкновения, graze, бомбы, навыки, фазы боссов, сохранения, навигацию по меню, самообновление на временном git-репозитории, слоты боссов для каждой героини, алиасы официальных названий и подмену своей музыки, запуск настоящего процесса через pty на всех трёх языках, прохождение всех шести стадий ботом и рендер всех 13 музыкальных треков.

### Скриншоты и демо

| | |
|---|---|
| ![Стадия 1](docs/screenshots/stage1.png) | ![Стадия 4](docs/screenshots/stage4.png) |
| ![Стадия 5](docs/screenshots/stage5.png) | ![Стадия 6](docs/screenshots/stage6.png) |
| ![Выбор героини](docs/screenshots/char.png) | ![Концовка](docs/screenshots/ending.png) |

Демо-запись: [`docs/demo.gif`](docs/demo.gif). В ней титульный экран, заставка и первые волны стадии 1 в исполнении бота (Сакуя с Остановкой времени).

Скриншоты сделаны командой `python3 tools/capture.py <сцена>`; для генерации PNG, GIF и WAV-кэша нужны `rsvg-convert`, `ffmpeg` и `lame` (для самой игры они не нужны).

### Лицензия и дисклеймер

Код распространяется по лицензии [MIT](LICENSE).

Это некоммерческая фанатская игра по мотивам Touhou Project. Все права на оригинальные персонажи и мир принадлежат **ZUN / Team Shanghai Alice**. Проект не связан с правообладателями и не одобрен ими.

---

## 中文

**一款在终端里直接运行的东方 Project 风格弹幕游戏。**

六个关卡、六位 Boss、三位可操作少女、四种技能和成千上万发子弹——全部用 `▀` 半格字符在真 24 位色彩下绘制。无需游戏引擎、图片素材或第三方依赖：只需要 Python 和你的终端。

截图与演示动画见项目主页：<https://familychores.github.io/touhou-terminal/>

![标题画面](docs/screenshots/title.png)

### 特性

- **半格像素画。** 每个 `▀` 单元格对应两个像素：上半部分取文字颜色，下半部分取背景颜色。72×80 的像素画布正好铺满 120×40 的终端，上面再叠加普通文本层。
- **60 Hz 物理、30 fps 渲染。** 逻辑以固定步长推进，画面只输出发生变化的行（ANSI 差分），因此不会闪烁，也不会拖慢终端。
- **完整的弹幕机制：** 带可见判定点的低速模式、擦弹、炸弹、最多 4 级的火力、Spell Card 奖励以及各关卡单独的最高分。
- **三位可操作角色：** 灵梦（均衡的直线射击）、魔理沙（高伤害、窄范围火力）、咲夜（高速、大范围飞刀），各自拥有不同的射击方式、炸弹与属性。
- **四种可装备技能（按 `C` 发动，自动冷却）：** 追踪御札、迷你火花、时间停止、灵魂斩击。
- **六个关卡：** 冰雾湖畔、彩虹庭园、绯红之月、芙兰图书馆、钟楼以及额外关卡禁忌游戏，每关都有原创背景、中 Boss、对话、Boss 阶段和共 17 张 Spell Card。
- **三种界面语言：** English（默认）、中文和 Русский。菜单、HUD、对话、关卡文本、错误提示和本 README 均已本地化；Spell Card 名称在所有语言中保留英文。
- **原创芯片音乐与音效。** 13 首乐曲和 21 个音效全部用纯 Python 从零合成并缓存为 WAV，不附带任何受版权保护的音频。你也可以把自己的音乐文件（例如你自己拥有的 *U.N. Owen Was Her?*）放进 `~/.config/touhou-terminal/music/` 来替换任意内置曲目——见[自定义音乐](#自定义音乐)。游戏中按 `M` 可开关全部声音，也可用 `--no-music` / `--no-sfx` 分别关闭；没有可用的播放器时游戏会静音运行。
- **自适应布局：** 最小支持 80×26 的窗口，并能在运行中自动适应尺寸变化；推荐 120×40 或更大。
- **进度自动保存** 到 `~/.config/touhou-terminal/save.json`（最高分、已解锁关卡、语言、角色、技能、声音设置）。
- **支持俄语键盘布局：** `ЦФЫВ` 移动，`Я` 低速，`Ч` 炸弹，`З` 暂停，`Щ` 退出。

### 环境要求

- **Python 3.14+**（仅使用标准库）。
- 支持 **truecolor** 的终端（`COLORTERM=truecolor`）：kitty、WezTerm、Alacritty、Foot、Konsole、GNOME Terminal、Windows Terminal 等。
- 包含半格字符 `▀`、西里尔字母和中日韩字形的等宽字体。
- 终端窗口至少 **80×26** 个字符；**120×40** 体验最佳。
- 可选（用于声音）：`ffplay`、`paplay`、`pw-play` 三者之一，以及用于生成 WAV 缓存的 `ffmpeg`。

### 运行

```bash
git clone https://github.com/familychores/touhou-terminal.git
cd touhou-terminal
python3 touhou.py
```

命令行选项：

| 选项 | 作用 |
|---|---|
| `--lang {en,zh,ru}` | 界面语言：英文（默认）、中文、俄文 |
| `--character {reimu,marisa,sakuya}` | 可操作角色 |
| `--skill {orb,spark,timestop,slash}` | 装备的技能 |
| `--stage N` | 直接从第 1–6 关开始（跳过菜单） |
| `--no-music` | 关闭音乐 |
| `--no-sfx` | 关闭音效 |
| `--music-dir PATH` | 存放自定义音乐文件的文件夹（默认 `~/.config/touhou-terminal/music`） |
| `--reset-save` | 重置最高分、进度与设置 |
| `--save-file PATH` | 使用其他存档文件 |
| `--seed N` | 固定随机种子 |
| `--version` | 显示版本号 |
| `--check-update` | 检查 GitHub 上是否有新版本并退出 |
| `--update` | 将游戏更新到最新版本并退出 |
| `-h`, `--help` | 显示帮助 |

如果 stdin/stdout 不是终端，游戏会给出明确提示并以退出码 2 结束。

### 更新

```bash
python3 touhou.py --check-update   # 是否有新版本？
python3 touhou.py --update         # 快进更新到最新版本
python3 touhou.py                  # 启动更新后的游戏
```

`--update` 会对你的克隆执行 `git fetch` + `git merge --ff-only`，因此绝不会覆盖本地修改：如果已跟踪的文件有未提交的更改，命令会停下并提示你先提交或暂存。通过 ZIP 下载的副本（没有 `.git`）无法自动更新——命令会打印 `git clone` 以便重新克隆。每次发布新版本后重新运行 `--update` 即可。

### 自定义音乐

仓库只附带原创芯片音乐，不包含任何 ZUN 原曲或同人混音。但你可以在游戏里播放**你自己的**音乐：把合法持有的音频文件放进 `~/.config/touhou-terminal/music/`（或用 `--music-dir PATH`、环境变量 `$TOUHOU_MUSIC_DIR` 指定其他文件夹）。支持 `.mp3`、`.flac`、`.ogg`、`.opus`、`.wav`、`.m4a`、`.aac`。

文件按要替换的曲目、关卡或角色命名即可——匹配时忽略大小写、空格、标点以及 `02. ` 这样的开头编号：

```text
~/.config/touhou-terminal/music/
├── 02. Beloved Tomboyish Girl.mp3              # 琪露诺 — 第 1 关及其 Boss 战
├── 04. Shanghai Teahouse ~ Chinese Tea.flac    # 红美铃 — 第 2 关及其 Boss 战
├── 06. Septette for the Dead Princess.ogg      # 蕾米莉亚 — 第 3 关及其 Boss 战
├── 08. Locked Girl ~ The Girl's Secret Room.mp3  # 帕秋莉 — 第 4 关及其 Boss 战
├── 10. Lunar Clock ~ Luna Dial.mp3             # 咲夜 — 第 5 关及其 Boss 战
├── U.N. Owen Was Her?.ogg                      # 芙兰朵露 — 第 6 关与最终 Boss
├── stage1.mp3 ... stage6.mp3                   # 各关卡主题曲
├── title.flac                                  # 标题画面 / 菜单
└── ending.mp3                                  # 结局 / 制作人员名单
```

**每位角色都有自己的 Boss 曲目槽位。** 如果没有匹配的自定义文件，槽位会回退到内置合成的 Boss 主题曲：

| 角色 | 关卡 | Boss 槽位 | 可用的文件名（忽略大小写和标点） |
|---|---|---|---|
| 琪露诺 | 1 | `cirno`（内置 `boss1`） | `cirno`、`beloved_tomboyish_girl`、`otenba`、`おてんば恋娘` |
| 红美铃 | 2 | `meiling`（内置 `boss1`） | `meiling`、`chinese_tea`、`shanghai_teahouse`、`上海紅茶館` |
| 蕾米莉亚 | 3 | `remilia`（内置 `boss2`） | `remilia`、`septette`、`septette_for_the_dead_princess`、`亡き王女の為のセプテット` |
| 帕秋莉 | 4 | `patchouli`（内置 `boss2`） | `patchouli`、`locked_girl`、`locked_girl_the_girls_secret_room`、`ラクトガール` |
| 咲夜 | 5 | `sakuya`（内置 `boss3`） | `sakuya`、`lunar_clock`、`luna_dial`、`flowering_night`、`月時計` |
| 芙兰朵露 | 6 | `final` | `flandre`、`un_owen`、`un_owen_was_her`、`owen` |

关卡主题曲也可以直接用该关角色命名（`cirno.mp3` 会贯穿第 1 关及 Boss 战，`remilia.mp3` 贯穿第 3 关，以此类推）。关卡、标题和结局槽位同样识别东方第 6 作的官方曲名：

| 槽位 | 官方曲名别名 |
|---|---|
| `title` | `a_dream_more_scarlet_than_red`、`赤より紅い夢` |
| `stage1` | `a_soul_as_red_as_a_ground_cherry`、`hoozuki`、`ほおずきみたいに紅い魂` |
| `stage2` | `lunate_elf`、`ルーネイトエルフ` |
| `stage3` | `shanghai_alice_of_meiji_17`、`明治十七年の上海アリス` |
| `stage4` | `voile_the_magic_library`、`ヴワル魔法図書館` |
| `stage5` | `maid_and_the_pocketwatch_of_blood`、`メイドと血の懐中時計` |
| `stage6` | `the_centennial_festival_for_magical_girls`、`魔法少女達の百年祭` |
| `final` | `un_owen_was_her`、`U.N.オーエンは彼女なのか` |
| `ending` | `eternity_more_transient_than_scarlet`、`crimson_belvedere`、`紅より儚い永遠`、`紅楼` |

小提示：精确按槽位命名的文件（如 `stage6.mp3`、`remilia.mp3`）优先于别名匹配；别名之间优先 `.mp3`/`.flac`/`.ogg` 而非 `.wav`；自定义文件总会替换该槽位的内置曲目，删除文件即可恢复原创芯片音乐。通用键 `boss1`、`boss2`、`boss3` 仍可作为对应组内两位角色的后备。播放需要 `ffplay`、`pw-play` 或 `paplay` 之一。

### 操作

| 按键 | 作用 |
|---|---|
| 方向键 / `W` `A` `S` `D` | 移动（按住可持续飞行） |
| `Z` 或 `空格` | 切换低速模式：移动变慢，但能看到判定点 |
| `X` | 炸弹：清除子弹、伤害敌人并短暂无敌 |
| `C` | 发动已装备的技能（有独立冷却） |
| `P` / `Esc` | 暂停菜单 |
| `Enter` / `Z` / `空格` | 确认、跳过对话或关卡开场画面 |
| `W` `S` / 方向键 | 菜单导航 |
| `A` `D` | 在角色选择界面切换栏目 |
| `1`–`6` | 在选关界面快速选择关卡 |
| `L`（标题画面） | 切换界面语言：English → 中文 → Русский |
| `M` | 开关全部声音 |
| `Ctrl+C` | 随时退出游戏 |

在俄语键盘布局下，`Ц` `Ф` `Ы` `В` 对应方向键，`Я` 为 `Z`，`Ч` 为 `X`，`З` 为 `P`，`Щ` 为 `Q`。

### 角色与技能

角色与技能在角色选择界面决定（也可用 `--character` 和 `--skill` 跳过菜单）。射击会自动进行：角色决定弹型、射速、伤害，以及炸弹的威力与持续时间。技能则是带独立冷却的主动能力。

| 角色 | 射击风格 | 炸弹 |
|---|---|---|
| **博丽灵梦** | 均衡的直线射击，满火力时四路展开 | Fantasy Seal |
| **雾雨魔理沙** | 射速较慢但单发更重、范围较窄 | Master Spark |
| **十六夜咲夜** | 高速飞刀，扩散范围最广 | Sakuya's World |

| 技能 | 冷却 | 效果 |
|---|---|---|
| **追踪御札**（`orb`） | 9 秒 | 向最近的敌人发射六枚追踪御札 |
| **迷你火花**（`spark`） | 12 秒 | 向前发射贯穿激光 |
| **时间停止**（`timestop`） | 16 秒 | 令敌人与子弹减速 2.5 秒 |
| **灵魂斩击**（`slash`） | 10 秒 | 清除身边的子弹并斩击周围敌人 |

### 关卡

| # | 关卡 | Boss | Spell Card |
|---|---|---|---|
| 1 | **冰雾湖畔**——冬日月光下冰封的湖面 | 琪露诺，冰之妖精 | Ice Sign «Icicle Fall» · Freeze Sign «Perfect Freeze» |
| 2 | **彩虹庭园**——雾霭尽头的彩虹大门 | 红美铃，红魔馆门卫 | Rainbow Sign «Rainbow Wind Chime» · Colorful Sign «Colorful Light Wind Chime» |
| 3 | **绯红之月**——红月升起于洋馆之上 | 蕾米莉亚·斯卡雷特，绯红恶魔 | Scarlet Sign «Scarlet Shoot» · Curse «Vlad Tepes' Curse» · Divine Spear «Spear of the Non-Existent God» |
| 4 | **芙兰图书馆**——每本书都是咒语的图书馆 | 帕秋莉·诺蕾姬，不动的大图书馆 | Fire Sign «Agni Shine» · Sun Sign «Royal Flare» · Five Elements «Philosopher's Stone» |
| 5 | **钟楼**——时间停止之塔的午夜 | 十六夜咲夜，完美而潇洒的女仆 | Illusion Sign «Jack the Ripper» · Time Sign «Sakuya's World» · Silver Sign «Silver Bound» |
| 6 | **禁忌游戏**——洋馆门后，最后的游戏开始 | 芙兰朵露·斯卡雷特，恶魔之妹 | Taboo «Four of a Kind» · Taboo «Kagome, Kagome» · Taboo «Maze of Love» · QED «477» |

每一关都从成群的妖精开始：先是直冲、再是横扫与悬停的编队，随后出现中 Boss 和 Boss 前的冲刺波次，最后进入 Boss 对话。Boss 战由一连串阶段组成：先是一段普通攻击，然后是各张 Spell Card。第六关是额外的 Extra 关卡，难度最高；它与其他关卡一开始就全部开放，方便随时练习任意一关。

### 攻略提示

- **射击自动进行。** 把注意力放在子弹上：按住低速（`Z`）时判定点极小，移动也更精确。
- **擦弹。** 贴着子弹飞过能获得分数并提高擦弹数，且不会损失生命——但别贪心。
- **Spell Card。** 在阶段中不受伤害、不使用炸弹通关即可取得，获得高额奖励和结算界面上的星星；超时则没有奖励。
- **炸弹用来保命。** `X` 会清除子弹、伤害 Boss 并给予短暂无敌；在危急时刻，炸弹比一条命划算。
- **红色 P** 提升火力（最高 4 级），**蓝色道具** 只给分数。
- **别忘了技能。** 每位少女都带四种技能之一且冷却很短：追踪御札提供稳定输出，迷你火花对付 Boss，时间停止和灵魂斩击则用来从密集弹幕中脱身。

### 实现说明

| 文件 | 作用 |
|---|---|
| `touhou.py` | 程序入口 |
| `game/app.py` | 场景与菜单：标题、玩法说明、选关、选角色、开场、游戏、暂停、结算、Game Over、结局；命令行与存档处理 |
| `game/play.py` | 游戏会话：玩家、射击、敌人、Boss 阶段、擦弹、碰撞、炸弹、技能、HUD |
| `game/chars.py` | 可操作角色、射击、炸弹与技能 |
| `game/stages.py` | 六个关卡：波次、对话、Boss、中 Boss、Spell Card |
| `game/patterns.py` | 子弹与弹幕：环形、扇形、瞄准齐射、配色、彩虹循环 |
| `game/core.py` | 颜色、5×7 像素字体、角色像素图与图标 |
| `game/background.py` | 程序化背景：天空、月亮、雾气、庭园、图书馆、钟楼、水晶 |
| `game/engine.py` | `Screen`（像素层 + 文本层）、ANSI 差分、宽字符文本、终端输入输出 |
| `game/i18n.py` | 英文、中文与俄文字符串及语言辅助函数 |
| `game/soundtrack.py` | 原创旋律与音效定义（13 首乐曲、21 个音效） |
| `game/music.py` | 纯 Python 芯片音乐合成器、自定义音乐匹配、WAV 缓存与音频播放 |
| `game/updater.py` | 通过 git 自动更新（`--check-update`、`--update`），提示信息已本地化 |
| `tools/bot.py` | 用于可通关性检查与演示的启发式机器人 |
| `tools/capture.py` | 将任意场景渲染为 PNG（通过 SVG 与 `rsvg-convert`） |
| `tools/make_gif.py` | 将机器人游玩画面合成为 `docs/demo.gif` |
| `tests/test_game.py` | 95 个 `unittest` 测试 |

### 测试

```bash
python3 -m unittest discover -s tests -v
# 快速运行：跳过高耗时的机器人通关与完整配乐渲染
TOUHOU_FAST_TESTS=1 python3 -m unittest discover -s tests -v
```

测试覆盖字体与像素图、渲染与 ANSI 差分、宽字符文本、三种语言字符串的一致性、角色与技能规则、子弹物理与弹幕、碰撞、擦弹、炸弹、技能、Boss 阶段、存档、菜单导航、在临时 git 仓库上测试自动更新、每位角色的 Boss 曲目槽位、官方曲名别名与自定义音乐替换、三种语言下通过 pty 启动真实进程、机器人通关全部六个关卡，以及全部 13 首乐曲的渲染。

### 截图与演示

| | |
|---|---|
| ![第 1 关](docs/screenshots/stage1.png) | ![第 4 关](docs/screenshots/stage4.png) |
| ![第 5 关](docs/screenshots/stage5.png) | ![第 6 关](docs/screenshots/stage6.png) |
| ![角色选择](docs/screenshots/char.png) | ![结局](docs/screenshots/ending.png) |

演示动画：[`docs/demo.gif`](docs/demo.gif)。其中包含标题画面、开场画面，以及机器人操作咲夜（携带时间停止）游玩第 1 关开头波次的画面。

截图通过 `python3 tools/capture.py <场景>` 生成；生成 PNG、GIF 与 WAV 缓存需要 `rsvg-convert`、`ffmpeg` 和 `lame`（游戏本身不需要它们）。

### 许可与声明

代码以 [MIT](LICENSE) 许可发布。

本项目是基于东方 Project 的非商业同人游戏。原作角色与世界观的一切权利归 **ZUN / 上海爱丽丝幻乐团** 所有。本项目与权利方无关，也未获其认可。
