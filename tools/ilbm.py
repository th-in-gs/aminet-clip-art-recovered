"""Minimal IFF ILBM reader (uncompressed or ByteRun1, 1..8 bitplanes, no HAM/EHB)."""
import struct
import numpy as np


def parse_ilbm(path):
    b = open(path, 'rb').read()
    if b[:4] != b'FORM' or b[8:12] != b'ILBM':
        raise ValueError(f'{path}: not an ILBM FORM')
    pos = 12
    bmhd = cmap = body = None
    while pos + 8 <= len(b):
        cid = b[pos:pos + 4]
        sz = struct.unpack('>I', b[pos + 4:pos + 8])[0]
        data = b[pos + 8:pos + 8 + sz]
        if cid == b'BMHD':
            bmhd = struct.unpack('>HHhhBBBBHBBHH', data[:20])
        elif cid == b'CMAP':
            cmap = np.frombuffer(data, dtype=np.uint8).reshape(-1, 3)
        elif cid == b'BODY':
            body = data
        pos += 8 + sz + (sz & 1)
    if bmhd is None or body is None:
        raise ValueError(f'{path}: missing BMHD or BODY')
    return bmhd, cmap, body


def decode_ilbm(path):
    """Return (rgb uint8 HxWx3, info dict). Indices are palette indices."""
    bmhd, cmap, body = parse_ilbm(path)
    w, h, x, y, nplanes, mask, comp, pad, transp, ax, ay, pw, ph = bmhd
    rowbytes = ((w + 15) // 16) * 2
    if comp == 1:
        out = bytearray()
        i = 0
        n = len(body)
        while i < n:
            c = body[i]
            i += 1
            if c < 128:
                out += body[i:i + c + 1]
                i += c + 1
            elif c > 128:
                cnt = 257 - c
                out += body[i:i + 1] * cnt
                i += 1
            # c == 128 is a ByteRun1 no-op
        raw = bytes(out)
    elif comp == 0:
        raw = body
    else:
        raise ValueError(f'{path}: unsupported compression {comp}')
    need = rowbytes * nplanes * h
    if len(raw) < need:
        raise ValueError(f'{path}: short BODY {len(raw)} < {need}')
    rows = np.frombuffer(raw[:need], dtype=np.uint8).reshape(h, nplanes, rowbytes)
    bits = np.unpackbits(rows, axis=2)[:, :, :w]
    idx = np.zeros((h, w), dtype=np.uint16)
    for p in range(nplanes):
        idx |= bits[:, p, :].astype(np.uint16) << p
    if cmap is None:
        cmap = np.zeros((1 << nplanes, 3), dtype=np.uint8)
    pal = np.zeros((1 << nplanes, 3), dtype=np.uint8)
    k = min(len(cmap), len(pal))
    pal[:k] = cmap[:k]
    if mask != 0:
        # not expected in these archives; decode mask plane as alpha would go here
        raise ValueError(f'{path}: masking {mask} not supported')
    rgb = pal[idx]
    info = dict(width=w, height=h, planes=nplanes, aspect=(ax, ay), transparent=transp,
                mask=mask, compression=comp, palette_colors=len(cmap))
    return rgb, info


# --- Aspect-ratio policy ---------------------------------------------------------------
# The stored BMHD aspect is just yDPI:xDPI from the file's DPI chunk (true for 696 of 744
# files). Those "DPI" values are mostly screen modes (640x350, 640x480, 640x200) or the
# image's own pixel size, which is consistent with PCX-style header fields read as DPI.
# Circles in those groups are round at native size (e.g. Borders2/clockface 1340x1340 px),
# and duplicates with conflicting headers have identical proportions. So the default is
# native square pixels. Only corrections with evidence in the artwork are listed here.

# Regular shapes measured 8-15 % too narrow, all in the 320x350-DPI group. The size of the
# error is not exact enough per file to beat the stored 80:73 (x1.096), which is used.
HEADER_FILES = {
    ('Xmas1', 'bird.iff'): 'regular star frame 0.91 wide',
    ('Xmas1', 'candles1.iff'): 'regular octagon frame 0.92 wide',
    ('Xmas3', 'xmas02.iff'): 'horn loop 0.86 wide',
    ('Xmas3', 'xmas09.iff'): 'ball ornaments visibly narrow; same style as xmas02-06',
    ('Xmas3', 'xmas10.iff'): 'jingle bells 0.87-0.91 wide',
    ('Xmas3', 'xmas12.iff'): 'cane crook 0.85 wide',
}
# Measured circles, or a duplicate from a group known to have square pixels.
EXACT_TARGETS = {
    ('Xmas1', 'compass.iff'): (294, 323, 'compass ring 0.86-0.88 wide'),
    ('Xmas3', 'sleigh_d.iff'): (872, 744, 'moon outline radii 321.5 x 336.1 px'),
    ('Xmas3', 'xmas03.iff'): (312, 317, 'outer ring 273x303 px'),
    ('Xmas3', 'xmas05.iff'): (318, 319, 'outer ring 265x306 px'),
    ('Xmas3', 'xmas06.iff'): (320, 317, 'outer ring 273x305 px'),
    ('Xmas3', 'wishlist.iff'): (416, 337, 'matched to the same drawing in Xmas2/santa22 (1.130 too wide)'),
    ('Xmas1', 'decopair.iff'): (697, 707, 'matched to the same drawing in Xmas2/lights (1.09 too narrow)'),
    ('Xmas1', 'decor.iff'): (200, 374, 'repaired copy matched to Xmas2/lights (1.06 too wide)'),
    ('Xmas3', 'santa_sox.iff'): (512, 494, 'matched to the same drawing in Xmas3/santa_socks (1.093 too wide)'),
}

# Clips stretched sideways. Factor = true width / stored width; the width is kept and the
# height scaled up, so no pixels are lost. The 320x350-DPI clips cluster around w/h 0.85
# whatever they depict (65 % within 0.78-0.92, against 20 % of the other Xmas art), as if each
# had been forced into one box: round art became too narrow, tall art too wide.
NARROW_MEASURED = {
    ('Xmas3', 'snowman6.iff'): (0.797, 'semicircular arch 1.255 too wide'),
    ('Xmas1', 'angel2.iff'): (0.822, 'semicircular arch 1.217 too wide'),
    ('Xmas2', 'santa27.iff'): (0.842, 'semicircular arch 1.188 too wide'),
    ('Xmas3', 'xmas01.iff'): (0.922, 'round medallion 1.085 too wide'),
}
# No measurable frame: judged by eye, using a factor near the arches' (0.80-0.84).
NARROW_JUDGED = {
    ('Xmas3', 'tree6.iff'): 'tree visibly squat',
    ('Xmas1', 'angel3.iff'): 'same framed style as angel2',
    ('Xmas1', 'choir.iff'): 'same framed style as angel2',
    ('Xmas1', 'chimney2.iff'): 'hat pompom 1.29 wide',
    ('Xmas2', 'santa29.iff'): 'hat pompom 1.28 wide',
    ('Xmas2', 'santa30.iff'): 'same figure style as santa29',
}
JUDGED_FACTOR = 0.85

# Estimated from pen-line thickness: a sideways stretch makes near-vertical strokes thicker than
# near-horizontal ones. Calibrated on 14 clips of known shape (typical error 5 %, worst 12 %),
# then confirmed by eye. Factor = true width / stored width.
PEN_WIDTH = {
    # Outside the 320x350 group: picked by eye from the files this method flagged. Not Holiday2/seasons2 (0.78), whose stars are
    # even as stored, nor Holiday2/lilly_flower (0.85) and Borders1/border24 (1.23), which look right as stored.
    ('Borders4', 'special0.iff'): 0.86, ('Borders4', 'special1.iff'): 0.86,
    ('Holiday1', 'christmas03.iff'): 1.11, ('Xmas2', 'merry_xmas0.iff'): 1.11,  # identical art
    ('Xmas1', 'cherub.iff'): 1.28, ('Xmas1', 'christmas2.iff'): 1.17, ('Xmas2', 'present.iff'): 1.14,
    ('Xmas1', 'candle3.iff'): 1.14, ('Xmas3', 'wreath6.iff'): 1.09, ('Xmas2', 'santa31.iff'): 1.08,
    ('Xmas2', 'santa32.iff'): 1.08, ('Xmas1', 'bells3.iff'): 0.82, ('Xmas1', 'candy1.iff'): 0.92,
    ('Xmas3', 'snowman3.iff'): 1.19,
    ('Xmas1', 'cat.iff'): 1.28, ('Xmas2', 'peace.iff'): 1.28, ('Xmas3', 'squirrel.iff'): 1.26,
    ('Xmas2', 'pear.iff'): 1.17, ('Xmas3', 'xmas04.iff'): 0.80, ('Xmas1', 'candy0.iff'): 0.84,
    ('Xmas1', 'cone.iff'): 0.85, ('Xmas3', 'snowman2.iff'): 0.90, ('Xmas3', 'snowman5.iff'): 0.90,
}

# Estimated from the average roundness of small elliptical details (berries, beads), then
# checked by eye. Factor = true width / stored width.
SMALL_CIRCLES = {
    ('Xmas3', 'xmas08.iff'): 0.93, ('Xmas2', 'mistle0.iff'): 1.08,
}


def resolve_aspect(pkg, rel, w, h, ax, ay):
    """Return (target_w, target_h, header_applied, mode, note) for one source file."""
    key = '%d:%d' % (ax, ay)
    if (pkg, rel) in EXACT_TARGETS:
        tw, th, why = EXACT_TARGETS[(pkg, rel)]
        return tw, th, False, 'measured', f'{why}; corrected to {tw}x{th} (stored header {key})'
    if (pkg, rel) in HEADER_FILES:
        tw, th = square_pixel_size(w, h, ax, ay)
        return tw, th, True, 'header', f'header {key} applied: {HEADER_FILES[(pkg, rel)]}'
    if (pkg, rel) in PEN_WIDTH:
        k = PEN_WIDTH[(pkg, rel)]
        tw, th = (round(w * k), h) if k > 1 else (w, round(h / k))
        return tw, th, False, 'pen-width', f'pen-line thickness estimate, checked by eye; width factor {k} (stored header {key})'
    if (pkg, rel) in SMALL_CIRCLES:
        k = SMALL_CIRCLES[(pkg, rel)]
        tw, th = (round(w * k), h) if k > 1 else (w, round(h / k))
        return tw, th, False, 'small-circles', f'roundness of small details, checked by eye; width factor {k} (stored header {key})'
    if (pkg, rel) in NARROW_MEASURED:
        k, why = NARROW_MEASURED[(pkg, rel)]
        return w, round(h / k), False, 'measured', f'{why}; width factor {k} (stored header {key})'
    if (pkg, rel) in NARROW_JUDGED:
        return w, round(h / JUDGED_FACTOR), False, 'judged', f'{NARROW_JUDGED[(pkg, rel)]}; width factor {JUDGED_FACTOR} by eye (stored header {key})'
    if (ax, ay) == (1, 1):
        return w, h, False, 'native', 'header 1:1 (native square pixels)'
    return w, h, False, 'native', f'header {key} ignored (unreliable; native square pixels)'


def square_pixel_size(w, h, ax, ay):
    """Target size with square pixels, preserving the larger native axis."""
    from fractions import Fraction
    if ax <= 0 or ay <= 0:
        return w, h
    f = Fraction(ax, ay)
    if ax < ay:  # tall pixels: keep width, stretch height
        return w, max(h, round(h / f))
    if ax > ay:  # wide pixels: keep height, stretch width
        return max(w, round(w * f)), h
    return w, h
