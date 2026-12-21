"""The Robot Data Engines card's Ethogram clip: one simulated dexterous demonstration, full frame, then the camera pulls
back until it is one tile of a dense mosaic of Ethogram's generated demonstrations, all playing. 1280x720, no text.

usage: python3 ethogram_mosaic.py <Ethogram multiview_work/out1000 dir (<predicate>-t<task>-v<variant>/auto.mp4)> <out.mp4>

The mosaic takes the predicates in turn, a different random variant each time, so every kind of behaviour shows up.
"""
import os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # -I leaves this folder off the path
from zoom_mosaic import Clip, render

SRC, OUT = sys.argv[1:3]
HERO, HERO_START = 'cut-chop_down-t40-v13', 11.5   # the hand brings a knife down on the meat, from 11.5 s in
COLS = ROWS = 12
HERO_AT = (5, 5)                           # its row, column in the mosaic
EDGE = 12                                  # pixels trimmed off each render's top and bottom

# the mosaic's videos: predicates in turn, one random variant of each per pass, shuffled into place
random.seed(7)
by_pred = {}
for d in sorted(os.listdir(SRC)):
    if d != HERO and os.path.exists(f'{SRC}/{d}/auto.mp4'):
        by_pred.setdefault(d.rsplit('-t', 1)[0], []).append(d)
for v in by_pred.values():
    random.shuffle(v)
picks, k = [], 0
while len(picks) < COLS * ROWS - 1:
    for p in sorted(by_pred):
        if k < len(by_pred[p]) and len(picks) < COLS * ROWS - 1:
            picks.append(by_pred[p][k])
    k += 1
random.shuffle(picks)
grid = {}
for r in range(ROWS):
    for c in range(COLS):
        grid[r, c] = HERO if (r, c) == HERO_AT else picks.pop()


def crop(f):
    """16:9 inside a 12-px margin: some renders start with a dark band along the top"""
    h, w = f.shape[:2]
    ch = h - 2 * EDGE
    cw = round(ch * 16 / 9)
    x = (w - cw) // 2
    return f[EDGE:EDGE + ch, x:x + cw]


clips = {rc: Clip(f'{SRC}/{d}/auto.mp4', HERO_START if d == HERO else 0, crop) for rc, d in grid.items()}   # 20 fps
n = render(clips, ROWS, COLS, HERO_AT, OUT)
print(OUT, n, 'frames;', len(set(grid.values())), 'videos,', len({g.rsplit("-t", 1)[0] for g in grid.values()}), 'predicates')
