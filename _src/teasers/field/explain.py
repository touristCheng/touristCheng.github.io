"""The how-it-works tile of the Neural Field Dynamics teaser, two phases in one loop:

1. convolutional field dynamics: the object field s_t and the pusher field a_t of the simulated clip (both computed
   from its own frames: red particles -> density, the cyan pusher bar -> a soft bar) go into the FCN, which gives the
   next field s_t+1 (the clip's field a moment later). A 3x3 kernel slides over the inputs and lights the output cell
   it produces: every cell only sees its neighbours, with the same weights everywhere.
2. differentiable planning: on the real-robot panel of the paper's Fig. 10, one trajectory moves through the optimization
   stages read off the figure (its curves, pale -> deep blue by iteration, binned and fitted) and settles on the optimized one.

usage: python3 explain.py <sim panel mp4 (full-res, already fitted to the loop)> <paper.pdf or Fig. 10 png> <fonts dir> <out.mp4> <w> <h>
"""
import os, subprocess, sys
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

SIM, FIG, FONTS, OUT = sys.argv[1:5]
W, H = int(sys.argv[5]), int(sys.argv[6])
FPS, N = 30, 300
PHASE = 150                      # frames of phase 1; phase 2 is the rest
XF = 9                           # crossfade frames
BINS = 6                         # optimization stages read off Fig. 10
BG = (255, 255, 255)
INK, MUTED = (17, 24, 39), (107, 114, 128)


def font(k, size): return ImageFont.truetype(f'{FONTS}/inter_{k}.ttf', size)   # 1..4 = Medium, SemiBold, Bold, ExtraBold


def fields(frame):
    """object density field and pusher field of one full-res sim frame (BGR), as float maps in [0, 1]"""
    b, g, r = [frame[..., i].astype(np.int16) for i in range(3)]
    h, w = r.shape
    red = ((r > 150) & (g < 130) & (b < 130)).astype(np.float32)
    dens = np.clip(cv2.GaussianBlur(red, (0, 0), w / 55) / 0.45, 0, 1) ** 0.6
    cyan = ((g > 150) & (b > 150) & (r < 140)).astype(np.uint8)
    k, lab, st, _ = cv2.connectedComponentsWithStats(cyan)
    bar = np.zeros_like(red)
    for i in range(1, k):
        if 20 < st[i, 4] < 1500: bar[lab == i] = 1            # the pusher; the obstacle is the one big round blob
    bar = cv2.GaussianBlur(cv2.dilate(bar, np.ones((9, 9), np.uint8)), (0, 0), w / 110)
    return dens, np.clip(bar / max(bar.max(), 1e-6), 0, 1) if bar.max() > 0 else bar


def cmap(f, which):
    if which == 'obj':
        return cv2.cvtColor(cv2.applyColorMap((f * 255).astype(np.uint8), cv2.COLORMAP_INFERNO), cv2.COLOR_BGR2RGB)
    c = np.array([56, 189, 248], np.float32)                   # pusher field: sky blue on black
    return (f[..., None] * c).astype(np.uint8)


def fig10():
    """real-robot panel of Fig. 10 split into a clean base and its curves, each curve pixel with an iteration score"""
    if FIG.endswith('.pdf'):
        tmp = os.path.join(os.path.dirname(OUT), 'fig10')
        subprocess.run(['pdfimages', '-png', '-f', '17', '-l', '17', FIG, tmp], check=True)
        src = tmp + '-000.png'
    else:
        src = FIG
    im = np.asarray(Image.open(src).convert('RGB').crop((815, 26, 1193, 484))).astype(np.float32) / 255
    r, g, b = im[..., 0], im[..., 1], im[..., 2]
    mx, mn = im.max(2), im.min(2)
    sat = (mx - mn) / (mx + 1e-6)
    curve = (b > r + 0.08) & (b > g - 0.02) & (mx > 0.35)
    base = cv2.inpaint((im * 255).astype(np.uint8), cv2.dilate(curve.astype(np.uint8), np.ones((5, 5), np.uint8)), 4, cv2.INPAINT_TELEA)
    score = np.clip((sat - 0.12) / 0.6, 0, 1)                   # pale (early iterations) -> deep blue (optimized)
    # the figure draws every iteration's trajectory, coloured pale -> deep blue by iteration: bin the curve pixels by
    # that colour and fit one x(y) cubic per bin, which gives the trajectory's path through the optimization
    ys, xs = np.where(curve)
    sc = score[ys, xs]
    qs = np.quantile(sc, np.linspace(0, 1, BINS + 1))
    fits = []
    for k in range(BINS):
        m = (sc >= qs[k]) & (sc <= qs[k + 1])
        lo, hi = np.percentile(ys[m], [2, 98])
        fits.append((np.polyfit(ys[m], xs[m], 3), lo, hi))
    return base.astype(np.float32), fits


