# ProPresenter 7 Bilingual Song Builder — two languages on every slide

Build **bilingual worship song files for ProPresenter 7** (Ukrainian + English on every slide)
from plain lyrics — with [Claude Code](https://claude.com/claude-code) or straight from Python.
A free tool for church media teams: paste lyrics and translation, get a ready `.pro` song
with dual-language slides, groups and layouts. No manual copy-paste of every line.

[🇺🇦 Українською](#українською) · [🇷🇺 По-русски](#по-русски) · [🇳🇱 Nederlands](#nederlands) · [FAQ](#faq)

![layout](docs/layout.svg)

## What it does

You give the lyrics, you get a ready `.pro` file in your ProPresenter library:

- every slide has the **Ukrainian** text (big, on a black bar) and the **English** text
  (smaller, below);
- one bar height for the whole song, so it never jumps between slides: if any slide has
  **2 lines**, every slide gets the tall bar (layout **X2**); if all slides are **1 line**,
  all get the short bar (layout **X1**) — chosen automatically;
- sections become ProPresenter groups (`Verse 1`, `Chorus`, `Bridge`, …) with consistent colors;
- a second style, **big** (`--style big`): big words with no bar, no outline and no text
  background, saved as a separate song `<title>_x2 no bg`; lines too wide for the screen are flagged;
- an **artifact check** blocks the build and the import if the text has broken characters
  (`â€“` instead of `–`), invisible symbols, markup leftovers or mixed Latin/Cyrillic letters;
- slide previews and live output work right away.

There's no official way to generate ProPresenter 7 files. This project works on the real
binary format: it copies a known-good slide byte-for-byte and changes only the text, IDs
and position, so nothing ProPresenter needs gets lost.

## Requirements

- macOS with **ProPresenter 7**
- **Python 3** (comes with macOS developer tools). Building needs no extra packages; the
  import/compare scripts install their own (`loro`, `pyobjc`) into a private `.venv` on first run
- optional: **Claude Code**, to just say "add this song" in chat
- the look uses the font **Stolzl Medium**; without it ProPresenter substitutes another font

## New in ProPresenter (tested on 22.0.1): songs live in a database

Newer ProPresenter versions moved every presentation into an internal database
(`Workspaces/<id>/DocumentStore/workspace-v1.sqlite3`). The library folder is **no longer read**:
copying a `.pro` file there does nothing, and edits made in ProPresenter never reach the files
on disk. The only way in is **File → Import**. The skill now handles this end to end:

1. **Build**: lyrics → JSON spec → `.pro` file (`build_song.py`, unchanged).
2. **Compare**: `library_song.py` reads the song as ProPresenter has it *right now* straight from
   its database (read-only) and diffs it against the spec: groups, order, every UA/EN line.
3. **Import / replace**: `import_song.py` drives ProPresenter's UI (File → Import → File…, picks
   the library, confirms) and checks the database after every step. With `--replace` it swaps
   an outdated song: ProPresenter imports a same-name song as `<name>-1`, so the script deletes the
   old one (only if the confirmation names exactly that song) and renames the new one back.

**The rule: content wins, not the name.** A song with the same name already in ProPresenter
proves nothing. It may be an older version that's missing a bridge. Whenever you give lyrics,
Claude compares the content and replaces the song if anything differs, then compares again
until it says `SAME as spec`.

Needs: **Accessibility** permission for the app Claude runs in (System Settings → Privacy &
Security → Accessibility). The script uses the Russian ProPresenter interface labels; for
another language, edit the `UI` dict at the top of `import_song.py`. The scripts never write
to the database.

## Option A — use it as a Claude Code skill

1. Copy `skill/new-x2-song/` into your ProPresenter library folder as
   `.claude/skills/new-x2-song/`:

   ```
   ~/Library/Application Support/RenewedVision/ProPresenter/Workspaces/<workspace id>/Libraries/<your library>/.claude/skills/new-x2-song/
   ```

   (Finder hides `.claude`: press **Cmd + Shift + .** to show hidden folders.)
2. Open Claude Code in that library folder.
3. Ask: *"Add a new song: …"* and paste the lyrics, or run `/new-x2-song`.

Claude splits the lyrics into slides, builds the file, checks it, compares it with what
ProPresenter already has, and imports or replaces the song in ProPresenter for you.
Or give it lyrics files (e.g. `.docx`) and say *"these are today's songs"*.

## Option B — plain Python

Write the song as JSON (see [`examples/example_song.json`](examples/example_song.json)):

```json
{
  "title": "Example Song",
  "groups": [
    {"name": "Verse 1", "slides": [
      {"ua": ["Перший рядок", "Другий рядок"], "en": ["First line", "Second line"]}
    ]},
    {"name": "Chorus", "slides": [
      {"ua": ["Один рядок"], "en": ["A single line"]}
    ]}
  ]
}
```

```bash
python3 skill/new-x2-song/scripts/build_song.py examples/example_song.json "Example Song_x2.pro"
python3 skill/new-x2-song/scripts/inspect_song.py "Example Song_x2.pro"
# big words, no bar:
python3 skill/new-x2-song/scripts/build_song.py --style big examples/example_song.json "Example Song_x2 no bg.pro"
```

To look for broken characters in songs already in ProPresenter (read-only, skill placed inside your
library folder): `python3 skill/new-x2-song/scripts/check_artifacts.py --library`.

Then in ProPresenter: **File → Import → File…**, choose the `.pro`, pick your library. Or run
`python3 skill/new-x2-song/scripts/import_song.py "Example Song_x2.pro"` with the skill placed
inside your library folder (see Option A), so it knows which library to use.

## Use your own design

`skill/new-x2-song/templates/` holds two one-slide placeholder songs that define the look
(fonts, colors, positions). Replace them with one-slide songs made in your own ProPresenter
using the same three layers — English text, Ukrainian text, background bar — and new songs
will follow your design. Other language pairs work the same way: the "UA" layer is just
the primary language.

## How it works

See the "How the file works" section of [`SKILL.md`](skill/new-x2-song/SKILL.md) for the
protobuf field map. Two pitfalls we hit, so you don't have to:

- each slide needs its **own base-slide ID**, otherwise ProPresenter shows the same
  preview thumbnail for every slide (live output is still correct, which makes it confusing);
- newer ProPresenter ignores the library folder; songs get in only through **File → Import**
  (`open -a ProPresenter song.pro` doesn't import, and the network API has no import call);
- importing a name that already exists silently creates `<name>-1` and keeps the old song, so
  "the song is there" can mean "an old version is there". Compare the content.

## Related projects

- [greyshirtguy/ProPresenter7-Proto](https://github.com/greyshirtguy/ProPresenter7-Proto) —
  reverse-engineered `.proto` definitions for ProPresenter 7
- [JacobBaartse/MultiLanuageProPresenter](https://github.com/JacobBaartse/MultiLanuageProPresenter) —
  a Python tool for multi-language ProPresenter imports
- [propresenter7-php-lib](https://git.stadtmission-butzbach.de/public/propresenter7-php-lib) —
  a PHP library for `.pro` files

Not affiliated with or endorsed by Renewed Vision. ProPresenter is their trademark.
Back up your library before trying it.

## FAQ

**How do I show song lyrics in two languages in ProPresenter 7?**
A common way is a slide (theme) with two text boxes — one per language, the same idea
Renewed Vision shows for multi-translation Bible slides. Filling both boxes by hand for every
slide is slow; this project creates such songs automatically from your lyrics.

**Can I import a bilingual song (lyrics + translation) from a text file into ProPresenter?**
With this project you write the song once as JSON (or just paste lyrics and translation to
Claude) and get a `.pro` file with both languages on every slide, ready to open.

**Does it work with other languages (Spanish, Russian, Dutch, …)?**
Yes. "UA" is simply the primary language and "EN" the secondary one — any pair works. If your
secondary language is written in Cyrillic, remove the `EN_ONLY` rule in `check_artifacts.py`.

**Do I need Claude?** No. Claude Code makes it conversational ("add this song"), but the
Python scripts work on their own with no extra packages.

**Is it safe for my library?** The scripts only *read* ProPresenter's database; all changes go
through ProPresenter's own Import / Delete / Rename. A song is deleted only during `--replace`,
after the new version has been imported and only if the confirmation dialog names exactly that
song. Still, back up your library first.

## Author

**Dmytro Kartinnik** — [dkartinnikdesigner.com](https://dkartinnikdesigner.com/)

## License

[MIT](LICENSE)

---

## Українською

Створюйте **двомовні пісні для ProPresenter 7** (українська + англійська на кожному слайді)
просто з тексту — через [Claude Code](https://claude.com/claude-code) або Python.

### Що вміє

- на кожному слайді **український** текст (великий, на чорній плашці) і **англійський**
  (менший, знизу);
- одна висота плашки на всю пісню, щоб вона не стрибала між слайдами: якщо хоч один слайд
  має **2 рядки** — усі слайди з високою плашкою (макет **X2**), якщо всі по **1 рядку** — усі з низькою (**X1**);
- частини пісні стають групами ProPresenter (`Verse 1`, `Chorus`, `Bridge`…) з однаковими кольорами;
- другий стиль **big** (`--style big`): великі слова без плашки, обведення і фону тексту, окремою
  піснею `<назва>_x2 no bg`; задовгі для екрана рядки скрипт показує, щоб їх розбити;
- **перевірка артефактів** зупиняє збірку й імпорт, якщо в тексті є биті символи (`â€“` замість `–`),
  невидимі знаки, залишки розмітки або латинські літери в українських словах;
- прев'ю слайдів і вивід на екран працюють одразу.

### Потрібно

- macOS і **ProPresenter 7**
- **Python 3** (без додаткових пакетів)
- за бажанням — **Claude Code**
- шрифт **Stolzl Medium** (без нього ProPresenter підставить інший)

### Як користуватися з Claude Code

1. Скопіюйте папку `skill/new-x2-song/` у свою бібліотеку ProPresenter як
   `.claude/skills/new-x2-song/`
   (`~/Library/Application Support/RenewedVision/ProPresenter/Workspaces/<id>/Libraries/<ваша бібліотека>/`).
   Приховані папки у Finder: **Cmd + Shift + .**
2. Відкрийте Claude Code у папці бібліотеки.
3. Напишіть: *«Запиши нову пісню: …»* і вставте текст, або `/new-x2-song`.

Claude розіб'є текст на слайди, збере файл, перевірить його, порівняє з тим, що вже є в
ProPresenter, і сам імпортує або замінить пісню.

**Нові версії ProPresenter** зберігають пісні у внутрішній базі й не читають папку бібліотеки.
Тому пісня потрапляє туди лише через **Файл → Імпорт**, і скрипт `import_song.py` робить це сам.
Головне правило: **важить зміст, а не назва**. Якщо пісня з такою назвою вже є, Claude
порівнює текст (`library_song.py --compare`) і, якщо щось відрізняється, замінює пісню повністю
(`import_song.py --replace`). Потрібен дозвіл «Універсальний доступ» для Terminal / VS Code.

### Без Claude

Опишіть пісню в JSON (приклад — [`examples/example_song.json`](examples/example_song.json)) і запустіть:

```bash
python3 skill/new-x2-song/scripts/build_song.py examples/example_song.json "Example Song_x2.pro"
```

Потім у ProPresenter: **Файл → Імпорт → Файл…**, виберіть `.pro` і бібліотеку.

### Свій дизайн

У `skill/new-x2-song/templates/` лежать два шаблони з одним слайдом-заглушкою. Замініть їх
своїми (три шари: англійський текст, український текст, плашка) — і нові пісні
матимуть ваш вигляд. Інші пари мов теж працюють: шар «UA» — це просто основна мова.

Автор — **Дмитро Картіннік**, [dkartinnikdesigner.com](https://dkartinnikdesigner.com/).

Проєкт не пов'язаний з Renewed Vision.

---

## По-русски

**Двуязычные песни для ProPresenter 7** — украинский (или любой основной язык) и английский
перевод на каждом слайде, из обычного текста песни. Скилл для Claude Code и скрипт на Python
для медиа-служения церкви: вставляете текст и перевод — получаете готовую песню `.pro` с
группами (куплет, припев, бридж) и правильной раскладкой: если хоть один слайд в 2 строки — вся песня на макете X2, если все
слайды в 1 строку — вся на X1 (плашка не дёргается при переключении).
Есть и второй стиль, **big** (`--style big`): большие слова без плашки, обводки и фона текста,
отдельной песней `<название>_x2 no bg`; слишком длинные для экрана строки скрипт подсвечивает.
Перед сборкой и импортом текст проверяется на артефакты (`â€“` вместо `–`, невидимые символы, латиница
внутри кириллических слов); если что-то найдено, импорта не будет.
Установка — как в разделе «Option A» выше: папку `skill/new-x2-song/` скопировать в
`.claude/skills/` внутри библиотеки ProPresenter.

**Как это работает в новых версиях ProPresenter.** Песни теперь хранятся во внутренней базе,
папку библиотеки ProPresenter не читает, и песня попадает туда только через **Файл → Импорт**.
Скилл делает всё сам:
1. собирает песню из текста (`build_song.py`);
2. читает из базы ProPresenter (только чтение), что там сейчас, и сравнивает по группам и
   строкам (`library_song.py --compare`);
3. импортирует новую песню или, если текст отличается, заменяет старую целиком
   (`import_song.py --replace`: импорт, удаление старой с проверкой названия, переименование);
4. сравнивает ещё раз, пока не будет `SAME as spec`.

Правило: **совпадение названия ничего не значит, сверяется содержимое.** Под тем же названием
может лежать старая версия без бриджа. Нужен доступ «Универсальный доступ» (Accessibility) для
Terminal / VS Code. Названия меню — русский интерфейс ProPresenter (словарь `UI` в
`import_song.py`).

---

## Nederlands

**Tweetalige liedteksten voor ProPresenter 7** — op elke dia de hoofdtaal (bijv. Oekraïens)
en de Engelse vertaling, automatisch gemaakt van gewone songteksten. Een Claude Code-skill en
Python-script voor het mediateam van de kerk: plak de tekst en de vertaling en krijg een kant-en-klaar
`.pro`-lied met groepen (couplet, refrein, brug) en één lay-out voor het hele lied: heeft één dia 2 regels, dan krijgen alle dia's de hoge
balk (X2), anders allemaal de lage (X1) — zo verspringt de balk niet tijdens het wisselen.
Tweede stijl **big** (`--style big`): grote woorden zonder balk, rand of tekstachtergrond, als apart
lied `<titel>_x2 no bg`; te brede regels worden gemeld.
Kapotte tekens (`â€“` in plaats van `–`) en onzichtbare symbolen worden vóór het importeren gevonden en blokkeren de import.
Installatie: zie "Option A" hierboven. Nieuwere ProPresenter-versies bewaren liederen in een
interne database; de skill importeert ze via **Bestand → Importeren**, vergelijkt de inhoud met
de bron en vervangt een verouderd lied. Maak eerst een back-up van je bibliotheek.
