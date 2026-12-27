"""Verify converted PNG/SVG files: dimensions, XML validity, render, and rough pixel agreement."""
import csv
import json
import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np
from PIL import Image

ROOT = os.environ.get('CLIPART_WORK') or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'build')


def check(row):
    png = os.path.join(ROOT, row['target_png'])
    svg = os.path.join(ROOT, row['target_svg'])
    out = dict(package=row['package'], source=row['source'], ok=False, notes='')
    try:
        im = Image.open(png)
        im.load()
        assert im.size == (int(row['square_width']), int(row['square_height'])), f'png size {im.size} != manifest'
        tree = ET.parse(svg)
        root = tree.getroot()
        assert root.tag.endswith('svg')
        assert (root.attrib.get('width'), root.attrib.get('height')) == (str(row['square_width']), str(row['square_height'])), 'svg dims'
        npaths = sum(1 for el in root.iter() if el.tag.endswith('path'))
        assert npaths >= 1, 'no paths'
        # render at a manageable common width and compare against PNG
        tw, th = im.size
        rw = tw if tw <= 900 else 500
        rh = max(1, round(th * rw / tw))
        with tempfile.TemporaryDirectory() as td:
            rend = os.path.join(td, 'r.jpg')
            subprocess.run(['rsvg-convert', '-w', str(rw), '-h', str(rh), '-b', 'white', '-f', 'png', '-o', rend, svg],
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            r = Image.open(rend).convert('RGB')
            p = im.convert('RGB').resize((rw, rh), Image.LANCZOS)
            a = np.asarray(r, dtype=np.float32)
            b = np.asarray(p, dtype=np.float32)
            mae = float(np.abs(a - b).mean())
            large = float((np.abs(a - b).max(axis=2) > 64).mean())
        out.update(npaths=npaths, render_mae=round(mae, 3), big_diff_frac=round(large, 5), ok=True)
    except Exception as exc:
        out['notes'] = f'{type(exc).__name__}: {exc}'
    return out


def main():
    rows = json.load(open(os.path.join(ROOT, 'manifests', 'iff_conversion.json')))
    results = []
    with ProcessPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(check, r) for r in rows]
        for n, f in enumerate(as_completed(futs), 1):
            results.append(f.result())
    results.sort(key=lambda r: (r['package'], r['source']))
    bad = [r for r in results if not r['ok']]
    print('verified', len(results), 'bad', len(bad))
    for r in bad:
        print(' BAD', r['package'], r['source'], r['notes'])
    oks = [r for r in results if r['ok']]
    if oks:
        maes = sorted(r['render_mae'] for r in oks)
        print('render MAE: median %.2f p95 %.2f max %.2f' % (maes[len(maes)//2], maes[int(len(maes)*0.95)], maes[-1]))
        worst = sorted(oks, key=lambda r: -r['render_mae'])[:12]
        for r in worst:
            print(' worst: %-16s %-28s mae=%.2f bigdiff=%.4f' % (r['package'], r['source'], r['render_mae'], r['big_diff_frac']))
    json.dump(results, open(os.path.join(ROOT, 'manifests', 'verification.json'), 'w'), indent=1)
    with open(os.path.join(ROOT, 'manifests', 'verification.csv'), 'w', newline='') as fh:
        w = csv.DictWriter(fh, fieldnames=['package', 'source', 'ok', 'npaths', 'render_mae', 'big_diff_frac', 'notes'])
        w.writeheader()
        for r in results:
            w.writerow({k: r.get(k, '') for k in w.fieldnames})


if __name__ == '__main__':
    main()
