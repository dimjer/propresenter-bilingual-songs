"""Read songs as ProPresenter currently has them (its database, read-only).

Usage:
  python3 library_song.py --find "<part of name>"      list matching songs (all libraries)
  python3 library_song.py "<name>"                      print groups / slides / UA / EN
  python3 library_song.py "<name>" --compare spec.json  diff against a build spec;
                                                        exit 1 if anything differs

<name> is the song name as ProPresenter shows it (e.g. "Example Song_Приклад_x2"),
looked up in this library first, then anywhere if unique.

ProPresenter stores songs as Loro CRDT snapshots, so this needs the `loro` package
(the script runs itself inside `../.venv`, see _env.py).
"""
import json
import os
import sqlite3
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _env import DB, LIBRARY, ensure_venv  # noqa: E402

ensure_venv(__file__)
from loro import LoroDoc  # noqa: E402
from inspect_song import text  # noqa: E402

EN_ID = '9DE13437-FDB8-443C-B474-ACB22889868A'
UA_ID = 'FB6EEB66-0613-4FE5-B272-E477248AB6DC'


def connect():
    return sqlite3.connect(f'file:{DB}?mode=ro', uri=True)


def nfc(s):
    return unicodedata.normalize('NFC', s)


def find(part):
    """core_paths containing part (case-insensitive; the DB may store names as NFD)."""
    rows = connect().execute("select core_path from workspace_streams "
                             "where kind='Presentation' order by core_path").fetchall()
    return [r[0] for r in rows if nfc(part).casefold() in nfc(r[0]).casefold()]


def resolve(name):
    """core_path for a song name: this library first, else a unique match anywhere."""
    paths = find(name)
    exact = [p for p in paths if nfc(p.split('/', 1)[-1]) == nfc(name)]
    mine = [p for p in exact if nfc(p).startswith(nfc(LIBRARY) + '/')]
    if mine:
        return mine[0]
    if len(exact) == 1:
        return exact[0]
    if not exact:
        sys.exit(f'Not found in ProPresenter: {name!r}' +
                 (f'\nSimilar: {paths[:10]}' if paths else ''))
    sys.exit(f'Ambiguous, found in several libraries: {exact}')


def load(core_path):
    blob, = connect().execute("select snapshot from workspace_streams where core_path = ?",
                              (core_path,)).fetchone()
    doc = LoroDoc()
    doc.import_(blob)
    return doc.get_deep_value()['root']


def slide_text(cue):
    """(ua lines, en lines) of a cue's first slide action."""
    for a in cue.get('actions') or []:
        try:
            els = a['ActionTypeData']['slide']['Slide']['presentation']['base_slide']['elements']
        except (KeyError, TypeError):
            continue
        # Older songs use other element ids, so fall back to the layer names
        ua = en = None
        for e in (x['element'] for x in els):
            name = (e.get('name') or '').strip()
            if e['uuid'] == UA_ID or (ua is None and name.endswith('UA')):
                ua = e
            elif e['uuid'] == EN_ID or (en is None and name.endswith('EN')):
                en = e
        get = lambda e: text(bytes(e['text']['rtf_data'])) if e and e.get('text') else []
        return get(ua), get(en)
    return [], []


def song(core_path):
    """{'name', 'groups': [{'name', 'slides': [{'ua', 'en'}]}]} in ProPresenter's order."""
    root = load(core_path)
    groups = []
    for g in sorted(root['cue_group_placements'], key=lambda g: g['index']):
        kind = g['meta']['Kind']
        gname = (kind.get('group') or {}).get('name', '(no name)')
        slides = []
        for c in sorted(g['children'], key=lambda c: c['index']):
            ua, en = slide_text(root['cues'].get(c['meta']['uuid'], {}))
            slides.append({'ua': ua, 'en': en})
        groups.append({'name': gname, 'slides': slides})
    return {'name': root['name'], 'groups': groups}


def norm(lines):
    return [nfc(' '.join(l.split())) for l in lines if l.strip()]


def compare(have, spec):
    """List of human-readable differences, empty if the song matches the spec."""
    diffs = []
    hn = [nfc(g['name']) for g in have['groups']]
    sn = [nfc(g['name']) for g in spec['groups']]
    if hn != sn:
        diffs.append(f'group order differs:\n  ProPresenter: {hn}\n  spec:         {sn}')
    have_by = {}
    for g in have['groups']:
        have_by.setdefault(nfc(g['name']), g)
    for g in spec['groups']:
        h = have_by.get(nfc(g['name']))
        if h is None:
            diffs.append(f'== {g["name"]}: missing in ProPresenter ({len(g["slides"])} slides)')
            continue
        if len(h['slides']) != len(g['slides']):
            diffs.append(f'== {g["name"]}: {len(h["slides"])} slides in ProPresenter, '
                         f'{len(g["slides"])} in spec')
        for i in range(max(len(h['slides']), len(g['slides']))):
            hs = h['slides'][i] if i < len(h['slides']) else {'ua': [], 'en': []}
            ss = g['slides'][i] if i < len(g['slides']) else {'ua': [], 'en': []}
            for lang in ('ua', 'en'):
                if norm(hs[lang]) != norm(ss.get(lang, [])):
                    diffs.append(f'== {g["name"]} slide {i + 1} {lang.upper()}:\n'
                                 f'  ProPresenter: {" / ".join(norm(hs[lang]))}\n'
                                 f'  spec:         {" / ".join(norm(ss.get(lang, [])))}')
    return diffs


def show(s):
    print('title:', s['name'])
    for g in s['groups']:
        print('== %s (%d)' % (g['name'], len(g['slides'])))
        for sl in g['slides']:
            print('   UA: %s' % ' / '.join(sl['ua']))
            print('   EN: %s' % ' / '.join(sl['en']))


def main(argv):
    if not argv:
        sys.exit(__doc__)
    if argv[0] == '--find':
        print('\n'.join(find(argv[1])) or 'nothing found')
        return
    s = song(resolve(argv[0]))
    if len(argv) >= 3 and argv[1] == '--compare':
        diffs = compare(s, json.load(open(argv[2])))
        if diffs:
            print('DIFFERENT from spec:\n' + '\n'.join(diffs))
            sys.exit(1)
        print('SAME as spec')
        return
    show(s)


if __name__ == '__main__':
    main(sys.argv[1:])
