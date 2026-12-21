"""The Representation Learning card's INVAR clip: the teaser's sim <-> real wipe of the wine pour, full frame, then
the camera pulls back until it is the middle tile of the teaser's 3x3 grid of tasks and embodiments (that tile is the
same video, shrunk), and the grid plays. 1280x720 at the teaser's 24 fps, no text.

usage: python3 invar_zoom.py <the site's assets/teasers/invar.mp4> <out.mp4>

The teaser (800x500): the wipe until 5.2 s, a cross-fade into the grid until 5.7 s, the grid until 8.6 s. The wipe is
drawn from its own frames at full resolution all the way down into its tile, so it stays sharp.
"""
import math, subprocess, sys
import cv2
import numpy as np

SRC, OUT = sys.argv[1:3]
W, H = 1280, 720
TILE = (268, 168, 264, 164)                 # the grid's middle tile in the teaser's frame: x, y, w, h
V_START = (10, 62, 779, 438)                # the opening view of the wipe, below its corner labels (teaser pixels)
V_END = (0, 25, 800, 450)                   # the whole grid, 16:9
T_ZOOM, ZOOM, FADE = 3.8, 1.2, 0.3          # the pull-back starts at T_ZOOM s, takes ZOOM s; the tile cross-fade FADE s
WIPE_LAST, GRID0, GRID1 = 5.15, 5.7, 8.6    # the wipe's last clean frame; the grid's clean span (teaser seconds)

cap = cv2.VideoCapture(SRC)
FPS = cap.get(cv2.CAP_PROP_FPS)
frames = []
while True:
    ok, f = cap.read()
    if not ok:
        break
    frames.append(f)
at = lambda t: frames[min(int(round(t * FPS)), len(frames) - 1)]

s0 = TILE[2] / frames[0].shape[1]           # the wipe's scale inside its tile
v0 = (TILE[0] + V_START[0] * s0, TILE[1] + V_START[1] * s0, V_START[2] * s0, V_START[3] * s0)   # in grid pixels
c0 = np.array([v0[0] + v0[2] / 2, v0[1] + v0[3] / 2])
c1 = np.array([V_END[0] + V_END[2] / 2, V_END[1] + V_END[3] / 2])
ease = lambda u: (lambda u: u * u * (3 - 2 * u))(min(max(u, 0.0), 1.0))


def view(t):
    """the view's width (grid pixels) and centre: a log-scale pull-back, the centre drifting with it"""
    u = ease((t - T_ZOOM) / ZOOM)
    w = math.exp(math.log(v0[2]) + u * (math.log(V_END[2]) - math.log(v0[2])))
    a = (w - v0[2]) / (V_END[2] - v0[2])
    return w, c0 + a * (c1 - c0)


n = round((T_ZOOM + GRID1 - GRID0) * FPS)   # the grid starts playing when the pull-back does and runs to its end
enc = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}',
                        '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p', OUT],
                       stdin=subprocess.PIPE)
for i in range(n):
    t = i / FPS
    w, c = view(t)
    k = W / w                                               # output pixels per grid pixel
    ox, oy = c[0] - w / 2, c[1] - H / k / 2
    out = np.zeros((H, W, 3), np.uint8)
    if t >= T_ZOOM:                                         # the grid, playing from its clean start
        M = np.float32([[k, 0, -k * ox], [0, k, -k * oy]])
        out = cv2.warpAffine(at(GRID0 + t - T_ZOOM), M, (W, H), flags=cv2.INTER_AREA if k < 1 else cv2.INTER_LINEAR,
                             borderMode=cv2.BORDER_REPLICATE)
    a = 1 - ease((t - T_ZOOM - ZOOM) / FADE)                # the wipe over its tile, fading into the grid's own
    if a > 0:
        hero = at(min(t, WIPE_LAST))
        M = np.float32([[k * s0, 0, k * (TILE[0] - ox)], [0, k * s0, k * (TILE[1] - oy)]])
        layer = cv2.warpAffine(hero, M, (W, H), flags=cv2.INTER_AREA if k * s0 < 1 else cv2.INTER_LINEAR)
        mask = cv2.warpAffine(np.ones(hero.shape[:2], np.float32), M, (W, H))[..., None] * a
        out = (layer * mask + out * (1 - mask)).astype(np.uint8)
    enc.stdin.write(out.tobytes())
enc.stdin.close()
enc.wait()
print(OUT, n, 'frames at', FPS, 'fps')
