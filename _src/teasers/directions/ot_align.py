"""The Representation Learning card's sim-and-real alignment clip: a small, real run of the paper's idea (Generalizable
Domain Adaptation for Sim-and-Real Policy Co-Training) in a 2-D latent space, drawn as it trains. 1280x720, 30 fps.

The samples are the paper's own demos: the Stack task's first frames from its project page video demo_dist.mp4
(simulation above, real below), 44 simulated and 25 real demos. A demo's state is where its red cube sits relative
to the green block, measured from the frame (the two cameras differ, so in green-block widths); the simulated demos
spread wider than the real ones, as in the paper. Each point is drawn as its demo's frame. The encoder's input is a
stand-in for the image: features of that state, mixed by an appearance rotation and shifted in the real domain, plus
a domain cue (texture, lighting). One shared encoder f maps it to an 8-D z, drawn in 2-D. Both panels start from the same encoder and train with
behaviour cloning on sim and real data (an action head on z); the right one adds the paper's unbalanced optimal
transport loss on the joint (z, state) cost (the paper uses proprioception as the state; at a demo's first frame the
arm is at home, so here the state is the cube's position), its plan solved by POT's Sinkhorn each step. Left: the
co-training baseline keeps the domains apart. Right: real samples settle onto the matching part of the sim
distribution, the plan's strongest couplings drawn as lines; the sim states real data never covers are left
unmatched rather than forced, which is what the unbalanced relaxation allows.

usage: python3 ot_align.py <demo_dist.mp4> <sim rollout> <real rollout> <out.mp4>, from
https://ot-sim2real.github.io/static/videos/: sim2real/demo_dist.mp4, sim2sim_img/viewpoint/ID/ours.mp4 (its
first task is Stack, in the source domain's look) and sim2real/ours/stack_reset_ours.mp4
(needs POT: pip install pot)
"""
import math, os, subprocess, sys
import cv2
import numpy as np
import warnings
import ot
warnings.filterwarnings('ignore', module='ot')
from PIL import Image, ImageDraw, ImageFont

DEMOS, SIM_ROLL, REAL_ROLL, OUT = sys.argv[1:5]
W, H, FPS, SS = 1280, 720, 30, 2
BG = (250, 250, 250)
INK = (90, 90, 96)
SIM_C, REAL_C = (66, 120, 214), (222, 70, 60)        # RGB, as the paper's t-SNE figure: source blue, target red
FONT = '/System/Library/Fonts/Helvetica.ttc'
rng = np.random.default_rng(0)

# ---------------------------------------------------------------- data
TILE_X = (486, 717)                                   # the Stack column of demo_dist.mp4 (1440x368, six tasks)
TILE_Y = {'sim': (9, 181), 'real': (188, 360)}


def load_demos(path):
    """each distinct demo's frame (the video cycles through them) and its state: the red cube's centre relative to the
    green block's, in green-block widths"""
    cap = cv2.VideoCapture(path)
    out = {d: ([], []) for d in TILE_Y}
    seen = {d: [] for d in TILE_Y}
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        for d, (y0, y1) in TILE_Y.items():
            t = frame[y0:y1, TILE_X[0]:TILE_X[1]]
            hsv = cv2.cvtColor(t, cv2.COLOR_BGR2HSV).astype(int)
            h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
            blobs = []
            for m in ((((h < 8) | (h > 165)) & (s > 90) & (v > 60)), ((h > 40) & (h < 85) & (s > 60) & (v > 40))):
                n, _, st, cen = cv2.connectedComponentsWithStats(m.astype(np.uint8))
                k = 1 + np.argmax(st[1:, 4])
                blobs.append((cen[k], st[k, 2]))
            (rc, _), (gc, gw) = blobs
            if any(abs(rc - q).max() <= 1.5 for q in seen[d]):
                continue
            seen[d].append(rc)
            out[d][0].append((rc - gc) / gw)
            out[d][1].append(t.copy())
    return {d: (np.array(q), th) for d, (q, th) in out.items()}