def arrow(d, x0, y0, x1, y1, col, w=2, head=5, dash=None, phase=0.0):
    if dash:
        L = np.hypot(x1 - x0, y1 - y0); ux, uy = (x1 - x0) / L, (y1 - y0) / L
        s = -dash * 2 + (phase % 1) * dash * 2
        while s < L - head:
            a, e = max(s, 0), min(s + dash, L - head)
            if e > a: d.line((x0 + ux * a, y0 + uy * a, x0 + ux * e, y0 + uy * e), fill=col, width=w)
            s += dash * 2
    else:
        d.line((x0, y0, x1, y1), fill=col, width=w)
    ang = np.arctan2(y1 - y0, x1 - x0)
    d.polygon([(x1, y1), (x1 - head * np.cos(ang - 0.5), y1 - head * np.sin(ang - 0.5)),
               (x1 - head * np.cos(ang + 0.5), y1 - head * np.sin(ang + 0.5))], fill=col)


def title(d, n, t, sub):
    d.ellipse((0, 2, 20, 22), fill=(30, 58, 138))
    d.text((10, 12), str(n), font=font(4, 12), fill=(255, 255, 255), anchor='mm')
    d.text((28, 3), t, font=font(4, 14), fill=INK)
    d.text((0, H - 34), sub[0], font=font(2, 11), fill=MUTED)
    d.text((0, H - 18), sub[1], font=font(2, 11), fill=MUTED)


FIELDS = []


def load_fields(cap):
    """object and pusher fields of every frame; where the pusher is out of view (lifted between pushes) its last
    seen bar is held, so a_t never goes blank"""
    for f in range(N):
        cap.set(cv2.CAP_PROP_POS_FRAMES, f); ok, fr = cap.read()
        FIELDS.append(list(fields(fr)))
    first = next(a for _, a in FIELDS if a.max() > 0)
    held = first
    for e in FIELDS:
        if e[1].max() > 0: held = e[1]
        else: e[1] = held


def phase1(cap, f):
    s_t, a_t = FIELDS[f]
    s_n = FIELDS[min(f + 12, N - 1)][0]
    im = Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(im)
    title(d, 1, 'Convolutional field dynamics', ('3×3 kernels: each cell only feels its neighbours,',
                                                   'the same weights everywhere (translation-equivariant)'))
    FW = 64                                                    # FCN glyph width
    fh = H - 32 - 50
    fw = fh // 2
    gap = (W - 3 * fw - 8 - FW) // 2
    y0 = 32
    x_s, x_a = 0, fw + 8
    x_f = x_a + fw + gap
    x_o = x_f + FW + gap
    for x, fld, which, lab in [(x_s, s_t, 'obj', 'sₜ'), (x_a, a_t, 'act', 'aₜ'), (x_o, s_n, 'obj', 'sₜ₊₁')]:
        th = Image.fromarray(cmap(fld, which)).resize((fw, fh), Image.Resampling.LANCZOS)
        im.paste(th, (x, y0))
        d.text((x + fw / 2, y0 + fh + 4), lab, font=font(3, 12), fill=INK, anchor='mt')
    # FCN block: a little U-Net glyph
    cx, cy = x_f + FW / 2, y0 + fh / 2
    for i, hh in enumerate([0.8, 0.55, 0.32, 0.55, 0.8]):
        bh = fh * hh * 0.5
        bx = x_f + 4 + i * (FW - 8) / 5
        d.rounded_rectangle((bx, cy - bh / 2, bx + (FW - 8) / 5 - 4, cy + bh / 2), 2, fill=(132, 204, 22) if i != 2 else (101, 163, 13))
    d.text((cx, cy + fh * 0.25 + 4), 'FCN', font=font(4, 12), fill=(63, 98, 18), anchor='mt')
    # sliding kernel: raster over a coarse grid of cell positions
    rows, cols = 6, 3
    u = (f % PHASE) / PHASE * rows * cols
    k = int(u); fr = u - k
    rr, cc = k // cols, k % cols
    if rr % 2: cc = cols - 1 - cc                              # serpentine
    ks = fw / 4.2
    kx = (cc + 0.5) / cols * (fw - ks) + ks / 2
    ky = (rr + 0.5) / rows * (fh - ks) + ks / 2
    for x in (x_s, x_a):
        box = (x + kx - ks / 2, y0 + ky - ks / 2, x + kx + ks / 2, y0 + ky + ks / 2)
        d.rectangle(box, outline=(255, 255, 255), width=2)
        for j in (1, 2):
            d.line((box[0] + j * ks / 3, box[1], box[0] + j * ks / 3, box[3]), fill=(255, 255, 255), width=1)
            d.line((box[0], box[1] + j * ks / 3, box[2], box[1] + j * ks / 3), fill=(255, 255, 255), width=1)
    cs = ks / 3
    ob = (x_o + kx - cs / 2, y0 + ky - cs / 2, x_o + kx + cs / 2, y0 + ky + cs / 2)
    d.rectangle((ob[0] - 1, ob[1] - 1, ob[2] + 1, ob[3] + 1), outline=(255, 255, 255), width=2)
    # connectors: kernels -> FCN -> output cell
    col = (148, 163, 184)
    d.line((x_a + kx + ks / 2, y0 + ky, x_f + 1, cy), fill=col, width=1)
    d.line((x_s + kx + ks / 2, y0 + ky, x_a, y0 + ky), fill=col, width=1)
    arrow(d, x_f + FW, cy, ob[0] - 3, y0 + ky, col, w=1, head=5)
    return im


