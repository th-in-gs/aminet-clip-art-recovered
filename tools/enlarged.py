"""Undo enlargement by repeated pixels, and redraw those pictures smoothly from their true pixels.

Many files had every column doubled before they reached the Amiga: the true picture has pixels twice
as wide as they are tall. Tracing the stored bitmap traces the two-pixel steps. Tracing the true
pixels and stretching the outlines to shape does not.
"""
import io
import os
import subprocess
import tempfile

import numpy as np
from PIL import Image

from convert import run_potrace, svg_color

# Found by eye or by a separate test, because automatic detection of exact doubling does not cover them.
DOUBLED_THEN_EDITED = {'Holiday2/washington1'}  # one column was altered when the black frame was added
WIDENED_HALF = {'Borders1/boom0', 'Borders2/explosion1'}  # columns 1.5x; undone, identical to boom1 / explosion2
MAX_MISMATCH = .01  # share of colour changes allowed off the two-pixel grid (stray retouched pixels)


def keys(rgb):
    return (rgb[..., 0].astype(np.int64) << 16) | (rgb[..., 1].astype(np.int64) << 8) | rgb[..., 2]


def doubling(a):
    """Return (share of colour changes that fall inside a column pair, phase of the pairs)."""
    changes = max(int((a[:, 1:] != a[:, :-1]).sum()), 1)
    best = (1.0, 0)
    for p in (0, 1):
        b = a[:, p:]
        n = b.shape[1] // 2 * 2
        best = min(best, (float((b[:, 0:n:2] != b[:, 1:n:2]).sum()) / changes, p))
    return best


def index_map(n, factor, phase):
    """For each stored column, the index of the true one it came from."""
    if factor == 2:
        return (np.arange(n) + phase) // 2
    return ((np.arange(n) + phase) / 1.5 + 1e-9).astype(int)


def undo(rgb, name):
    """Return None, or dict(rgb=true pixels, factor, phase, mismatch)."""
    a = keys(rgb)
    if name in WIDENED_HALF:
        factor = 1.5
        phase = min((0, .5, 1), key=lambda p: _rebuild_error(a, index_map(a.shape[1], 1.5, p)))
    else:
        factor = 2
        share, phase = doubling(a)
        if share > MAX_MISMATCH and name not in DOUBLED_THEN_EDITED:
            return None
    m = index_map(a.shape[1], factor, phase)
    m = m - m[0]
    # last stored column of each group: the first can hold the edge of a later retouch
    pick = np.r_[np.flatnonzero(np.diff(m)), len(m) - 1]
    return dict(rgb=rgb[:, pick], factor=factor, phase=phase, mismatch=_rebuild_error(a, m))


def _rebuild_error(b, m):
    m = m - m[0]
    pick = np.r_[np.flatnonzero(np.diff(m)), len(m) - 1]
    return float((b[:, pick][:, m] != b).mean())


def render(svg_path, w, h):
    """Draw without blended edge pixels, so every pixel is one of the picture's own colours."""
    with open(svg_path, encoding='utf-8') as fh:
        svg = fh.read().replace('<svg ', '<svg shape-rendering="crispEdges" ', 1)
    out = subprocess.run(['rsvg-convert', '--unlimited', '-w', str(w), '-h', str(h), '-b', 'white'], input=svg.encode(), check=True, capture_output=True).stdout
    return np.asarray(Image.open(io.BytesIO(out)).convert('RGB'))


def redraw(u, stored_w, stored_h, tw, th, name, svg_path):
    """Trace the true pixels, stretch the outlines to tw x th, save the SVG, and return the bitmap drawn from it."""
    small = u['rgb']
    h, w = small.shape[:2]
    # size of one true pixel, and offset of the first one, in the finished picture
    sx, sy = tw / stored_w, th / stored_h
    sx, ox = sx * u['factor'], -u['phase'] * sx
    pal = np.unique(keys(small))
    title = f'{name} (traced from its true pixels, Aminet ILBM)'
    with tempfile.TemporaryDirectory() as td:
        if set(pal.tolist()) <= {0, 0xFFFFFF}:
            paths = run_potrace(keys(small) == 0, td, 'img', turdsize=1)
            body = (f'<g fill="#000000" transform="translate({ox:.6g},{h * sy:.6g}) scale({sx / 10:.8g},{-sy / 10:.8g})">\n'
                    + '\n'.join(f'<path d="{d}"/>' for d in paths) + '\n</g>')
            with open(svg_path, 'w', encoding='utf-8') as fh:
                fh.write(f'<?xml version="1.0" encoding="UTF-8"?>\n<svg xmlns="http://www.w3.org/2000/svg" width="{tw}" height="{th}" '
                         f'viewBox="0 0 {tw} {th}">\n<title>{title}</title>\n{body}\n</svg>\n')
        else:
            svg_color(small, tw, th, svg_path, title, td, 'img')
    drawn = render(svg_path, tw, th).astype(int)
    colours = np.array([(int(k) >> 16 & 255, int(k) >> 8 & 255, int(k) & 255) for k in pal])
    nearest = np.stack([np.abs(drawn - c).sum(2) for c in colours]).argmin(0)  # no in-between shades
    return colours[nearest].astype(np.uint8)
