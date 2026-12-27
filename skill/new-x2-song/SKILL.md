---
name: new-x2-song
description: Create or update a bilingual (Ukrainian + English) ProPresenter 7 song ("<title>_x2") from lyrics and import it into ProPresenter — use when the user asks to add/write/make a song ("запиши пісню", "створи пісню", "запиши песню", "новая песня", "add a song"), gives lyrics files (docx etc.), asks whether a song in ProPresenter matches its lyrics, wants the big-text "no bg" style (no bar, "без плашки", "big words"), or to inspect an _x2 .pro file's slides and text.
---

# New bilingual `_x2` song

Every song is a binary ProPresenter 7 `.pro` file named `<Title>_x2.pro`.
Each slide has a big **UA** text (primary, on a black bar) and a smaller **EN** text below it.
`scripts/build_song.py` builds such a file from a JSON spec by cloning a known-good slide
from `templates/`; never hand-edit protobuf.

Paths below are relative to this skill's folder. Install the skill inside the ProPresenter
library folder it should add songs to, as `<library>/.claude/skills/new-x2-song/`; the scripts
find the library name and ProPresenter's database from that location:
`~/Library/Application Support/RenewedVision/ProPresenter/Workspaces/<workspace id>/Libraries/<Library name>/`.

**Current ProPresenter keeps songs in its own database**
(`Workspaces/<id>/DocumentStore/workspace-v1.sqlite3`, Loro CRDT snapshots). It no longer reads
or writes `.pro` files in the library folder, so copying a file there does nothing. Songs get in
only through File → Import, which `scripts/import_song.py` drives. **Never write to that
database**; the scripts only read it. Templates are `.tpl` so ProPresenter never imports them.

## 0. The rule: the source text wins, not the name

When the user gives lyrics (text, docx, several files), **every song goes through steps 1–4**,
even if a song with that name is already in ProPresenter. A matching name proves nothing: an
older version may sit under the same name (ProPresenter also silently imports a same-name song
as `<name>-1` and keeps the old one), and a missing bridge then shows up only live. So:

1. Build the spec from the source (steps 1–3).
2. Find the song in ProPresenter (it may be under the EN or UA title, in another library):
   ```bash
   python3 scripts/library_song.py --find "<EN title>"   # and again with the UA title
   ```
3. Compare what ProPresenter has with the spec:
   ```bash
   python3 scripts/library_song.py "<name as found>" --compare <tmp>/spec.json
   ```
   `SAME as spec` → nothing to do, say so. `DIFFERENT` → show the user the diff
   (missing groups/slides, changed lines) and **replace the whole song** with the build
   (step 4, `--replace`), so it ends up exactly as the source. Don't patch single slides.
   If the song is in another library or under another name, ask before touching it.
4. Report per song: added / replaced (with what changed) / already identical.

`library_song.py "<name>"` alone prints the song as ProPresenter has it now.
`inspect_song.py` reads `.pro` files on disk (your builds), not what ProPresenter shows.

## 0a. HARD RULE: look for artifacts before every import

**Nothing is imported until the artifact check is clean. No exceptions, no bypass.**

```bash
python3 scripts/check_artifacts.py <tmp>/spec.json "<library>/Импорт/<file>.pro"   # must say: with artifacts 0
python3 scripts/check_artifacts.py --library "<name>"                             # again after the import
```

- It finds: broken encoding (`â€“` instead of `–`), U+FFFD, invisible characters, RTF/HTML
  leftovers, Latin letters inside Cyrillic words, Cyrillic in EN lines.
- `build_song.py` and `import_song.py` run it themselves and stop. Don't work around that: fix
  the spec (or the script, if the source text is right) and rebuild.
- Also read every line of the `inspect_song.py` output: the script can't know typos, chords,
  "x2" marks or section labels left in the lyrics.
- `--library` without a name checks every song in this library (read-only).

## 1. Get the lyrics

- Use the lyrics the user gives (UA and EN). If EN is missing, ask whether to translate it
  yourself; mark self-made translations as such when reporting.
- Ask the user, don't guess, if section order or the slide split is unclear.

## 2. Split into slides

- **1 or 2 lines per slide**, UA and EN lines matching each other. Long lines → their own slide.
- Layout is **one for the whole song**, so the bar never changes height (and jumps) while
  slides are switched live: if **any** slide has 2 lines (UA or EN) → **every** slide gets
  the "X2" layout (tall black bar); only if all slides are 1-line → all "X1" (short bar).
  `build_song.py` does this automatically.
- Repeats ("Chorus x2") are **not** duplicated — each section is one group; the operator
  replays it live.
- Group names: use standard English names so colors are consistent:
  `Intro, Verse 1..4, PreChorus, PreChorus 1..2, Chorus, Chorus 1, Chorus 2, Bridge, Bridge 1..3,
  Interlude, Tag, Vamp, Ending, Outro` (colors in `templates/group_colors.json`).
- A slide with empty `ua` and `en` is an instrumental slide — it still shows the empty
  black bar. Ask the user before adding one.

## 3. Write the spec and build (in a temp/scratch folder)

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

`title` is without `_x2` (the script stores `<title>_x2` as the document title).

```bash
python3 scripts/build_song.py <tmp>/spec.json "<tmp>/<title>_x2.pro"
python3 scripts/inspect_song.py "<tmp>/<title>_x2.pro"
```

Check the inspect output: every slide's UA/EN text is right, all slides are `[X2]` if any slide
has 2 lines (else all `[X1]`), no `MISSING` or `duplicate slide ids` warning.

