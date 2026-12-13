"""Style "big" ("no bg"): no black bar, no outline, big text.

Used by `build_song.py --style big`; can also convert an already built file:
    python3 make_nobg.py in.pro out.pro "<song name>"

Style taken from a hand-made example slide (2026-12-13): bar layer removed, UA 100 pt
(was 72), EN 75 pt (was 55), text background transparent (layer attribute + RTF colour 3
alpha 0, otherwise a black highlight stays behind the letters), UA not auto-shrunk.
Box heights were measured in ProPresenter: a 100 pt line takes ~142 px, so smaller boxes
clip the letters. Centres stay where the example had them: UA 540, EN 908.
"""
import glob
import os
import struct
import sys

from pbio import parse, serialize, get_path, set_path

BASE = [(10, 0), (23, 0), (2, 0), (1, 0)]
EN, UA, RECT = 0, 1, 2

SIZE = {EN: 75.0, UA: 100.0}
RTF_FS = {EN: (b'\\fs110 ', b'\\fs150 '), UA: (b'\\fs144 ', b'\\fs200 ')}
HIGHLIGHT = (b'\\cssrgb\\c0\\c0\\c0;', b'\\cssrgb\\c0\\c0\\c0\\c0;')
# (y, height) by number of lines; width 1920, x 0
BOX = {EN: {1: (850.1, 116.0), 2: (793.1, 230.0)},
       UA: {1: (465.5, 150.0), 2: (390.5, 300.0)}}
MAX_WIDTH = 1750  # px; wider lines wrap on their own in ProPresenter
SUFFIX = ' no bg'


def d(x):
    return struct.pack('<d', x)


def drop(buf, field, occ=0):
    es = parse(buf)
    n = [i for i, e in enumerate(es) if e[0] == field]
    del es[n[occ]]
    return serialize(es)


def restyle(el, L):
    t = get_path(el, [(13, 0)])
    rtf = get_path(t, [(5, 0)])
    for old, new in (RTF_FS[L], HIGHLIGHT):
        assert old in rtf, (L, old, rtf[:400])
        rtf = rtf.replace(old, new)
    lines = 2 if b'\\\n' in rtf else 1
    t = set_path(t, [(5, 0)], rtf)
    t = set_path(t, [(3, 0), (1, 0), (2, 0)], d(SIZE[L]))
    t = set_path(t, [(3, 0), (13, 0), (12, 0), (2, 0)], d(SIZE[L]))
    t = set_path(t, [(3, 0), (15, 0)], b'')  # background colour alpha 0
    if L == UA and any(f == 7 for f, _, _ in parse(t)):
        t = drop(t, 7)  # scale_behavior 0
    el = set_path(el, [(13, 0)], t)
    y, h = BOX[L][lines]
    el = set_path(el, [(3, 0), (1, 0), (2, 0)], d(y))
    el = set_path(el, [(3, 0), (2, 0), (2, 0)], d(h))
    return el


def convert(data, name):
    """Built song bytes -> "big" style bytes with document title `name`."""
    top = []
    for f, w, r in parse(data):
        if f == 3:
            r = name.encode('utf-8')
        elif f == 13:
            base = get_path(r, BASE)
            n_layers = sum(1 for e in parse(base) if e[0] == 1)
            assert n_layers == 3, n_layers
            base = drop(base, 1, RECT)
            for L in (EN, UA):
                p = [(1, L), (1, 0)]
                base = set_path(base, p, restyle(get_path(base, p), L))
            r = set_path(r, BASE, base)
        top.append((f, w, r))
    return serialize(top)


def font_path():
    for dir_ in (os.path.expanduser('~/Library/Fonts'), '/Library/Fonts'):
        for pat in ('stolzl_medium.*', 'Stolzl-Medium.*', 'Stolzl Medium.*'):
            hits = glob.glob(os.path.join(dir_, pat))
            if hits:
                return hits[0]
    return None


def long_lines(spec):
    """[(px, lang, line)] wider than MAX_WIDTH at the big sizes, or None if the
    font or PIL is missing (then check the slides by eye)."""
    fp = font_path()
    try:
        from PIL import ImageFont
    except ImportError:
        return None
    if not fp:
        return None
    fonts = {'ua': ImageFont.truetype(fp, int(SIZE[UA])),
             'en': ImageFont.truetype(fp, int(SIZE[EN]))}
    out = []
    for g in spec['groups']:
        for sl in g['slides']:
            for lang in ('ua', 'en'):
                for line in sl.get(lang, []):
                    w = fonts[lang].getlength(line)
                    if w > MAX_WIDTH:
                        out.append((round(w), lang, line))
    return out


if __name__ == '__main__':
    src, dst, name = sys.argv[1:4]
    open(dst, 'wb').write(convert(open(src, 'rb').read(), name))
    print('wrote', dst)
