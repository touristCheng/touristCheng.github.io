"""Learning-to-place animation for the regrasp teaser: the support's partial point cloud (blue) and the object's (green)
under a slowly orbiting camera. For each support/object pair, candidate placement poses appear, the stability check
keeps the stable ones (green) and drops the unstable ones (red, falling away), and the pose used on the robot stays.

The poses and their stable / unstable labels are the dataset's simulator annotations (test split), not network outputs.

usage: python3 place_anim.py <dataset dir> <fonts dir> <out.mp4> <w> <h> <seconds>
       python3 place_anim.py <dataset dir> <fonts dir> --sheet <out.png>     (candidate stable poses, to fill PAIRS)
"""
import json, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

DS, FONTS = sys.argv[1], sys.argv[2]

# (pair in test_data, label, chosen stable pose index, stable indices shown, unstable indices shown)
PAIRS = [
    ('mug301-spoon101', 'Spoon \u2192 mug', 31, [0, 6, 23], [3, 12, 16, 18]),
    ('bowl102-spoon101', 'Spoon \u2192 bowl', 3, [11, 28, 36], [0, 4, 10, 14]),
    ('box106-wrench104', 'Wrench \u2192 box', 10, [25, 32, 35], [0, 4, 11, 13]),
]
ELEV = {'bowl102-spoon101': 42, 'box106-wrench104': 32}   # camera elevation per pair (default 27)
BG = np.array([248, 250, 252], np.float32)
SUP = np.array([59, 130, 246], np.float32)
GREEN = np.array([22, 163, 74], np.float32)
RED = np.array([220, 38, 38], np.float32)
GRAY = np.array([148, 163, 184], np.float32)
SS = 2                                     # supersampling


def ply(p):
    b = open(p, 'rb').read()
    i = b.index(b'end_header\n') + 11
    n = int([l for l in b[:i].decode().split('\n') if l.startswith('element vertex')][0].split()[-1])
    a = np.frombuffer(b[i:i + n * 27], dtype=[('x', '<f8'), ('y', '<f8'), ('z', '<f8'), ('r', 'u1'), ('g', 'u1'), ('b', 'u1')])
    return np.stack([a['x'], a['y'], a['z']], 1)


def cloud(rel, keep):
    P = np.concatenate([ply(f'{DS}/{rel[2:-4]}.v{v:04d}.ply') for v in range(4)])
    return P[np.random.default_rng(0).permutation(len(P))[:keep]]


def load(pair):
    E = json.load(open(f'{DS}/test_data/{pair}.json'))
    return E, cloud(E[0]['sup_init_path'], 5000), cloud(E[0]['obj_init_path'], 2200)


def apply(T, P):
    T = np.asarray(T)
    return P @ T[:3, :3].T + T[:3, 3]


class Camera:
    def __init__(self, center, dist, az, el, w, h, fov=32):
        self.c, self.w, self.h = np.asarray(center, float), w * SS, h * SS
        a, e = np.radians(az), np.radians(el)
        self.eye = self.c + dist * np.array([np.cos(e) * np.cos(a), np.cos(e) * np.sin(a), np.sin(e)])
        f = self.c - self.eye; f /= np.linalg.norm(f)
        r = np.cross(f, [0, 0, 1]); r /= np.linalg.norm(r)
        u = np.cross(r, f)
        self.R = np.stack([r, u, f])
        self.fpx = 0.5 * self.h / np.tan(np.radians(fov) / 2)
        self.dist = dist

    def project(self, P):
        q = (P - self.eye) @ self.R.T
        z = q[:, 2]
        return self.w / 2 + self.fpx * q[:, 0] / z, self.h / 2 - self.fpx * q[:, 1] / z, z


def _splat(cam, P, col, depth_ref, radius):
    x, y, z = cam.project(P)
    o = np.argsort(-z)
    x, y, z, col = x[o], y[o], z[o], col[o]
    r = radius * SS
    rr = int(np.ceil(r))
    xi, yi = np.round(x).astype(int), np.round(y).astype(int)
    for dx in range(-rr, rr + 1):
        for dy in range(-rr, rr + 1):
            if dx * dx + dy * dy > r * r: continue
            X, Y = xi + dx, yi + dy
            m = (X >= 0) & (X < cam.w) & (Y >= 0) & (Y < cam.h)
            yield X[m], Y[m], z[m], col[m]


