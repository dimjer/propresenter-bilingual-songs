"""Import .pro files into ProPresenter by driving its UI, optionally replacing a song.

Usage: python3 import_song.py [--replace] file1.pro [file2.pro ...]

The song name is the file name without .pro. If a song with that name is already in
the library:
  - without --replace: refuse (nothing is changed);
  - with --replace: import the new one (ProPresenter names it "<name>-1"), check it
    landed, delete the old one (Правка → Удалить, confirming the dialog only if it names
    exactly that song), then rename "<name>-1" back to "<name>".
Decide on --replace with `library_song.py <name> --compare spec.json` first.

Since 2026-11-08 ProPresenter keeps songs in its own database and ignores .pro files on
disk; its network API has no import endpoint. So this script clicks File → Импорт →
Файл…, pastes the path (Cmd+Shift+G), picks this library in «Импорт презентации», and
after every step checks the database (read-only).

Needs Accessibility permission for the app running Claude. Menu names are the Russian UI.
"""
import os
import sqlite3
import subprocess
import sys
import time
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _env import DB, LIBRARY, ensure_venv  # noqa: E402
from check_artifacts import check_path  # noqa: E402

ensure_venv(__file__)
import ApplicationServices as AX  # noqa: E402
from AppKit import NSWorkspace  # noqa: E402

# ProPresenter UI labels (Russian interface). For another UI language change them here.
UI = {
    'file_menu': 'Файл', 'import_menu': 'Импорт', 'import_file': 'Файл...',
    'edit_menu': 'Правка', 'delete': 'Удалить', 'cancel': 'Отмена', 'ok': 'ОК',
    'open_panel': 'Открыть', 'target_dialog': 'Импорт презентации',
}
OPEN_PANEL = UI['open_panel']
TARGET_DIALOG = UI['target_dialog']


def nfc(s):
    return unicodedata.normalize('NFC', s)


def osa(script):
    r = subprocess.run(['osascript', '-'], input=script, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr.strip())
    return r.stdout.strip()


def library_docs():
    """Song names in this library, NFC (the DB may store them decomposed)."""
    db = sqlite3.connect(f'file:{DB}?mode=ro', uri=True)
    try:
        rows = db.execute("select core_path from workspace_streams "
                          "where kind='Presentation'").fetchall()
    finally:
        db.close()
    prefix = nfc(LIBRARY) + '/'
    return {nfc(r[0])[len(prefix):] for r in rows if nfc(r[0]).startswith(prefix)}


def wait_for(cond, timeout, step=0.5):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(step)
    return False


# --- Accessibility helpers (ProPresenter only lists its windows while frontmost) ---

def app():
    apps = [a for a in NSWorkspace.sharedWorkspace().runningApplications()
            if a.localizedName() == 'ProPresenter']
    return apps[0] if apps else None


def activate():
    a = app()
    a.activateWithOptions_(0)
    time.sleep(0.5)
    return AX.AXUIElementCreateApplication(a.processIdentifier())


def attr(e, name):
    err, v = AX.AXUIElementCopyAttributeValue(e, name, None)
    return v if err == 0 else None


def walk(e):
    yield e
    for c in attr(e, 'AXChildren') or []:
        yield from walk(c)


def windows():
    return [attr(w, 'AXTitle') or '' for w in attr(activate(), 'AXWindows') or []]


def main_window():
    for w in attr(activate(), 'AXWindows') or []:
        if attr(w, 'AXTitle') == 'ProPresenter':
            return w
    raise RuntimeError('ProPresenter main window not found')


def library_table():
    """The song table, after making sure this library is selected in the sidebar."""
    win = main_window()
    outline = next(e for e in walk(win) if attr(e, 'AXRole') == 'AXOutline')
    row = next((r for r in attr(outline, 'AXRows') or []
                if any(nfc(attr(x, 'AXValue') or '') == nfc(LIBRARY) for x in walk(r))), None)
    if row is None:
        raise RuntimeError(f'Library {LIBRARY} not found in the sidebar')
    # A real click: setting AXSelectedRows does not switch the main view away from
    # a selected playlist, and then the only table is the playlist's
    cell = next(e for e in walk(row) if nfc(attr(e, 'AXValue') or '') == nfc(LIBRARY))
    click(cell)
    time.sleep(1.5)
    win = main_window()
    return next(e for e in walk(win) if attr(e, 'AXRole') == 'AXTable')


