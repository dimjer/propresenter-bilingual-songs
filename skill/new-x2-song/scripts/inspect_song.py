"""Print groups, slides, layout (X1/X2) and decoded EN/UA text of an _x2 .pro file.

Usage: python3 inspect_song.py song.pro
"""
import os
import re
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pbio import parse, get_path

BASE = [(10, 0), (23, 0), (2, 0), (1, 0)]


TOKEN = re.compile(r"\\'([0-9a-fA-F]{2})|\\([A-Za-z]+)(-?\d+)? ?|\\([^A-Za-z])|([{}])|([^\\{}]+)", re.S)
SKIP = {'fonttbl', 'colortbl', 'stylesheet', 'info', 'pict', 'listtable', 'listoverridetable'}


def text(rtf):
    """Lines of an RTF body as ProPresenter shows them.

    Raw non-ASCII bytes are cp1252 for ProPresenter; decoding them as UTF-8 here hid the
    "â€“" bug of 2026-12-27.
    """
    out, stack, skip, uc, drop = [], [], False, 1, 0
    for m in TOKEN.finditer(rtf.decode('cp1252', 'replace')):
        hexa, word, num, sym, brace, plain = m.groups()
        if brace == '{':
            stack.append((skip, uc))
            continue
        if brace == '}':
            if stack:
                skip, uc = stack.pop()
            continue
        if word in SKIP or sym == '*':
            skip = True
        if word == 'uc':
            uc = int(num or 1)
        if skip:
            continue
        if word == 'u' and num:
            out.append((int(num) & 0xffff).to_bytes(2, 'little').decode('utf-16-le', 'surrogatepass'))
            drop = uc  # that many fallback characters follow \uN
            continue
        if hexa:
            ch = bytes([int(hexa, 16)]).decode('cp1252', 'replace')
        elif word:
            ch = {'line': '\n', 'par': '\n', 'tab': ' '}.get(word, '')
        elif sym:
            ch = {'\n': '\n', '\r': '\n', '~': '\u00a0', '_': '-'}.get(sym, sym)
        else:
            ch = plain.replace('\r', '').replace('\n', '')
        if drop and (hexa or plain):
            n = min(drop, len(ch))
            ch, drop = ch[n:], drop - n
        out.append(ch)
    body = ''.join(out).encode('utf-16-le', 'surrogatepass').decode('utf-16-le', 'replace')
    return body.split('\n') if body.strip() else []


def label(c):
    return next((r.decode() for f, w, r in parse(c) if f == 2), '')


def main(path):
    top = parse(open(path, 'rb').read())
    print('title:', next(r for f, w, r in top if f == 3).decode())
    cues = {get_path(r, [(1, 0), (1, 0)]): r for f, w, r in top if f == 13}
    slide_ids = []
    for f, w, r in top:
        if f != 12:
            continue
        name = label(get_path(r, [(1, 0)])) or '(no name)'
        ids = [get_path(x[2], [(1, 0)]) for x in parse(r) if x[0] == 2]
        print('== %s (%d)' % (name, len(ids)))
        for u in ids:
            c = cues.get(u)
            if c is None:
                print('   MISSING cue', u)
                continue
            slide_ids.append(get_path(c, BASE + [(7, 0), (1, 0)]))
            try:
                bd = get_path(c, BASE + [(1, 2), (1, 0), (3, 0)])
                h = struct.unpack('<d', get_path(bd, [(2, 0), (2, 0)]))[0]
                lay = 'X2' if h > 250 else 'X1'
            except KeyError:
                lay = 'noBG'  # no bar layer (make_nobg.py variant)
            el = lambda L: get_path(c, BASE + [(1, L), (1, 0), (13, 0), (5, 0)])
            print('  [%s]%s UA: %s' % (lay, label(c), ' / '.join(text(el(1)))))
            print('          EN: %s' % ' / '.join(text(el(0))))
    if len(set(slide_ids)) != len(slide_ids):
        print('!! WARNING: duplicate slide ids -> previews will all look the same')
    print('slides: %d, cues in file: %d' % (len(slide_ids), len(cues)))


if __name__ == '__main__':
    main(sys.argv[1])
