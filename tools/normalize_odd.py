"""Repaired black-on-white versions of damaged originals, written to normalized/<package>/.

build/png and build/svg stay faithful to the original files. Repairs made here:
  palette   1-bit files whose palette is magenta on blue; the drawing itself is intact
  inverted  white-on-black files with a reversed two-colour palette
  rle       Xmas1/decor: runs of repeated bytes had every second byte overwritten by the last
            literal byte and were stored one byte short, which shifted the rest of the row
  strip     a solid 4-pixel black strip down the right edge (or a 1-pixel line along the bottom)
"""
import csv
import glob
import os
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

import numpy as np

ROOT = os.environ.get('CLIPART_WORK') or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'build')
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ilbm import decode_ilbm, parse_ilbm, resolve_aspect  # noqa: E402
from convert import png_1bit, svg_1bit  # noqa: E402

INVERTED = {'Borders3/misc3', 'Holiday1/halloween11', 'Holiday1/halloween16', 'Holiday2/holiday1',
            'Holiday2/liberty0', 'Holiday2/mothers_day1', 'Holiday2/scary_house',
            'Xmas1/decopair', 'Xmas3/scene'}
INVERTED_PANEL = {'Borders2/flower00'}  # swapped inside a black rectangle, on a page that stayed white
CROP = {'Xmas1/decopair'}  # the drawing fills only the top-left corner of the canvas
POP = [bin(i).count('1') for i in range(256)]


PATTERN_RUN = 2.5  # cost of a run of anything but solid black or white


def repair_row(row, prev):
    """Cheapest reading of a row as literals plus damaged runs.

    A run of n equal bytes v (n >= 3) was written as only n - 1 bytes, v x v x ..., where x is
    the last literal byte. Each run is therefore restored to one byte longer than it is stored.
    """
    r = [int(v) for v in row]
    n = len(r)
    states = [{} for _ in range(n + 1)]  # (last literal, output length) -> (cost, output)
    for x in {0xA2, r[1]}:
        states[0][x, 0] = (0 if x == 0xA2 else 1.0, ())

    def diff(k, v):
        return 0 if prev is None or k >= len(prev) else .12 * POP[v ^ prev[k]]

    def put(j, x, cost, out):
        if cost < states[j].get((x, len(out)), (1e9,))[0]:
            states[j][x, len(out)] = (cost, out)

    for i in range(n):
        for (x, k), (c, out) in list(states[i].items()):
            v = r[i]
            put(i + 1, v, c + 1 + diff(k, v), out + (v,))
            if v == x and i:  # only at the start of a row can the leftover byte equal the run's own
                continue
            cost = c + (.8 if v in (0, 255) else PATTERN_RUN) + diff(k, v)
            j = i + 1
            while j < n and r[j] == (x if (j - i) % 2 else v):
                cost += diff(k + j - i, v)
                j += 1
                # a two-byte run can also be genuine data, so it costs as much as two literals
                short = 1.1 if j - i == 2 else 0
                put(j, x, cost + short + diff(k + j - i, v), out + (v,) * (j - i + 1))
    return min(states[n].values())[1]


def repair_decor(ink):
    out, prev = [], None
    for row in np.packbits(ink, axis=1)[:, :23]:
        prev = repair_row(row, prev)
        out.append((prev + (255,) * 24)[:24])
    return ~np.unpackbits(np.array(out, np.uint8), axis=1).astype(bool)  # also inverted


def repair(path):
    """Return (name, fixes, ink at stored size, package, file name, info), or None if undamaged."""
    rel = os.path.relpath(path, os.path.join(ROOT, 'extracted'))
    pkg, fn = rel.split(os.sep, 1)
    name = f'{pkg}/{os.path.splitext(fn)[0]}'
    rgb, info = decode_ilbm(path)
    if info['planes'] != 1:
        return None
    pal = parse_ilbm(path)[1][:2].tolist()
    ink = (rgb == np.array(min(pal, key=sum), np.uint8)).all(axis=2)
    h, w = ink.shape
    fixes = []
    if pal[0] == [255, 1, 210]:
        ink = (rgb == np.array(pal[0], np.uint8)).all(axis=2)
        fixes.append('palette')
    if name == 'Xmas1/decor':
        ink = repair_decor(ink)
        fixes.append('rle')
    elif name in INVERTED:
        ink = ~ink
        fixes.append('inverted')
    elif name in INVERTED_PANEL:
        ys, xs = np.nonzero(ink)
        panel = np.s_[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        ink[panel] = ~ink[panel]
        fixes.append('inverted')
    else:
        cols, rows = ink.mean(0), ink.mean(1)
        if cols[-4:].min() > .6 and cols[-16:-4].max() < .05:
            ink[:, -4:] = False
            fixes.append('strip')
        if rows[-1] > .9 and rows[-12:-1].max() < .05:
            ink[-1] = False
            fixes.append('strip')
    if not fixes:
        return None
    if name in CROP:
        ys, xs = np.nonzero(ink)
        ink = np.pad(ink[ys.min():ys.max() + 1, xs.min():xs.max() + 1], 8)
    return name, fixes, ink, pkg, fn, info


def job(path):
    found = repair(path)
    if not found:
        return None
    name, fixes, ink, pkg, fn, info = found
    w, h = info['width'], info['height']
    tw, th = resolve_aspect(pkg, fn, w, h, *info['aspect'])[:2]
    tw, th = round(ink.shape[1] * tw / w), round(ink.shape[0] * th / h)
    out = os.path.join(ROOT, 'normalized', name)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    gray = np.where(ink, 0, 255).astype(np.uint8)
    with tempfile.TemporaryDirectory() as td:
        mask = png_1bit(gray, tw, th, out + '.png')
        svg_1bit(mask, tw, th, out + '.svg', f'{name} repaired ({"+".join(fixes)})', td, os.path.basename(name))
    return name, '+'.join(fixes), tw, th


def main():
    paths = sorted(glob.glob(os.path.join(ROOT, 'extracted', '**', '*.iff'), recursive=True))
    with ThreadPoolExecutor(6) as ex:
        rows = [r for r in ex.map(job, paths) if r]
    with open(os.path.join(ROOT, 'manifests', 'normalized.csv'), 'w', newline='') as f:
        csv.writer(f).writerows([('file', 'repair', 'width', 'height'), *rows])
    print('normalized', len(rows))


if __name__ == '__main__':
    main()