def click(e):
    """Left-click the middle of an accessibility element with real mouse events."""
    import Quartz as Q
    _, p = AX.AXValueGetValue(attr(e, 'AXPosition'), AX.kAXValueCGPointType, None)
    _, s = AX.AXValueGetValue(attr(e, 'AXSize'), AX.kAXValueCGSizeType, None)
    pt = (p.x + s.width / 2, p.y + s.height / 2)
    for t in (Q.kCGEventLeftMouseDown, Q.kCGEventLeftMouseUp):
        Q.CGEventPost(Q.kCGHIDEventTap, Q.CGEventCreateMouseEvent(None, t, pt, Q.kCGMouseButtonLeft))
        time.sleep(0.1)


def name_field(table, name):
    """(row, text field) of the song row showing exactly `name`."""
    hits = [(r, e) for r in attr(table, 'AXRows') or [] for e in walk(r)
            if attr(e, 'AXRole') == 'AXTextField' and nfc(attr(e, 'AXValue') or '') == nfc(name)]
    if len(hits) != 1:
        raise RuntimeError(f'Expected one row "{name}" in {LIBRARY}, found {len(hits)}')
    return hits[0]


def delete_song(name):
    table = library_table()
    row, _ = name_field(table, name)
    AX.AXUIElementSetAttributeValue(table, 'AXFocused', True)
    AX.AXUIElementSetAttributeValue(table, 'AXSelectedRows', [row])
    time.sleep(0.5)
    sel = attr(table, 'AXSelectedRows') or []
    if len(sel) != 1 or not any(nfc(attr(e, 'AXValue') or '') == nfc(name) for e in walk(sel[0])):
        raise RuntimeError(f'Could not select exactly "{name}"; nothing deleted')
    osa(f'tell application "System Events" to tell process "ProPresenter" to click menu item '
        f'"{UI["delete"]}" of menu 1 of menu bar item "{UI["edit_menu"]}" of menu bar 1')
    dialog = None
    for _ in range(20):
        dialog = next((w for w in attr(activate(), 'AXWindows') or []
                       if attr(w, 'AXSubrole') == 'AXDialog'), None)
        if dialog:
            break
        time.sleep(0.3)
    if dialog is None:
        raise RuntimeError('Delete confirmation did not appear')
    texts = [attr(e, 'AXValue') or '' for e in walk(dialog) if attr(e, 'AXRole') == 'AXStaticText']
    buttons = {attr(e, 'AXTitle'): e for e in walk(dialog) if attr(e, 'AXRole') == 'AXButton'}
    if not any(f'«{nfc(name)}»' in nfc(t) for t in texts):
        AX.AXUIElementPerformAction(buttons[UI['cancel']], 'AXPress')
        raise RuntimeError(f'Delete dialog names something else: {texts}; cancelled')
    AX.AXUIElementPerformAction(buttons[UI['delete']], 'AXPress')
    if not wait_for(lambda: nfc(name) not in library_docs(), 15):
        raise RuntimeError(f'"{name}" is still in the library after delete')


def rename_song(old, new):
    # The cell itself can't be set any more, so edit it like a user: scroll the row
    # into view, click it, Return opens the name editor, set its text, Return
    table = library_table()
    scroll_into_view(table, old)
    _, field = name_field(table, old)
    click(field)
    time.sleep(1.0)
    osa('tell application "System Events" to key code 36')  # Return opens the name editor
    time.sleep(1.0)
    editor = attr(AX.AXUIElementCreateSystemWide(), 'AXFocusedUIElement')
    if nfc(attr(editor, 'AXValue') or '') != nfc(old):
        raise RuntimeError(f'Could not open the name editor for "{old}"')
    # returns -25205 but does change the editor's text
    AX.AXUIElementSetAttributeValue(editor, 'AXValue', new)
    time.sleep(0.3)
    if nfc(attr(editor, 'AXValue') or '') != nfc(new):
        raise RuntimeError(f'Could not type the new name for "{old}"')
    osa('tell application "System Events" to key code 36')
    if not wait_for(lambda: nfc(new) in library_docs() and nfc(old) not in library_docs(), 15):
        raise RuntimeError(f'Rename "{old}" -> "{new}" did not happen')


def scroll_into_view(table, name):
    """Mouse-wheel the song list until the row named `name` is on screen."""
    import Quartz as Q

    def geo(e):
        _, p = AX.AXValueGetValue(attr(e, 'AXPosition'), AX.kAXValueCGPointType, None)
        _, s = AX.AXValueGetValue(attr(e, 'AXSize'), AX.kAXValueCGSizeType, None)
        return p, s
    sp, ss = geo(attr(table, 'AXParent'))
    Q.CGEventPost(Q.kCGHIDEventTap, Q.CGEventCreateMouseEvent(
        None, Q.kCGEventMouseMoved, (sp.x + ss.width / 2, sp.y + ss.height / 2), 0))
    time.sleep(0.2)
    for _ in range(200):
        p, _ = geo(name_field(table, name)[1])
        if sp.y + 20 < p.y < sp.y + ss.height - 40:
            return
        d = -5 if p.y > sp.y + ss.height / 2 else 5
        Q.CGEventPost(Q.kCGHIDEventTap,
                      Q.CGEventCreateScrollWheelEvent(None, Q.kCGScrollEventUnitLine, 1, d))
        time.sleep(0.1)
    raise RuntimeError(f'Could not scroll "{name}" into view')


