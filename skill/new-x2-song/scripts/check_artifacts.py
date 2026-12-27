"""Find text artifacts (broken characters) in songs. HARD RULE: nothing is imported with them.

Usage:
  python3 check_artifacts.py spec.json song.pro [...]   check specs / built files
  python3 check_artifacts.py --library ["<part of name>"]  check songs already in ProPresenter
                                                        (this library, read-only)
Exit 1 if anything is found. build_song.py and import_song.py call this themselves and stop.

Text is read the way ProPresenter reads it (raw non-ASCII RTF bytes = cp1252), so a dash
written as raw UTF-8 shows up here as "â€“", exactly as on the screen.
"""
import json
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from inspect_song import BASE, text  # noqa: E402
from pbio import get_path, parse  # noqa: E402

CYR = '\u0400-\u04ff'
RULES = [
    ('broken encoding', re.compile('[\u00c2\u00c3\u00e2\u00d0\u00d1][\u0080-\u00bf\u0152\u0153\u0160\u0161\u0178'
                                   '\u017d\u017e\u0192\u02c6\u02dc\u2013-\u203a\u20ac\u2122]')),
    ('replacement character', re.compile('\ufffd|\\?{3,}')),
    ('invisible/control character', re.compile(
        '[\u0000-\u001f\u007f-\u009f\u00ad\u200b-\u200f\u2028-\u202e\u2060-\u2064\ufeff\ue000-\uf8ff]')),
    ('RTF/markup leftover', re.compile(r'[\\{}]|</?[A-Za-z][^>]*>|&(?:#\d+|[A-Za-z]+);|\*\*|__')),
    ('Latin and Cyrillic mixed in one word', re.compile(f'[A-Za-z][{CYR}]|[{CYR}][A-Za-z]')),
]
# A one-letter word such as Latin I instead of Ukrainian І, in a line that has Cyrillic
UA_ONLY = ('Latin letter instead of Cyrillic', re.compile(
    rf'(?=.*[{CYR}])(?:^|(?<=[^\w]))[AaBCcEeIiKMOoPpTXxy](?!\w)'))
EN_ONLY = ('Cyrillic in EN line', re.compile(f'[{CYR}]'))


def check_line(line, lang):
    line = unicodedata.normalize('NFC', line)
    rules = RULES + [EN_ONLY if lang == 'en' else UA_ONLY]
    found = []
    for what, rx in rules:
        m = rx.search(line)
        if m:
            codes = ' '.join('U+%04X' % ord(c) for c in m.group(0)[:4])
            found.append('%s %r (%s)' % (what, m.group(0), codes))
    return found


def check_groups(groups):
    """[message] for [{'name', 'slides': [{'ua', 'en'}]}] (spec or library_song.song())."""
    out, n = [], 0
    for g in groups:
        for sl in g['slides']:
            n += 1
            for lang in ('ua', 'en'):
                for line in sl.get(lang, []):
                    out += ['slide %d (%s) %s: %s in: %s' % (n, g['name'], lang.upper(), p, line)
                            for p in check_line(line, lang)]
    return out


def check_pro(data):
    """[message] for the bytes of a built .pro file."""
    out, n = [], 0
    for f, _, cue in parse(data):
        if f != 13:
            continue
        n += 1
        for layer, lang in ((1, 'ua'), (0, 'en')):
            rtf = get_path(cue, BASE + [(1, layer), (1, 0), (13, 0), (5, 0)])
            if any(b > 127 for b in rtf):
                out.append('slide %d %s: raw non-ASCII bytes in RTF' % (n, lang.upper()))
            for line in text(rtf):
                out += ['slide %d %s: %s in: %s' % (n, lang.upper(), p, line)
                        for p in check_line(line, lang)]
    if not n:
        out.append('no slides found in the file')
    return out


def check_path(path):
    if path.endswith('.json'):
        return check_groups(json.load(open(path, encoding='utf-8'))['groups'])
    return check_pro(open(path, 'rb').read())


def main(argv):
    if not argv:
        sys.exit(__doc__)
    if argv[0] == '--library':
        import library_song as lib
        part = lib.nfc(argv[1]).casefold() if len(argv) > 1 else ''
        paths = [p for p in lib.find('') if lib.nfc(p).startswith(lib.nfc(lib.LIBRARY) + '/')
                 and part in lib.nfc(p).casefold()]
        if not paths:
            sys.exit('No songs matched')
        results = [(p.split('/', 1)[-1], check_groups(lib.song(p)['groups'])) for p in paths]
    else:
        results = [(p, check_path(p)) for p in argv]
    bad = 0
    for name, problems in results:
        if problems:
            bad += 1
            print('ARTIFACTS %s' % name)
            print('\n'.join('  ' + p for p in problems))
    print('checked %d, with artifacts %d' % (len(results), bad))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    if sys.argv[1:2] == ['--library']:
        from _env import ensure_venv
        ensure_venv(__file__)
    main(sys.argv[1:])
