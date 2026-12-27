"""Catalogue labels, file names and a page number that somebody left on the page beside the artwork.

Boxes were checked by eye, and are in pixels of the corrected picture before its margins are cropped.
"""
import numpy as np

LABELS = {
    'Borders2/border53': ('Brdr 2', (234, 9, 317, 29)),
    'Borders2/border54': ('Brdr 3', (242, 9, 325, 29)),
    'Borders2/border55': ('Brdr 4', (243, 9, 328, 29)),
    'Borders3/flower08': ('Brdr 1', (217, 13, 294, 33)),
    'Borders3/misc0': ('Borders', (224, 45, 328, 65)),
    'Borders3/misc1': ('Borders 3', (374, 11, 455, 31)),
    'Borders3/misc2': ('borders 4', (217, 60, 303, 75)),
    'Borders3/misc3': ('BORDER1.MAC', (392, 15, 474, 24)),
    'Borders3/misc4': ('borders 4', (217, 60, 303, 75)),
    'Holiday1/children': ('ART114.PCX', (351, 4, 423, 13)),
    'Holiday1/easter12': ('ART042.PCX', (463, 7, 535, 16)),
    'Holiday1/halloween03': ('ART082.PCX', (423, 7, 495, 16)),
    'Holiday1/halloween04': ('ART109.PCX', (478, 4, 550, 13)),
    'Holiday1/halloween20': ('Jack-o-lite', (185, 20, 327, 46)),
    'Holiday2/liberty1': ('Liberty', (389, 7, 485, 35)),
    'Holiday2/lincoln1': ('13', (746, 1076, 784, 1106)),
    'Holiday2/valentines0': ('ART077.PCX', (456, 12, 528, 21)),
}


def remove(ink, name):
    x0, y0, x1, y1 = LABELS[name][1]
    ink = ink.copy()
    edge = np.pad(ink, 1)[y0:y1 + 2, x0:x1 + 2]
    assert ink[y0:y1, x0:x1].any() and not (edge[0].any() or edge[-1].any() or edge[:, 0].any() or edge[:, -1].any()), name
    ink[y0:y1, x0:x1] = False
    return ink