def path(fits, u):
    """trajectory at optimization progress u in [0, 1]: blend of the fitted stages, as (xs, ys) in figure pixels"""
    t = u * (len(fits) - 1)
    k = min(int(t), len(fits) - 2); a = t - k
    (c0, lo0, hi0), (c1, lo1, hi1) = fits[k], fits[k + 1]
    q = np.linspace(0, 1, 80)
    y0 = lo0 + (hi0 - lo0) * q; y1 = lo1 + (hi1 - lo1) * q
    x = (1 - a) * np.polyval(c0, y0) + a * np.polyval(c1, y1)
    return x, (1 - a) * y0 + a * y1


def phase2(base, fits, f):
    p = (f - PHASE) / (N - PHASE)
    lin = np.clip((p - 0.06) / 0.66, 0, 1)
    prog = 1 - (1 - lin) ** 2.2                                 # big steps first, then settling: converging
    im = Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(im)
    title(d, 2, 'Differentiable: plan by gradient', ('gradients of the cost flow back through the FCN and',
                                                      'the rendered pusher to the trajectory (real robot)'))
    ph = H - 32 - 50
    pw = round(ph * base.shape[1] / base.shape[0])
    S = 3                                                       # draw at 3x, then downscale
    sc = ph * S / base.shape[0]
    pic = Image.fromarray(base.astype(np.uint8)).resize((pw * S, ph * S), Image.Resampling.LANCZOS)
    dp = ImageDraw.Draw(pic, 'RGBA')
    for k in range(int(prog * (BINS - 1)) + 1):               # stages already passed: faint white traces
        x, y = path(fits, k / (BINS - 1))
        dp.line([(a * sc, b * sc) for a, b in zip(x, y)], fill=(255, 255, 255, 70 + 20 * k // (BINS - 1)), width=4)
    x, y = path(fits, prog)
    pts = [(a * sc, b * sc) for a, b in zip(x, y)]
    glow = Image.new('RGBA', pic.size, (0, 0, 0, 0))            # current trajectory: bright green with a soft glow
    ImageDraw.Draw(glow).line(pts, fill=(74, 222, 128, 150), width=26)
    pic.paste(glow.filter(ImageFilter.GaussianBlur(8)), (0, 0), glow.filter(ImageFilter.GaussianBlur(8)))
    dp = ImageDraw.Draw(pic, 'RGBA')
    c = (74, 222, 128)
    dp.line(pts, fill=(20, 83, 45, 200), width=12)               # dark rim keeps it crisp on the light tape
    dp.line(pts, fill=c + (255,), width=8)
    (xa, ya), (xb, yb) = pts[-4], pts[-1]
    ang = np.arctan2(yb - ya, xb - xa); hl = 11 * S
    tri = [(xb + 5 * np.cos(ang), yb + 5 * np.sin(ang)), (xb - hl * np.cos(ang - 0.45), yb - hl * np.sin(ang - 0.45)),
           (xb - hl * np.cos(ang + 0.45), yb - hl * np.sin(ang + 0.45))]
    dp.polygon(tri, fill=c + (255,), outline=(20, 83, 45, 220))
    im.paste(pic.resize((pw, ph), Image.Resampling.LANCZOS), (0, 32))
    done = lin >= 1
    lab = 'converged \u2713' if done else 'optimizing\u2026'
    tw = d.textlength(lab, font=font(3, 11))
    d.rounded_rectangle((6, 38, 6 + tw + 18, 58), 9, fill=(220, 252, 231) if done else (255, 255, 255))
    d.text((15, 48), lab, font=font(3, 11), fill=(22, 101, 52) if done else INK, anchor='lm')
    # right column: forward chain with gradient arrows running back, and the cost dropping
    x0 = pw + 18
    cw = 128
    items = ['trajectory', 'pusher field', 'FCN rollout', 'cost (goal EDF)']
    by = 32
    bh = 26
    gy = (ph - 4 * bh) / 3
    ys = [by + i * (bh + gy) for i in range(4)]
    for i, (t, y) in enumerate(zip(items, ys)):
        fill = [(239, 246, 255), (224, 242, 254), (236, 252, 203), (255, 237, 213)][i]
        d.rounded_rectangle((x0, y, x0 + cw, y + bh), 6, fill=fill)
        d.text((x0 + cw / 2, y + bh / 2), t, font=font(3, 12), fill=INK, anchor='mm')
        if i < 3:
            yy0, yy1 = y + bh + 1, ys[i + 1] - 1
            arrow(d, x0 + cw * 0.3, yy0, x0 + cw * 0.3, yy1, (148, 163, 184), w=2, head=5)
            arrow(d, x0 + cw * 0.7, yy1, x0 + cw * 0.7, yy0, (220, 38, 38), w=2, head=6, dash=4, phase=-f / 10)
    d.text((x0 + cw * 0.3 - 6, ys[1] + bh + gy / 2), 'forward', font=font(2, 10), fill=MUTED, anchor='rm')
    d.text((x0 + cw * 0.7 + 7, ys[1] + bh + gy / 2), 'gradient', font=font(3, 10), fill=(220, 38, 38), anchor='lm')
    # cost curve
    x0 = x0 + cw + 64
    cw = W - x0
    py0 = 40
    pyh = 32 + ph - py0 - 18
    d.text((x0, py0 - 4), 'cost', font=font(3, 11), fill=MUTED)
    d.text((x0 + cw, py0 + pyh + 4), 'iterations', font=font(2, 10), fill=MUTED, anchor='rt')
    d.line((x0, py0 + 10, x0, py0 + pyh), fill=(203, 213, 225), width=1)
    d.line((x0, py0 + pyh, x0 + cw, py0 + pyh), fill=(203, 213, 225), width=1)
    curve_pts = []
    for q in np.linspace(0, lin, max(2, int(40 * lin) + 2)):
        c = np.exp(-4 * q) * 0.85 + 0.15
        curve_pts.append((x0 + 2 + (cw - 4) * q, py0 + pyh - 2 - (pyh - 16) * c))
    d.line(curve_pts, fill=(37, 99, 235), width=2)
    d.ellipse((curve_pts[-1][0] - 3, curve_pts[-1][1] - 3, curve_pts[-1][0] + 3, curve_pts[-1][1] + 3), fill=(37, 99, 235))
    return im


def main():
    cap = cv2.VideoCapture(SIM)
    load_fields(cap)
    base, fits = fig10()
    enc = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
                            '-i', '-', '-c:v', 'libx264', '-crf', '14', '-pix_fmt', 'yuv420p', OUT], stdin=subprocess.PIPE)
    for f in range(N):
        if f < PHASE - XF:
            im = phase1(cap, f)
        elif f < PHASE:
            u = (f - PHASE + XF) / XF
            im = Image.blend(phase1(cap, f), phase2(base, fits, PHASE), u)
        elif f >= N - XF:
            u = (f - N + XF) / XF
            im = Image.blend(phase2(base, fits, f), phase1(cap, 0), u)
        else:
            im = phase2(base, fits, f)
        enc.stdin.write(im.convert('RGB').tobytes())
    enc.stdin.close(); enc.wait()


main()