# --- Import ---

def ensure_running():
    if app() is None:
        subprocess.run(['open', '-a', 'ProPresenter'], check=True)
    if not wait_for(lambda: app() is not None and 'ProPresenter' in windows(), 90, 1):
        raise RuntimeError('ProPresenter main window did not appear')


def applescript_str(s):
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'


def import_file(path):
    """Run File → Импорт → Файл… for path; return the new song name(s) in the library."""
    before = library_docs()
    activate()
    osa(f'''tell application "System Events" to tell process "ProPresenter"
  click menu item "{UI['import_file']}" of menu 1 of menu item "{UI['import_menu']}" of menu 1 of menu bar item "{UI['file_menu']}" of menu bar 1
end tell''')
    if not wait_for(lambda: OPEN_PANEL in windows(), 15):
        raise RuntimeError('Import panel did not open')
    # Go-to-folder sheet (Cmd+Shift+G), paste the path, Return selects the file,
    # second Return presses «Импорт». Key codes, not letters: keystroke "v" does
    # nothing while a Cyrillic keyboard layout is active, and it can't type Cyrillic.
    osa(f'''
set oldClip to ""
try
  set oldClip to the clipboard as text
end try
set the clipboard to {applescript_str(path)}
tell application "System Events" to tell process "ProPresenter"
  set frontmost to true
  key code 5 using {{command down, shift down}}
  delay 1
  key code 0 using command down
  key code 9 using command down
  delay 0.5
  key code 36
  delay 2
  key code 36
end tell
delay 0.5
set the clipboard to oldClip''')
    if not wait_for(lambda: TARGET_DIALOG in windows(), 15):
        if OPEN_PANEL in windows():
            osa('tell application "System Events" to key code 53')
        raise RuntimeError(f'Target dialog did not appear (windows: {windows()})')
    # «Импорт презентации»: Библиотека popup, Плейлист popup, ОК
    lib = osa(f'''
tell application "System Events" to tell process "ProPresenter"
  set p to pop up button 1 of window "{TARGET_DIALOG}"
  if value of p is not "{LIBRARY}" then
    click p
    delay 0.5
    click menu item "{LIBRARY}" of menu 1 of p
    delay 0.5
  end if
  return value of p
end tell''')
    if nfc(lib) != nfc(LIBRARY):
        osa(f'tell application "System Events" to tell process "ProPresenter" to '
            f'click button "{UI["cancel"]}" of window "{TARGET_DIALOG}"')
        raise RuntimeError(f'Could not choose library {LIBRARY} (got {lib})')
    osa(f'tell application "System Events" to tell process "ProPresenter" to '
        f'click button "{UI["ok"]}" of window "{TARGET_DIALOG}"')
    if not wait_for(lambda: library_docs() - before, 30):
        raise RuntimeError(f'Nothing new appeared in library {LIBRARY}')
    return sorted(library_docs() - before)


def install(path, replace):
    name = nfc(os.path.splitext(os.path.basename(path))[0])
    exists = name in library_docs()
    if exists and not replace:
        raise RuntimeError(f'"{name}" is already in {LIBRARY}; compare it and use --replace')
    added = import_file(path)
    if not exists:
        if added != [name]:
            raise RuntimeError(f'Expected "{name}", got {added}')
        return f'added {name}'
    if len(added) != 1 or not added[0].startswith(name + '-'):
        raise RuntimeError(f'Expected "{name}-N", got {added}; old song left untouched')
    delete_song(name)
    rename_song(added[0], name)
    return f'replaced {name}'


def main():
    args = sys.argv[1:]
    replace = '--replace' in args
    files = [os.path.abspath(p) for p in args if p != '--replace']
    if not files:
        sys.exit(__doc__)
    for p in files:
        if not os.path.isfile(p):
            sys.exit(f'No such file: {p}')
    # Hard rule: no import with text artifacts; one bad file stops the whole batch
    bad = {p: probs for p in files if (probs := check_path(p))}
    if bad:
        sys.exit('ARTIFACTS found, nothing imported:\n' + '\n'.join(
            f'{os.path.basename(p)}\n  ' + '\n  '.join(probs) for p, probs in bad.items()))
    ensure_running()
    for p in files:
        print(f'OK {install(p, replace)}')


if __name__ == '__main__':
    main()
