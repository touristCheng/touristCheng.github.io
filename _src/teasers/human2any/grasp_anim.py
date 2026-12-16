"""Grasp-prior animation: sim grasp frame -> approach poses revealed step by step along the handle."""
import subprocess, sys
from PIL import Image, ImageDraw, ImageFilter

D = sys.argv[1]           # folder with im-013.png / im-016.png
out = sys.argv[2]
W, H, FPS, L = 716, 260, 30, 8.0   # 2x of the 358x130 slot

sim = Image.open(f'{D}/im-013.png').convert('RGB')
plot = Image.open(f'{D}/im-016.png').convert('RGB')

# --- erase the approach frames (x 296..388, y 150..400) but keep the pink mug points
clean = plot.copy(); px = clean.load(); src = plot.load()
def is_pink(c):
    r, g, b = c
    return r > 185 and 100 < g < 200 and 100 < b < 200 and r - g > 28 and abs(g - b) < 30
def bg_at(x, y):
    return src[430, y]          # plain background to the right of the region
for y in range(150, 401):
    for x in range(296, 389):
        if not (y >= 305 and is_pink(src[x, y])):
            px[x, y] = bg_at(x, y)

# crop the interesting square (world frame + approach + mug)
CROP = (140, 110, 500, 470)
clean_c, full_c = clean.crop(CROP), plot.crop(CROP)
y0, y1 = 150 - CROP[1], 400 - CROP[1]         # reveal band in crop coordinates

BG = (234, 210, 240)
EDGE = (192, 132, 214)
def framed(img, size):
    img = img.resize(size, Image.Resampling.LANCZOS)
    f = Image.new('RGB', (size[0] + 6, size[1] + 6), EDGE); f.paste(img, (3, 3)); return f

sim_c = sim.crop((10, 60, 370, 330))            # 4:3 view of the grasp
S_SIM = (int(260 * 360 / 270) - 6 - 20, 260 - 6 - 20)
S_PLOT = (260 - 26, 260 - 26)
sim_f = framed(sim_c, (S_SIM[0], S_SIM[1]))

frames = int(L * FPS)
reveal_end, hold_end = 5.2, 7.2
proc = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                         '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p', out],
                        stdin=subprocess.PIPE)
x0 = (W - (sim_f.width + 70 + S_PLOT[0] + 6)) // 2
gx = x0 + sim_f.width + 70
for i in range(frames):
    t = i / FPS
    if t < 0.6: p = 0
    elif t < reveal_end: p = (t - 0.6) / (reveal_end - 0.6)
    else: p = 1
    yr = int(y0 + (y1 - y0) * p)
    img = clean_c.copy()
    if yr > y0:
        band = full_c.crop((0, y0, full_c.width, yr))
        img.paste(band, (0, y0))
    if t > hold_end:                        # fade back to the clean plot before looping
        a = min(1, (t - hold_end) / (L - hold_end))
        img = Image.blend(img, clean_c, a)
    canvas = Image.new('RGB', (W, H), BG)
    canvas.paste(sim_f, (x0, (H - sim_f.height) // 2))
    d = ImageDraw.Draw(canvas)
    ax = x0 + sim_f.width + 22
    d.polygon([(ax, H / 2 - 22), (ax + 26, H / 2), (ax, H / 2 + 22)], fill=(192, 120, 214))
    canvas.paste(framed(img, S_PLOT), (gx, (H - S_PLOT[1] - 6) // 2))
    proc.stdin.write(canvas.tobytes())
proc.stdin.close(); proc.wait()
print('ok', sim_f.size, gx + S_PLOT[0] + 6)
