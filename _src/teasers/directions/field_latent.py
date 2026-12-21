"""The Representation Learning card's Neural Field Dynamics clip: what the model sees. Two simulated curvilinear pushes
from the project video 2_cp.mp4, each beside its latent state, the object density field (inferno) with the pusher
field (sky blue), both computed from the clip's own frames as in ../field/explain.py. 1280x720, no text.

usage: python3 field_latent.py <2_cp.mp4> <out.mp4>
"""
import subprocess, sys
import cv2
import numpy as np

SRC, OUT = sys.argv[1:3]
PANELS = [(86, 230, 396, 792), (533, 230, 396, 792)]   # x, y, w, h of the two sim panels used, in the 1920x1080 source
W, H, TH, GAP, PAIR_GAP = 1280, 720, 600, 8, 40          # frame, tile height, gap inside a pair, gap between pairs
BG = (25, 15, 11)                                         # BGR of #0b0f19, the page's dark tiles


def fields(panel):
    """object density field and pusher field of one sim panel (BGR), as float maps in [0, 1]"""
    b, g, r = [panel[..., i].astype(np.int16) for i in range(3)]
    w = r.shape[1]
    red = ((r > 150) & (g < 130) & (b < 130)).astype(np.float32)
    dens = np.clip(cv2.GaussianBlur(red, (0, 0), w / 55) / 0.45, 0, 1) ** 0.6
    cyan = ((g > 150) & (b > 150) & (r < 140)).astype(np.uint8)
    k, lab, st, _ = cv2.connectedComponentsWithStats(cyan)
    bar = np.zeros_like(red)
    for i in range(1, k):
        if 20 < st[i, 4] < 1500:
            bar[lab == i] = 1                                 # the pusher; an obstacle would be one big round blob
    bar = cv2.GaussianBlur(cv2.dilate(bar, np.ones((9, 9), np.uint8)), (0, 0), w / 110)
    return dens, (bar / bar.max() if bar.max() > 0 else bar)


def latent(panel):
    dens, bar = fields(panel)
    obj = cv2.applyColorMap((dens * 255).astype(np.uint8), cv2.COLORMAP_INFERNO).astype(np.float32)
    push = bar[..., None] * np.array([248, 189, 56], np.float32)   # BGR sky blue
    return np.clip(obj + push, 0, 255).astype(np.uint8)


cap = cv2.VideoCapture(SRC)
fps = cap.get(cv2.CAP_PROP_FPS)
tw = round(TH * PANELS[0][2] / PANELS[0][3])
x0 = (W - (4 * tw + 2 * GAP + PAIR_GAP)) // 2
y0 = (H - TH) // 2
enc = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}',
                        '-r', str(fps), '-i', '-', '-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p', OUT],
                       stdin=subprocess.PIPE)
while True:
    ok, f = cap.read()
    if not ok:
        break
    out = np.full((H, W, 3), BG, np.uint8)
    x = x0
    for px, py, pw, ph in PANELS:
        panel = f[py:py + ph, px:px + pw]
        for tile in (panel, latent(panel)):
            out[y0:y0 + TH, x:x + tw] = cv2.resize(tile, (tw, TH), interpolation=cv2.INTER_AREA)
            x += tw + GAP
        x += PAIR_GAP - GAP
    enc.stdin.write(out.tobytes())
enc.stdin.close()
enc.wait()
