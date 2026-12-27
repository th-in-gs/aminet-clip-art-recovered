"""Crop wide blank margins from the corrected pictures and their SVGs."""
import re

import numpy as np
from PIL import Image

from pieces import boxes, grow, label

MIN_SAVING = .10  # leave a picture alone unless cropping removes at least this share of its area
MARGIN = .02      # blank edge to keep, as a share of the drawing's longer side
# Checked by eye: isolated specks far from the drawing, ignored when finding its edges.
DUST = {'Borders1/border02', 'Borders1/border04', 'Borders1/border32', 'Borders1/border34', 'Borders2/box0', 'Borders2/candle0',
        'Borders2/candle1', 'Borders2/coupon0', 'Borders2/coupon1', 'Borders3/lady', 'Borders3/paper1', 'Holiday2/july_4th',
        'Holiday2/manorah', 'Xmas2/manorah'}


def margin(w, h):
    return max(4, round(max(w, h) * MARGIN))


def find(im, name):
    """Return the box to keep, or None if the picture has no wide blank margin."""
    a = np.asarray(im.convert('RGB'))
    h, w = a.shape[:2]
    ink = a.min(2) < 250
    if name in DUST:
        lab, n = label(grow(ink, 2))
        lab = np.where(ink, lab, 0)
        size = np.bincount(lab.ravel(), minlength=n + 1)
        ink &= size[lab] > max(12, ink.sum() * .0005)
    ys, xs = np.flatnonzero(ink.any(1)), np.flatnonzero(ink.any(0))
    m = margin(xs[-1] - xs[0], ys[-1] - ys[0])
    box = (max(0, int(xs[0]) - m), max(0, int(ys[0]) - m), min(w, int(xs[-1]) + 1 + m), min(h, int(ys[-1]) + 1 + m))
    return box if (box[2] - box[0]) * (box[3] - box[1]) <= (1 - MIN_SAVING) * w * h else None


def apply(png, svg, box):
    im = Image.open(png)
    im.crop(box).save(png, optimize=True)
    with open(svg, encoding='utf-8') as fh:
        s = fh.read()
    w, h = box[2] - box[0], box[3] - box[1]
    s, n = re.subn(r'(<svg [^>]*?)width="\d+" height="\d+" viewBox="0 0 \d+ \d+"', rf'\1width="{w}" height="{h}" viewBox="{box[0]} {box[1]} {w} {h}"', s, count=1)
    assert n == 1, svg
    with open(svg, 'w', encoding='utf-8') as fh:
        fh.write(s)
