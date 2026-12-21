"""The Learning from Human Data card's EgoEngine clip: one robot video EgoEngine synthesized from an egocentric human video
(the human hands inpainted away, robot hands rendered in), full frame, then the camera pulls back until it is one tile
of a mosaic of them, all playing. 1280x720, no text.

usage: python3 egoengine_mosaic.py <dir> <out.mp4>
<dir> holds the project page's synthesized robot videos (https://egoengine.github.io/videos/blending/):
  B.mp4                        human/B.mp4, the hero's 6x3 grid of 640x640 tiles (in-the-wild scenes)
  inp/<task>_<n>.mp4           <task>/<n>/inpainted_video.mp4 for task mustard, drawer, hammer, flower and n 1..4
"""
import glob, os, random, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # -I leaves this folder off the path
from zoom_mosaic import Clip, render

SRC, OUT = sys.argv[1:3]
TILES = f'{SRC}/tiles'                     # each source cut to 16:9 at 640x360, 20 fps
COLS = ROWS = 6
HERO = 'B_2_1'                             # the B grid's row 2, column 1: robot hands put a mug in a microwave
HERO_AT = (2, 2)
REPEAT = ['B_0_3', 'B_2_5']                # B tiles shown twice (the second time 7.5 s in) to fill the 6x6 grid


def cut(args, out):
    if not os.path.exists(out):
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', *args, '-an', '-c:v', 'libx264', '-crf', '16',
                        '-pix_fmt', 'yuv420p', out], check=True)


os.makedirs(TILES, exist_ok=True)
names = []
for r in range(3):
    for c in range(6):   # a 16:9 band low in each tile, where the hands are, clear of the tiles' cut corners
        names.append(f'B_{r}_{c}')
        cut(['-i', f'{SRC}/B.mp4', '-vf', f'fps=20,crop=640:360:{c * 640}:{r * 640 + 240}'], f'{TILES}/{names[-1]}.mp4')
for f in sorted(glob.glob(f'{SRC}/inp/*.mp4')):   # square lab views: a 16:9 band from a third of the way down
    names.append(os.path.basename(f)[:-4])
    cut(['-i', f, '-vf', 'fps=20,crop=iw:iw*9/16:0:ih/3,scale=640:360'], f'{TILES}/{names[-1]}.mp4')

# in-the-wild and lab tiles on alternate squares of a checkerboard (the lab ones are 16 of the 18 odd squares)
random.seed(3)
wild = [(n, 0) for n in names if n.startswith('B_') and n != HERO] + [(n, 7.5) for n in REPEAT]
lab = [(n, 0) for n in names if not n.startswith('B_')]
random.shuffle(wild)
random.shuffle(lab)
odd = [(r, c) for r in range(ROWS) for c in range(COLS) if (r + c) % 2]
lab_at = set(random.sample(odd, len(lab)))
grid = {(r, c): (HERO, 0) if (r, c) == HERO_AT else (lab if (r, c) in lab_at else wild).pop()
        for r in range(ROWS) for c in range(COLS)}
clips = {rc: Clip(f'{TILES}/{n}.mp4', t) for rc, (n, t) in grid.items()}
n = render(clips, ROWS, COLS, HERO_AT, OUT)
print(OUT, n, 'frames;', len({g for g, _ in grid.values()}), 'videos')
