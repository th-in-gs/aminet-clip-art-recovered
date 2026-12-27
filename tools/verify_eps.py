"""Compare every EPS-derived SVG with Ghostscript's own rendering of the original EPS."""
import csv
import glob
import io
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image

ROOT = os.environ.get('CLIPART_WORK') or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'build')


def check(svg):
    setname, name = svg.split(os.sep)[-2:]
    name = name[:-4]
    src = os.path.join(ROOT, 'extracted', setname, 'EPS_Images', setname, name + '.eps')
    try:
        g = subprocess.run(['gs', '-q', '-dSAFER', '-dBATCH', '-dNOPAUSE', '-sDEVICE=png16m', '-r72', '-dEPSCrop',
                            '-dTextAlphaBits=4', '-dGraphicsAlphaBits=4', '-sOutputFile=-', src], capture_output=True, timeout=60).stdout
        a = Image.open(io.BytesIO(g)).convert('L')
        r = subprocess.run(['rsvg-convert', '-w', str(a.width), '-h', str(a.height), '-b', 'white', svg], capture_output=True, timeout=60).stdout
        b = Image.open(io.BytesIO(r)).convert('L')
        size = max(1, min(a.size) // 100)  # blur slightly: a half-pixel offset is not an error
        a, b = (np.asarray(im.reduce(size + 1), float) for im in (a, b))
        return setname, name, round(float(np.abs(a - b).mean()), 2), ''
    except Exception as exc:
        return setname, name, '', f'{type(exc).__name__}: {exc}'


def main():
    with ThreadPoolExecutor(6) as ex:
        rows = sorted(ex.map(check, glob.glob(os.path.join(ROOT, 'eps', 'svg', '*', '*.svg'))))
    with open(os.path.join(ROOT, 'manifests', 'eps_verification.csv'), 'w', newline='') as fh:
        csv.writer(fh).writerows([('set', 'name', 'mean_difference_of_255', 'error'), *rows])
    good = sorted((r for r in rows if r[2] != ''), key=lambda r: -r[2])
    print('compared', len(good), 'errors', [r for r in rows if r[3]])
    print('median', good[len(good) // 2][2], 'worst', [(r[1], r[2]) for r in good[:14]])


if __name__ == '__main__':
    main()