DEMO = load_demos(DEMOS)
Q_ALL = np.concatenate([DEMO['sim'][0], DEMO['real'][0]])
QM, QS = Q_ALL.mean(0), Q_ALL.std(0)


LEVELS = np.linspace(0, 1, 5)                         # the points of each demo along its execution: progress 0..1

# the two rollouts' frames at a given progress: (progress, seconds) at start, reach, grasp, lift, place, done
SIM_T = [(0, 0.0), (0.3, 0.4), (0.45, 0.6), (0.6, 0.8), (0.85, 0.92), (1, 0.98)]
REAL_T = [(0, 0.0), (0.3, 1.5), (0.45, 2.5), (0.6, 4.0), (0.85, 6.0), (1, 6.8)]
REAL_CROP = (600, 230, 1620, 850)                     # x0, y0, x1, y1: the workspace, clear of the captions


def frame_at(path, anchors, s, crop=None, top=False):
    t = np.interp(s, [a for a, _ in anchors], [b for _, b in anchors])
    cap = cv2.VideoCapture(path)
    k = int(round(t * cap.get(cv2.CAP_PROP_FPS)))
    f = None
    for _ in range(k + 1):                                # read through: seeking is unreliable in these files
        ok, g = cap.read()
        if not ok:
            break
        f = g
    if crop:
        f = f[crop[1]:crop[3], crop[0]:crop[2]]
    h, w = f.shape[:2]                                    # to the callouts' 112:68
    cw = min(w, int(h * 112 / 68)); ch = int(cw * 68 / 112)
    y0 = 0 if top else (h - ch) // 2                      # the sim view keeps its top, where the stack ends up
    return f[y0:y0 + ch, (w - cw) // 2:(w - cw) // 2 + cw]


def feats(q):
    s, x, y = q[:, 0], q[:, 1], q[:, 2]
    return np.stack([s, x, y, np.sin(1.5 * s), x * y, s * x], 1)


def action(q):
    s, x, y = q[:, 0], q[:, 1], q[:, 2]
    p = (s + 1) / 2 * math.pi                             # the action follows the progress; the cube nudges it
    return np.stack([np.cos(p) + 0.15 * x, np.sin(p) - 0.1 * y], 1)


th = math.radians(85)
MIX = np.zeros((6, 6))
for b, sg in ((0, 1), (2, -1), (4, 1)):
    MIX[b:b + 2, b:b + 2] = [[math.cos(sg * th), -math.sin(sg * th)], [math.sin(sg * th), math.cos(sg * th)]]


def domain(d, copies, jitter):
    """encoder inputs, states and actions for a domain's demos: each demo repeated, its state jittered a little (the
    later frames of a demo stay near its start), and once exactly, for drawing"""
    xy = (DEMO[d][0] - QM) / QS
    q0 = np.concatenate([np.concatenate([np.full((len(xy), 1), 2 * l - 1), xy], 1) for l in LEVELS])   # demo x level
    q = np.concatenate([q0] + [q0 + rng.normal(0, jitter, q0.shape) for _ in range(copies)])
    f = feats(q)
    if d == 'real':
        f = f @ MIX.T * 1.25 + 0.4                        # appearance: features mixed and shifted
    cue = rng.normal([-2.0, 1.0] if d == 'real' else [2.0, 0.0], 0.15, (len(q), 2))   # texture / lighting
    o = np.concatenate([f + rng.normal(0, 0.03, f.shape), cue], 1)
    return o, q, action(q), len(q0)   # the first len(q0) rows: every demo at every level, as drawn


O_SIM, X_SIM, A_SIM, N_SIM = domain('sim', 8, 0.08)
O_REAL, X_REAL, A_REAL, N_REAL = domain('real', 2, 0.08)
print(len(DEMO['sim'][0]), 'sim demos,', len(DEMO['real'][0]), 'real demos;', len(LEVELS), 'points each')

# ---------------------------------------------------------------- model: encoder o -> z, action head z -> a
ZD = 8   # latent size; drawn through a fixed 2-D PCA projection of each run's final latent
def init():
    g = np.random.default_rng(1)
    return {'W1': g.normal(0, 0.6, (8, 32)), 'b1': np.zeros(32), 'W2': g.normal(0, 0.35, (32, ZD)), 'b2': np.zeros(ZD),
            'V1': g.normal(0, 0.5, (ZD, 32)), 'c1': np.zeros(32), 'V2': g.normal(0, 0.2, (32, 2)), 'c2': np.zeros(2)}


def encode(p, o):
    h = np.tanh(o @ p['W1'] + p['b1'])
    return h @ p['W2'] + p['b2'], h


def head(p, z):
    g = np.tanh(z @ p['V1'] + p['c1'])
    return g @ p['V2'] + p['c2'], g


STATE_W = np.array([4.0, 1.0, 1.0])                   # progress counts more than the cube's position


def uot_plan(zs, xs, zt, xt, a1=1.0, a2=4.0):
    C = a1 * ot.dist(zs, zt) + a2 * ot.dist(xs * STATE_W, xt * STATE_W)
    scale = C.max()
    P = ot.unbalanced.sinkhorn_unbalanced(np.full(len(zs), 1 / len(zs)), np.full(len(zt), 1 / len(zt)), C / scale,
                                          reg=0.03, reg_m=0.3, method='sinkhorn_stabilized', numItermax=2000)
    return P, a1


def step_grads(p, use_ot, bs=192):
    i = rng.choice(len(O_SIM), bs, replace=False)
    o = np.concatenate([O_SIM[i], O_REAL]); a = np.concatenate([A_SIM[i], A_REAL])
    w = np.concatenate([np.full(bs, 1.0), np.full(len(O_REAL), 3.0 * 48 / len(O_REAL) * 3)])   # the real demos weighted up, as co-training does
    z, h = encode(p, o)
    ah, g = head(p, z)
    err = (ah - a) * w[:, None] / w.sum()
    G = {'V2': g.T @ err, 'c2': err.sum(0)}
    dg = err @ p['V2'].T * (1 - g ** 2)
    G['V1'], G['c1'] = z.T @ dg, dg.sum(0)
    dz = dg @ p['V1'].T + 2e-3 * z / len(z)                # a little weight on |z| keeps the scale put
    loss_ot = 0.0
    if use_ot:
        zs, zt = z[:bs], z[bs:]
        P, a1 = uot_plan(zs, X_SIM[i], zt, X_REAL)
        lam = 12.0
        diff = zs[:, None, :] - zt[None, :, :]
        dz[:bs] += lam * 2 * a1 * (P[:, :, None] * diff).sum(1)
        dz[bs:] -= lam * 2 * a1 * (P[:, :, None] * diff).sum(0)
        loss_ot = float((P * (diff ** 2).sum(2)).sum())
    G['W2'], G['b2'] = h.T @ dz, dz.sum(0)
    dh = dz @ p['W2'].T * (1 - h ** 2)
    G['W1'], G['b1'] = o.T @ dh, dh.sum(0)
    return G, loss_ot


def train(use_ot, steps=500, lr=0.01):
    p = init()
    m = {k: np.zeros_like(v) for k, v in p.items()}
    v = {k: np.zeros_like(x) for k, x in p.items()}
    snaps, losses = [], []
    for t in range(steps + 1):
        snaps.append((encode(p, O_SIM[:N_SIM])[0], encode(p, O_REAL[:N_REAL])[0]))   # the demos as they are
        if t == steps:
            break
        G, l = step_grads(p, use_ot)
        losses.append(l)
        for k in p:   # Adam
            m[k] = 0.9 * m[k] + 0.1 * G[k]
            v[k] = 0.999 * v[k] + 0.001 * G[k] ** 2
            p[k] -= lr * (m[k] / (1 - 0.9 ** (t + 1))) / (np.sqrt(v[k] / (1 - 0.999 ** (t + 1))) + 1e-8)
    return snaps, losses


def ease(u):
    u = min(max(u, 0), 1)
    return u * u * (3 - 2 * u)


SN_CO, _ = train(False)
SN_OT, LOSS = train(True)


def basis(zs, zt):
    """a 2-D view of the latent: across, the direction from the sim mean to the real mean (where the domains differ
    most), up, the main spread of the rest"""
    allz = np.concatenate([zs, zt])
    mu = allz.mean(0)
    d = zt.mean(0) - zs.mean(0)
    d /= np.linalg.norm(d)
    rest = (allz - mu) - np.outer((allz - mu) @ d, d)
    _, _, vt = np.linalg.svd(rest, full_matrices=False)
    return mu, np.stack([d, vt[0]], 1)


def pca(zs, zt):
    """the main spread, turned in its plane so progress runs top (start) to bottom (end), as the callouts do"""
    allz = np.concatenate([zs, zt])
    mu = allz.mean(0)
    _, _, vt = np.linalg.svd(allz - mu, full_matrices=False)
    B = vt[:2].T
    Y = (allz - mu) @ B
    prog = np.concatenate([X_SIM[:N_SIM, 0], X_REAL[:N_REAL, 0]])
    g = np.linalg.lstsq(Y, prog - prog.mean(), rcond=None)[0]   # the direction progress grows along
    a = math.atan2(g[1], g[0]) + math.pi / 2                    # turn it to point down (y up is the screen's top)
    R = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
    return mu, B @ R


def project2(sn):
    """keep the latent for the plan, add a 2-D view of it for drawing: the first step's view (across, where the
    domains differ; the same for both runs, which share their start) turning into the last step's main spread"""
    mu0, B0 = basis(*sn[0])
    mu1, B1 = pca(*sn[-1])
    B1 = B1 * np.sign((B0 * B1).sum(0))
    out = []
    for k, (zs_, zt_) in enumerate(sn):
        u = ease(k / (len(sn) - 1) * 1.6)
        B, _ = np.linalg.qr(B0 * (1 - u) + B1 * u)
        B = B * np.sign((B * (B0 * (1 - u) + B1 * u)).sum(0))
        mu = mu0 * (1 - u) + mu1 * u
        out.append((zs_, zt_, (zs_ - mu) @ B, (zt_ - mu) @ B))
    return out


def gap(sn):
    """how far real samples sit from sim ones: the mean distance to the nearest sim sample, over the sim spread"""
    zs, zt = sn[-1]
    return float(np.sqrt(ot.dist(zt, zs)).min(1).mean() / np.sqrt(((zs - zs.mean(0)) ** 2).sum(1)).mean())


print('real-to-sim gap: co-training %.3f, OT %.3f' % (gap(SN_CO), gap(SN_OT)))
SN_CO, SN_OT = project2(SN_CO), project2(SN_OT)
STEPS = len(SN_OT) - 1
print('trained', STEPS, 'steps; final OT loss', LOSS[-1])

# ---------------------------------------------------------------- drawing
T_HOLD0, T_TRAIN, T_END = 1.2, 7.0, 10.5
font = ImageFont.truetype(FONT, 30 * SS)
font_s = ImageFont.truetype(FONT, 24 * SS)
PANELS = [((40, 70, 580, 560), 'co-training', SN_CO, False), ((660, 70, 580, 560), 'OT alignment (ours)', SN_OT, True)]


def view(zs, zt):
    allz = np.concatenate([zs, zt])
    lo, hi = allz.min(0), allz.max(0)
    c, span = (lo + hi) / 2, (hi - lo).max() * 1.1 + 1e-6
    return c, span


views = {id(sn): [view(s[2], s[3]) for s in sn] for _, _, sn, _ in PANELS}
for k, vs in views.items():   # smooth the framing so the camera glides rather than jumps
    c = np.array([v[0] for v in vs]); s = np.array([v[1] for v in vs])
    for i in range(1, len(vs)):
        c[i] = 0.9 * c[i - 1] + 0.1 * c[i]; s[i] = 0.9 * s[i - 1] + 0.1 * s[i]
    views[k] = list(zip(c, s))


def lerp_snap(sn, f):
    i = min(int(f), len(sn) - 2); u = f - i
    return [a * (1 - u) + b * u for a, b in zip(sn[i], sn[i + 1])]


TW, TH, BD = 112, 68, 3                                # a callout's demo frame and its domain-coloured border
CROP = (22, 4, 214, 120)                               # x0, y0, x1, y1 in a tile: the table area with the blocks
SIDE = TW + 2 * BD + 26                                # callout columns either side of a panel's points
CALL_Y = (0.17, 0.5, 0.83)                             # the callouts' rows, as fractions of the panel height


def to_px(z, rect, c, span):
    x, y, w, h = rect
    x, w = x + SIDE, w - 2 * SIDE                          # the points sit between the callout columns
    sc = min(w, h - 40) / span
    return np.stack([x + w / 2 + (z[:, 0] - c[0]) * sc, y + h / 2 - (z[:, 1] - c[1]) * sc], 1) * SS


CALL_LEVELS = (0, 2, 4)                                # callouts at the start, mid-way (grasping) and the end


def pick_pairs():
    """for each callout level, the real demo nearest the middle of the real cube positions at that level, and the
    sim point nearest it in state; with the two rollouts' frames at that progress"""
    qr, qs = X_REAL[:N_REAL], X_SIM[:N_SIM]
    nr = len(DEMO['real'][0])
    centre = int(np.argmin(((qr[:nr, 1:] - qr[:nr, 1:].mean(0)) ** 2).sum(1)))
    out = []
    for l in CALL_LEVELS:
        j = l * nr + centre
        i = int(np.argmin(((qs - qr[j]) ** 2).sum(1)))
        out.append((i, j, framed(frame_at(SIM_ROLL, SIM_T, LEVELS[l], top=True), SIM_C),
                    framed(frame_at(REAL_ROLL, REAL_T, LEVELS[l], REAL_CROP), REAL_C)))
    return out


def framed(img, col):
    t = np.empty(((TH + 2 * BD) * SS, (TW + 2 * BD) * SS, 3), np.uint8)
    t[:] = col[::-1]
    t[BD * SS:(BD + TH) * SS, BD * SS:(BD + TW) * SS] = cv2.resize(img, (TW * SS, TH * SS), interpolation=cv2.INTER_AREA)
    return t


PAIRS = pick_pairs()
DRAW_ORDER = np.random.default_rng(5).permutation(N_SIM + N_REAL)


def P4(p):
    return int(round(p[0] * 4)), int(round(p[1] * 4))


def paste(img, t, c):
    h, w = t.shape[:2]
    x0, y0 = int(round(c[0] - w / 2)), int(round(c[1] - h / 2))
    X0, Y0, X1, Y1 = max(x0, 0), max(y0, 0), min(x0 + w, img.shape[1]), min(y0 + h, img.shape[0])
    if X1 > X0 and Y1 > Y0:
        img[Y0:Y1, X0:X1] = t[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0]


enc = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                        '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p', OUT],
                       stdin=subprocess.PIPE)