def shade(cam, P, rgb, ext):
    """depth cue against the scene's own depth range: nearer points brighter"""
    _, _, z = cam.project(P)
    d = np.clip((z - (cam.dist - ext)) / (2 * ext), 0, 1)
    return np.repeat(rgb[None], len(P), 0) * (1.1 - 0.34 * d[:, None])


def render(cam, opaque, ghosts, ext, radius=1.8):
    """opaque: [(P, rgb)], ghosts: [(P, rgb, alpha)], drawn with alpha over whatever is behind them."""
    img = np.repeat(np.repeat(BG[None, None], cam.h, 0), cam.w, 1).copy()
    zb = np.full((cam.h, cam.w), np.inf)
    for P, rgb in opaque:
        for X, Y, z, c in _splat(cam, P, shade(cam, P, rgb, ext), None, radius):
            nearer = z < zb[Y, X]
            img[Y[nearer], X[nearer]] = c[nearer]; zb[Y[nearer], X[nearer]] = z[nearer]
    if ghosts:
        gi = np.zeros_like(img); ga = np.zeros((cam.h, cam.w)); gz = np.full((cam.h, cam.w), np.inf)
        for P, rgb, a in ghosts:
            if a <= 0.01: continue
            for X, Y, z, c in _splat(cam, P, shade(cam, P, rgb, ext), None, radius):
                nearer = z < gz[Y, X]
                X, Y = X[nearer], Y[nearer]
                gi[Y, X] = c[nearer]; ga[Y, X] = a; gz[Y, X] = z[nearer]
        vis = (ga > 0) & (gz < zb)
        img[vis] = img[vis] * (1 - ga[vis, None]) + gi[vis] * ga[vis, None]
    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    return im.resize((cam.w // SS, cam.h // SS), Image.Resampling.LANCZOS)


def view(S):
    lo, hi = S.min(0), S.max(0)
    c = (lo + hi) / 2
    return c + [0, 0, -0.01], 3.6 * max(hi[0] - lo[0], hi[1] - lo[1], 0.17)


def sheet(out):
    rows = []
    for pair, *_ in PAIRS:
        E, S, O = load(pair)
        c, dist = view(S)
        cand = [i for i, e in enumerate(E) if e['stable'] == 1 and e['support_contact'] and not e['plane_contact']][:16]
        uns = [i for i, e in enumerate(E) if e['stable'] == 0][:8]
        tiles = []
        for i in cand + uns:
            im = render(Camera(c, dist, -60, 28, 200, 150), [(S, SUP), (apply(E[i]['transform'], O), GREEN if E[i]['stable'] else RED)], [], dist * 0.12)
            ImageDraw.Draw(im).text((4, 4), f'{pair} {i}', fill=(0, 0, 0))
            tiles.append(im)
        row = Image.new('RGB', (200 * 12, 150 * 2), 'white')
        for k, im in enumerate(tiles): row.paste(im, (200 * (k % 12), 150 * (k // 12)))
        rows.append(row)
    o = Image.new('RGB', (rows[0].width, sum(r.height for r in rows)), 'white')
    for k, r in enumerate(rows): o.paste(r, (0, r.height * k))
    o.save(out)


def ease(t): t = min(max(t, 0.0), 1.0); return t * t * (3 - 2 * t)
def ramp(t, a, b): return ease((t - a) / (b - a))
def lerp(a, b, u): return a + (b - a) * u


def font(k, size): return ImageFont.truetype(f'{FONTS}/inter_{k}.ttf', size)   # 1..4 = Medium, SemiBold, Bold, ExtraBold


STEPS = ['Propose poses', 'Check stability', 'Keep stable']


def overlay(im, label, stage, fade):
    """pair label at the top left, step chips along the bottom with the current one lit"""
    d = ImageDraw.Draw(im)
    f = font(4, 15)
    w = d.textlength(label, font=f)
    d.rounded_rectangle((12, 12, 12 + w + 20, 40), 14, fill=(255, 255, 255), outline=(203, 213, 225), width=1)
    d.text((22, 17), label, font=f, fill=(17, 24, 39))
    fc = font(3, 13)
    widths = [d.textlength(f'{k + 1}  {t}', font=fc) + 22 for k, t in enumerate(STEPS)]
    gap = 22
    x = (im.width - sum(widths) - gap * (len(STEPS) - 1)) / 2
    y = im.height - 38
    for k, (t, w) in enumerate(zip(STEPS, widths)):
        on = k == stage
        col = [(100, 116, 139), (234, 88, 12), (22, 163, 74)][k] if on else (148, 163, 184)
        d.rounded_rectangle((x, y, x + w, y + 26), 13, fill=(255, 255, 255) if not on else tuple(int(lerp(255, c, 0.12)) for c in col),
                            outline=col, width=2 if on else 1)
        d.text((x + 11, y + 5), f'{k + 1}  {t}', font=fc, fill=col if on else (148, 163, 184))
        if k < len(STEPS) - 1:
            ax = x + w + 6
            d.line((ax, y + 13, ax + gap - 12, y + 13), fill=(203, 213, 225), width=2)
            d.polygon([(ax + gap - 10, y + 13), (ax + gap - 15, y + 9), (ax + gap - 15, y + 17)], fill=(203, 213, 225))
        x += w + gap
    if fade > 0:
        im = Image.blend(im, Image.new('RGB', im.size, tuple(int(v) for v in BG)), fade)
    return im


def animate(out, W, H, seconds, fps=30):
    n_seg = round(seconds * fps / len(PAIRS))
    enc = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(fps),
                            '-i', '-', '-c:v', 'libx264', '-crf', '14', '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
    for pair, label, chosen, stab, unst in PAIRS:
        E, S, O = load(pair)
        c, dist = view(S)
        cands = [chosen] + stab + unst
        order = np.random.default_rng(3).permutation(len(cands))          # appearance order
        placed = {i: apply(E[i]['transform'], O) for i in cands}
        allp = np.concatenate([S] + list(placed.values()))
        lo, hi = allp.min(0), allp.max(0)
        c = (lo + hi) / 2
        dist = 0.5 * np.linalg.norm(hi - lo) / 0.37              # bounding sphere fits the 30 deg view with a margin
        for f in range(n_seg):
            t = f / n_seg
            cam = Camera(c, dist, -80 + 45 * t, ELEV.get(pair, 27), W, H - 44, fov=30)
            opaque, ghosts = [(S, SUP)], []
            for k, i in enumerate(cands):
                appear = ramp(t, 0.03 + 0.022 * order[k], 0.08 + 0.022 * order[k])
                judge = ramp(t, 0.34, 0.42)
                good = E[i]['stable'] == 1
                rgb = lerp(GRAY, GREEN if good else RED, judge)
                P = placed[i]
                a = appear
                if not good:
                    fall = ramp(t, 0.48, 0.66)
                    P = P + [0, 0, -0.03 * fall]
                    a *= 1 - fall
                elif i != chosen:
                    a *= 1 - 0.72 * ramp(t, 0.66, 0.80)
                if i == chosen and a >= 0.999: opaque.append((P, rgb))
                else: ghosts.append((P, rgb, a))
            frame = Image.new('RGB', (W, H), tuple(int(v) for v in BG))
            frame.paste(render(cam, opaque, ghosts, dist * 0.12), (0, 0))
            stage = 0 if t < 0.34 else 1 if t < 0.64 else 2
            fade = max(ramp(t, 0.955, 1.0), 1 - ramp(t, 0.0, 0.04))
            enc.stdin.write(overlay(frame, label, stage, fade).tobytes())
    enc.stdin.close(); enc.wait()


if __name__ == '__main__':
    if sys.argv[3] == '--sheet':
        sheet(sys.argv[4])
    else:
        animate(sys.argv[3], int(sys.argv[4]), int(sys.argv[5]), float(sys.argv[6]))