## 4. Import into ProPresenter

1. Put the built file in an `Импорт/` (import) folder inside the library folder and run
   `inspect_song.py` on it. File name = song name (`<title>_x2.pro`); when replacing, exactly
   the name ProPresenter shows.
2. Tell the user the script takes over keyboard and mouse for ~10–15 s per song (don't type
   meanwhile), then:
   ```bash
   python3 scripts/import_song.py "<library>/Импорт/<file>.pro" [more.pro ...]            # new songs
   python3 scripts/import_song.py --replace "<library>/Импорт/<file>.pro" [more.pro ...]  # DIFFERENT songs
   ```
   It launches ProPresenter if needed, clicks File → Import → File…, pastes the path into the
   open panel (Cmd+Shift+G), chooses this library in the "Import presentation" dialog and,
   after every step, checks ProPresenter's database (read-only). Prints `OK added <name>` /
   `OK replaced <name>`.
   - Without `--replace` it refuses a name that already exists (nothing changes).
   - `--replace`: the new song arrives as `<name>-1`; the script checks it, deletes the old
     song (Edit → Delete, pressing Delete only if the confirmation names exactly that song)
     and renames `<name>-1` back to `<name>`. Manual tweaks on the old song are lost, and
     playlists that held it may need the song added again — tell the user.
   - Then run `library_song.py "<name>" --compare <spec>` again: it must say `SAME as spec`.
   - Needs **Accessibility** permission for the app Claude runs in (Terminal / VS Code):
     System Settings → Privacy & Security → Accessibility.
   - The menu and button labels are in the `UI` dict at the top of `import_song.py` (Russian
     ProPresenter interface). For another interface language, change them there.
   - Fallback: the user drags the file from `Импорт/` onto the library in ProPresenter.
     `open -a ProPresenter file.pro` does not import, and the network API has no import call.
3. After `OK`, delete the file from `Импорт/` (ProPresenter keeps its own copy).
4. `--compare` checks group names, order and text only, so the user's layout tweaks in
   ProPresenter never trigger a replace.

`library_song.py` and `import_song.py` run themselves in `.venv` in this skill folder, created
on first run with `loro` (reads the database) and `pyobjc-framework-ApplicationServices`
(drives the UI); see `scripts/_env.py`.

## Styles: `bar` (default) and `big`

- **bar** — primary language on a black bar, English below (X1/X2 rule above).
- **big** — big words, no bar, no outline, transparent text background (primary 100 pt,
  English 75 pt). Ask for it as "no bg" / "big words" / "no bar". Saved as a separate song
  `<title>_x2 no bg`; the bar version is not touched.

```bash
python3 scripts/build_song.py --style big spec.json "<title>_x2 no bg.pro"
# or "style": "big" in the spec; convert a built bar file: scripts/make_nobg.py in.pro out.pro "<name>"
```
- Text is not auto-shrunk, so the build prints `!! big style: ... px wide` for lines wider than
  1750 px (measured with the Stolzl Medium font if installed and Pillow is available). Split each
  such line into 2 lines at a natural pause in a copy of the spec, rebuild, and `--compare` against
  that copy. Don't add slides.
- `inspect_song.py` shows these slides as `[noBG]`.
- Geometry (y/height, width 1920): primary 1 line 465.5/150, 2 lines 390.5/300; English 1 line
  850.1/116, 2 lines 793.1/230. Smaller boxes clip the letters; the RTF highlight colour must
  have alpha 0 (`\cssrgb\c0\c0\c0\c0`) or a black background stays behind the text.

## How the file works (for debugging)

- `scripts/pbio.py`: lossless protobuf wire parser. `parse(bytes) -> [(field, wiretype, raw)]`,
  `serialize`, `get_path/set_path(buf, [(field, occurrence), ...])`.
- Top level: `2` doc UUID, `3` title, `12` groups, `13` cues (slides); the rest is copied
  from the template.
- Group `12`: `{1: {1: uuid, 2: name, 3: color, 4: ?, 5: uuid}, 2*: cue uuid}`.
- Cue `13`: `1` cue uuid, `2` label `" N"`, `10/1` slide uuid,
  `10/23/2/1/7/1` **base-slide id — must be unique per slide** (ProPresenter caches the
  preview thumbnail by it; a shared id makes every preview show slide 1),
  `10/23/2/1/1[i]/1` layer i: 0 = EN text, 1 = UA text, 2 = black bar rectangle.
  In a layer element: `1/1` element id (EN/UA ids are shared by all slides; the bar id is the
  theme's X1 or X2 id), `3` bounds, `13/5` RTF.
- RTF: both EN and UA must be pure ASCII bytes (ProPresenter reads raw bytes as cp1252, so a raw
  UTF-8 `–` or `’` becomes `â€“`); every non-ASCII char is escaped as `\uNNNN ` (decimal,
  trailing space). Two lines are joined with a backslash + newline (`"\\\n"`).
- Layout geometry on a 1920×1080 canvas (Y / height): X1 — EN 859.6/97, UA 483.5/113,
  bar 439.3/201.4; X2 — EN 812.6/191, UA 428.5/223, bar 393.1/293.8.
- `templates/x2_template.tpl` (slide template + X2 geometry) and `templates/x1_reference.tpl`
  (X1 geometry) are one-slide placeholder files. To use your own look, replace them with a
  one-slide song designed in ProPresenter with the same 3 layers (EN text, UA text, bar).