n_frames = round(T_END * FPS)
for fi in range(n_frames):
    t = fi / FPS
    u = ease((t - T_HOLD0) / T_TRAIN) if t > T_HOLD0 else 0.0
    f = STEPS * (u ** 1.6)                                       # early steps move most: give them more time
    img = np.full((H * SS, W * SS, 3), BG[::-1], np.uint8)
    full = img
    for rect, title, sn, is_ot in PANELS:
        img = np.full_like(full, BG[::-1])   # each panel drawn on its own, then cut to its rectangle
        zs, zt, ys, yt = lerp_snap(sn, f)
        vs = views[id(sn)]
        i = min(int(f), len(vs) - 2); w_ = f - i
        c = vs[i][0] * (1 - w_) + vs[i + 1][0] * w_
        span = vs[i][1] * (1 - w_) + vs[i + 1][1] * w_
        ps, pt = to_px(ys, rect, c, span), to_px(yt, rect, c, span)
        if is_ot and u > 0.02:   # the plan's strongest coupling for each real demo
            P, _ = uot_plan(zs, X_SIM[:N_SIM], zt, X_REAL[:N_REAL])
            P = P / P.max()
            a = ease((t - T_HOLD0) / 1.0)
            for j in range(len(zt)):
                i_ = int(np.argmax(P[:, j]))
                s_ = min(1.0, P[i_, j] * 1.5) * a
                col = tuple(int(BG[k] + (175 - BG[k]) * s_) for k in range(3))
                cv2.line(img, P4(ps[i_]), P4(pt[j]), col[::-1], 1 * SS, cv2.LINE_AA, 2)
        # callouts: a sim demo's frame on the left, the real demo nearest it in state on the right, a line to each point
        x, y, w, h = rect
        for row, (i_, j, th_s, th_r) in enumerate(PAIRS):
            cy = (y + h * CALL_Y[row]) * SS
            for q, side, th_, col in ((ps[i_], 0, th_s, SIM_C), (pt[j], 1, th_r, REAL_C)):
                cx = (x + (TW / 2 + BD + 4 if side == 0 else w - TW / 2 - BD - 4)) * SS
                ex = cx + (1 if side == 0 else -1) * (TW / 2 + BD) * SS
                cv2.line(img, P4((ex, cy)), P4(q), tuple(int(v * 0.8) for v in col[::-1]), 2 * SS, cv2.LINE_AA, 2)
                paste(img, th_, (cx, cy))
        for k in DRAW_ORDER:                               # sim and real interleaved, so neither hides the other
            if k < len(ps):
                cv2.circle(img, P4(ps[k]), int(4.0 * SS * 4), SIM_C[::-1], -1, cv2.LINE_AA, 2)
            else:
                q = pt[k - len(ps)]
                cv2.circle(img, P4(q), int(5.6 * SS * 4), (255, 255, 255), -1, cv2.LINE_AA, 2)
                cv2.circle(img, P4(q), int(4.4 * SS * 4), REAL_C[::-1], -1, cv2.LINE_AA, 2)
        for i_, j, _, _ in PAIRS:   # the called-out points ringed
            cv2.circle(img, P4(ps[i_]), int(8 * SS * 4), (40, 40, 40), 2 * SS, cv2.LINE_AA, 2)
            cv2.circle(img, P4(pt[j]), int(10 * SS * 4), (40, 40, 40), 2 * SS, cv2.LINE_AA, 2)
        x, y, w, h = (v * SS for v in rect)
        full[y:y + h, x:x + w] = img[y:y + h, x:x + w]
    img = full
    out = Image.fromarray(img[..., ::-1])
    d = ImageDraw.Draw(out)
    for rect, title, _, _ in PANELS:
        x, y, w, h = rect
        tw = d.textlength(title, font=font)
        d.text(((x + w / 2) * SS - tw / 2, 18 * SS), title, font=font, fill=INK)
    # legend, bottom centre
    lx, ly = W // 2 - 110, H - 50
    for col, name, r in ((SIM_C, 'sim', 5), (REAL_C, 'real', 7)):
        d.ellipse([(lx - r) * SS, (ly + 16 - r) * SS, (lx + r) * SS, (ly + 16 + r) * SS], fill=col)
        d.text(((lx + 14) * SS, ly * SS + 2 * SS), name, font=font_s, fill=INK)
        lx += 130
    d.line([(W // 2) * SS, 90 * SS, (W // 2) * SS, (H - 80) * SS], fill=(225, 225, 228), width=2 * SS)
    frame = np.asarray(out.resize((W, H), Image.Resampling.LANCZOS))
    enc.stdin.write(frame.tobytes())
enc.stdin.close()
enc.wait()
print(OUT, n_frames, 'frames')
