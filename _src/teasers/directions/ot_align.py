"""The Representation Learning card's sim-and-real alignment clip: a small, real run of the paper's method (Generalizable
Domain Adaptation for Sim-and-Real Policy Co-Training, arXiv 2509.18631), its latent drawn with t-SNE as it trains, after
the paper's Fig. 4(a): each demo is a strand; co-training keeps the sim and real strands apart, OT alignment lays each
real strand along the sim demos that pass through the same states. 1280x720, 30 fps.

Demos: the Stack task's first frames on the project page (demo_dist.mp4; simulation above, real below) give where the red
cube sits relative to the green block, 43-44 simulated and 25 real layouts, in green-block widths. The rest is made up to stand in
for data the page does not have: the simulated layouts are resampled to 1000 (the paper too has far more simulated
demos), each demo is a scripted pick-and-place path to its layout, each real one with its own style (arc, height, speed)
and each simulated one with a real demo's style, slightly changed, as MimicGen makes them. The state x is the
end-effector position and gripper. The observation is a random nonlinear picture of the scene, through a different random
view, and shifted, in the real domain.

Training is the paper's: one encoder o -> z, a head (z, x) -> action trained by behaviour cloning on both domains
(co-training ratio 0.9), and on the right also the unbalanced OT loss, its cost |z - z'|^2 + |x - x'|^2 on batches drawn from
demo pairs close in DTW distance, near the DTW-matched steps. Both panels start from the same encoder. The t-SNE of each
training snapshot starts from its neighbour's, back from the end for OT and on from the shared start for co-training.

usage: python3 ot_align.py <demo_dist.mp4> <sim rollout> <real rollout> <out.mp4>, from
https://ot-sim2real.github.io/static/videos/: sim2real/demo_dist.mp4, sim2sim_img/viewpoint/ID/ours.mp4 (its
first task is Stack, in the source domain's look) and sim2real/ours/stack_reset_ours.mp4. About 3 min.
"""
import math, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import cv2
import numba
import numpy as np
import torch
from PIL import Image, ImageDraw, ImageFont
from scipy.interpolate import PchipInterpolator
from scipy.optimize import linear_sum_assignment

DEMOS, SIM_ROLL, REAL_ROLL, OUT = sys.argv[1:5]
W, H, FPS, SS = 1280, 720, 30, 2
BG = (250, 250, 250)
INK = (90, 90, 96)
SIM_C, REAL_C = (66, 120, 214), (222, 70, 60)        # RGB, as the paper's t-SNE figure: source blue, target red
FONT = '/System/Library/Fonts/Helvetica.ttc'
DEV = 'mps' if torch.backends.mps.is_available() else 'cpu'
torch.set_num_threads(3)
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


D = {d: q for d, (q, _) in load_demos(DEMOS).items()}
print(len(D['sim']), 'sim and', len(D['real']), 'real layouts measured')
STD = np.concatenate([D['sim'], D['real']]).std(0)
CUBE = {d: D[d] / STD for d in ('sim', 'real')}
N_SIM, T, STYLE = 1000, 150, 2.0                      # simulated demos, steps in a demo, how much demos' styles differ
extra = N_SIM - len(CUBE['sim'])
CUBE['sim'] = np.concatenate([CUBE['sim'], CUBE['sim'][rng.integers(len(CUBE['sim']), size=extra)] + rng.normal(0, 0.3, (extra, 2))])
STY = {'real': rng.normal(0, 1, (len(CUBE['real']), 5))}
STY['sim'] = STY['real'][rng.integers(len(CUBE['real']), size=N_SIM)] + rng.normal(0, 0.03, (N_SIM, 5))
MID = np.concatenate([CUBE['sim'], CUBE['real']]).mean(0)


def demo(c, style):
    """a pick-and-place path, T steps at an even pace: end effector (3), gripper (1 open), cube (3); the green block at 0"""
    a, b, h1, h2, sp = style * STYLE
    c3 = np.r_[c, 0.0]
    home = np.r_[MID * 0.5 + [a, b], 2.4 + 0.5 * h1]
    above = np.r_[c + [0.35 * a, 0.35 * b], 1.1 + 0.4 * h1]
    lift = np.r_[c + [-0.3 * b, 0.3 * a], 1.3 + 0.6 * h2]
    carry = np.r_[c / 2 + [-0.8 * b, 0.8 * a], 1.8 + 0.7 * h2]
    over, place = np.r_[0.3 * a, 0.3 * b, 1.3 + 0.4 * h1], np.r_[0, 0, 0.5]
    away = np.r_[0.7 * b, -0.7 * a, 1.7 + 0.5 * h1]
    way = np.array([home, (home + above) / 2 + [0.4 * b, -0.4 * a, 0.1], above, c3, lift, carry, over, place, away])
    along = np.r_[0, np.cumsum(np.sqrt((np.diff(way, axis=0) ** 2).sum(1)))]
    u = np.linspace(0, 1, T) ** math.exp(0.15 * sp) * along[-1]
    p = PchipInterpolator(along, way)(u)
    grip = 1 - np.clip((u - along[3] + 0.1) / 0.3, 0, 1) + np.clip((u - along[7] + 0.1) / 0.3, 0, 1)
    cube = np.where((u < along[3])[:, None], c3, np.where((u < along[7])[:, None], p, place))
    return np.concatenate([p, grip[:, None], cube], 1)


Q = {d: np.stack([demo(c, s) for c, s in zip(CUBE[d], STY[d])]) for d in CUBE}
FREQ, PHASE = rng.normal(0, 0.55, (7, 40)), rng.uniform(0, 6.28, 40)
VIEW = {'sim': rng.normal(0, 1, (47, 64)) / 7, 'real': rng.normal(0, 1, (47, 64)) / 7}


def observe(q, d):
    o = np.concatenate([q, np.sin(q @ FREQ + PHASE)], -1) @ VIEW[d] + (np.linspace(-1, 1, 64) if d == 'real' else 0)
    return torch.tensor(o + rng.normal(0, 0.01, o.shape), dtype=torch.float32)


O = {d: observe(Q[d], d) for d in Q}
XN = {d: np.concatenate([Q[d][..., :3], 2 * Q[d][..., 3:4]], -1) for d in Q}      # the state: end effector, gripper
X = {d: torch.tensor(v, dtype=torch.float32) for d, v in XN.items()}
A = {d: torch.tensor(np.diff(Q[d][..., :4], axis=1, append=Q[d][:, -1:, :4]) / 0.15, dtype=torch.float32) for d in Q}


@numba.njit
def dtw(a, b):
    """normalized DTW distance, and for each step of a its matched step of b"""
    n, m = len(a), len(b)
    E = np.full((n + 1, m + 1), 1e9)
    E[0, 0] = 0
    for i in range(n):
        for j in range(m):
            c = 0.0
            for k in range(a.shape[1]):
                c += (a[i, k] - b[j, k]) ** 2
            E[i + 1, j + 1] = c ** 0.5 + min(E[i, j], E[i, j + 1], E[i + 1, j])
    M = np.zeros(n, np.int64)
    i, j = n, m
    while i > 0 and j > 0:
        M[i - 1] = j - 1
        d, u, l = E[i - 1, j - 1], E[i - 1, j], E[i, j - 1]
        if d <= u and d <= l:
            i, j = i - 1, j - 1
        elif u <= l:
            i -= 1
        else:
            j -= 1
    return E[n, m] / max(n, m), M


R_ = [[dtw(a, b) for b in XN['real']] for a in XN['sim']]
DIST, MATCH = np.array([[r[0] for r in v] for v in R_]), np.array([[r[1] for r in v] for v in R_])
PAIR_P = 1 / (1 + np.exp(5 * (DIST / np.median(DIST.min(0)) - 0.01)))       # the paper's softplus weights, on our scale
PAIR_P /= PAIR_P.sum()


def choose(n, more):
    """the demos drawn: n real ones that differ, the sim demo matched to each, and a few sim demos far from any real one"""
    a, b = linear_sum_assignment(DIST)
    ok = list(np.argsort(DIST[a, b])[:20])
    pick = [ok[0]]
    while len(pick) < n:
        pick.append(max((k for k in ok if k not in pick), key=lambda k: min(np.linalg.norm(XN['real'][b[k]] - XN['real'][b[p]]) for p in pick)))
    sim = [int(a[k]) for k in pick]
    return sim + [int(i) for i in np.argsort(-DIST.min(1)) if i not in sim][:more], [int(b[k]) for k in pick]


SHOW_S, SHOW_R = choose(7, 3)

# ---------------------------------------------------------------- training
ZD, STEPS, LAM, REG, REG_M, WINDOW = 16, 2500, 20.0, 0.002, 0.05, 10
N_SNAP = 64
SNAPS = sorted({int(round(STEPS * (k / (N_SNAP - 1)) ** 2.2)) for k in range(N_SNAP)})       # most early, where most moves


class Net(torch.nn.Module):
    def __init__(self, g):
        super().__init__()
        L, G = torch.nn.Linear, torch.nn.GELU
        self.enc = torch.nn.Sequential(L(64, 128), G(), L(128, 128), G(), L(128, ZD))
        self.head = torch.nn.Sequential(L(ZD + 4, 96), G(), L(96, 4))
        for p in self.parameters():                   # torch's default init, from a generator of our own
            bound = 1 / math.sqrt(p.shape[-1])
            p.data.uniform_(-bound, bound, generator=g)

    def z(self, o):
        return torch.nn.functional.layer_norm(self.enc(o), (ZD,))


def uot(C, reg=REG, reg_m=REG_M, iters=60):
    """the entropic unbalanced OT plan (KL-relaxed uniform marginals), cost over its maximum"""
    C = C.double()
    K = torch.exp(-C / C.max() / reg) + 1e-300
    a, b, f = 1 / C.shape[0], 1 / C.shape[1], reg_m / (reg_m + reg)
    u, v = torch.ones(C.shape[0], dtype=C.dtype), torch.ones(C.shape[1], dtype=C.dtype)
    for _ in range(iters):
        u = (a / (K @ v)) ** f
        v = (b / (K.T @ u)) ** f
    return (u[:, None] * K * v[None]).float()


def cost(zs, zt, xs, xt):
    return torch.cdist(zs, zt) ** 2 / ZD + torch.cdist(xs, xt) ** 2


def train(use_ot):
    net = Net(torch.Generator().manual_seed(1))
    r = np.random.default_rng(3)
    opt = torch.optim.Adam(net.parameters(), 1e-3)
    sch = torch.optim.lr_scheduler.CosineAnnealingLR(opt, STEPS, 5e-5)
    snaps = []
    for t in range(STEPS + 1):
        if t in SNAPS:
            with torch.no_grad():
                snaps.append((net.z(O['sim'][SHOW_S]).reshape(-1, ZD), net.z(O['real'][SHOW_R]).reshape(-1, ZD)))
        if t == STEPS:
            break
        loss = 0
        for d, w, n in (('sim', 0.9, 230), ('real', 0.1, 64)):
            i, k = r.integers(len(O[d]), size=n), r.integers(T, size=n)
            loss = loss + w * ((net.head(torch.cat([net.z(O[d][i, k]), X[d][i, k]], -1)) - A[d][i, k]) ** 2).mean()
        if use_ot:
            i, j = (np.repeat(v, 8) for v in np.unravel_index(r.choice(PAIR_P.size, 16, p=PAIR_P.ravel()), PAIR_P.shape))
            ks = r.integers(T, size=128)
            kt = np.clip(MATCH[i, j, ks] + r.integers(-WINDOW, WINDOW + 1, size=128), 0, T - 1)
            C = cost(net.z(O['sim'][i, ks]), net.z(O['real'][j, kt]), X['sim'][i, ks], X['real'][j, kt])
            loss = loss + LAM * (uot(C.detach()) * C).sum()
        opt.zero_grad()
        loss.backward()
        opt.step()
        sch.step()
    return snaps


with ThreadPoolExecutor(2) as pool:
    SN_CO, SN_OT = pool.map(train, (False, True))
NS = len(SHOW_S) * T
assert torch.equal(SN_CO[0][0], SN_OT[0][0]) and torch.equal(SN_CO[0][1], SN_OT[0][1])
for name, sn in (('start', SN_CO[0]), ('co-training', SN_CO[-1]), ('OT', SN_OT[-1])):
    d = torch.cdist(sn[1], torch.cat(sn))
    near = d.topk(26, largest=False)[1][:, 1:]
    step = (sn[1].reshape(-1, T, ZD).diff(dim=1) ** 2).sum(-1).sqrt().mean()
    print(f'{name}: {float((near < NS).float().mean()):.2f} of a real sample\'s 25 nearest are sim; '
          f'nearest sim sample {float(d[:, :NS].min(1)[0].mean() / step):.1f} steps away')


# ---------------------------------------------------------------- t-SNE
def affinities(z, perp=25):
    d = torch.cdist(z.double(), z.double()) ** 2
    n = len(z)
    d.fill_diagonal_(1e9)
    dm = d.min(1, keepdim=True)[0]
    lo, hi, b = torch.zeros(n, 1).double(), torch.full((n, 1), math.inf).double(), 1 / (d.median(1, keepdim=True)[0] + 1e-9)
    for _ in range(50):
        p = torch.exp(-(d - dm) * b)
        p = p / p.sum(1, keepdim=True)
        up = -(p * torch.log(p + 1e-30)).sum(1, keepdim=True) > math.log(perp)
        lo, hi = torch.where(up, b, lo), torch.where(up, hi, b)
        b = torch.where(torch.isinf(hi), b * 2, (lo + hi) / 2)
    return ((p + p.T) / (2 * n)).clamp_min(1e-12).float().to(DEV)


def descend(P, Y, iters, exaggerate=1.0, mom=0.8, lr=None):
    n = len(P)
    lr, P, off = lr or n / 4, P * exaggerate, 1 - torch.eye(n, device=DEV)
    V, G = torch.zeros_like(Y), torch.ones_like(Y)
    for _ in range(iters):
        s = (Y * Y).sum(1, keepdim=True)
        q = off / (1 + s + s.T - 2 * Y @ Y.T)
        w = (P - q / q.sum()) * q
        g = 4 * (w.sum(1, keepdim=True) * Y - w @ Y)
        G = torch.where((g * V) < 0, G + 0.2, G * 0.8).clamp(min=0.01)
        V = mom * V - lr * G * g
        Y = Y + V
        Y = Y - Y.mean(0)
    return Y


def layouts(ps, Y, iters=80):
    out = []
    for P in ps:
        Y = descend(P, Y, iters)
        out.append(Y.cpu().numpy())
    return out


with ThreadPoolExecutor(3) as pool:
    P_OT = list(pool.map(lambda s: affinities(torch.cat(s)), SN_OT))
    P_CO = list(pool.map(lambda s: affinities(torch.cat(s)), SN_CO))
z = torch.cat(SN_OT[-1]).double().numpy()
U, S_, _ = np.linalg.svd(z - z.mean(0), full_matrices=False)
Y = torch.tensor(U[:, :2] * S_[:2] / (U[:, 0] * S_[0]).std() * 0.1, dtype=torch.float32, device=DEV)
Y = descend(P_OT[-1], Y, 500, 12, 0.5)
Y = descend(P_OT[-1], descend(P_OT[-1], Y, 300, 3), 700)
Y_OT = layouts(P_OT[::-1], Y)[::-1]
Y_CO = [Y_OT[0]] + layouts(P_CO[1:], torch.tensor(Y_OT[0], device=DEV))
del P_OT, P_CO

# the plan's strongest sim partner for every 6th real sample, at each snapshot
XS, XT = X['sim'][SHOW_S].reshape(-1, 4), X['real'][SHOW_R].reshape(-1, 4)
LINK_J = np.arange(3, len(XT), 6)
LINKS = [uot(cost(zs, zt[LINK_J], XS, XT[LINK_J])).argmax(0).numpy() for zs, zt in SN_OT]
if os.environ.get('OT_CACHE'):                        # for working on the drawing
    np.savez(os.environ['OT_CACHE'], z=np.stack([torch.cat(s).numpy() for s in SN_OT]), co=np.array(Y_CO), ot=np.array(Y_OT), links=np.array(LINKS))


# ---------------------------------------------------------------- drawing
T_HOLD0, T_TRAIN, T_END = 1.0, 7.0, 10.5
font = ImageFont.truetype(FONT, 30 * SS)
font_s = ImageFont.truetype(FONT, 24 * SS)
RECTS = [(14, 62, 616, 592), (650, 62, 616, 592)]
TW, TH, BD = 138, 84, 3                               # a callout's frame and its domain-coloured border
REAL_CROP = (600, 230, 1620, 850)                     # x0, y0, x1, y1: the workspace, clear of the captions


def ease(u):
    u = min(max(u, 0), 1)
    return u * u * (3 - 2 * u)


def frame_at(path, t, crop=None, top=False):
    cap = cv2.VideoCapture(path)
    f = None
    for _ in range(int(round(t * cap.get(cv2.CAP_PROP_FPS))) + 1):       # read through: seeking is unreliable in these files
        ok, g = cap.read()
        if not ok:
            break
        f = g
    if crop:
        f = f[crop[1]:crop[3], crop[0]:crop[2]]
    h, w = f.shape[:2]                                    # to the callouts' shape
    cw = min(w, int(h * TW / TH)); ch = int(cw * TH / TW)
    y0 = 0 if top else (h - ch) // 2                      # the sim view keeps its top, where the stack ends up
    return f[y0:y0 + ch, (w - cw) // 2:(w - cw) // 2 + cw]


def framed(img, col):
    t = np.empty(((TH + 2 * BD) * SS, (TW + 2 * BD) * SS, 3), np.uint8)
    t[:] = col[::-1]
    t[BD * SS:(BD + TH) * SS, BD * SS:(BD + TW) * SS] = cv2.resize(img, (TW * SS, TH * SS), interpolation=cv2.INTER_AREA)
    return t


# callouts in the panels' corners: the rollouts' frames at the grasp (above) and the release (below), led to those steps of one
# real demo and of the sim demo matched to it
def events(d, i):
    g = Q[d][i][:, 3]
    a = int(np.argmax(g < 0.5))
    return a, a + int(np.argmax(g[a:] > 0.5))


def framing(ys):
    """centre and half-size of the points, smoothed over the snapshots so the camera glides"""
    c = np.array([(y.min(0) + y.max(0)) / 2 for y in ys])
    r = np.array([np.sqrt(((y - m) ** 2).sum(1)).max() for y, m in zip(ys, c)])
    k = np.exp(-0.5 * (np.arange(-9, 10) / 4) ** 2)
    sm = lambda v: np.convolve(np.pad(v, 9, 'edge'), k / k.sum(), 'valid')
    return np.stack([sm(c[:, 0]), sm(c[:, 1])], 1), np.maximum(sm(r), r * 0.97)


def place(y, c, r):
    """panel pixels of points y in the view centred at c with half-size r"""
    w, h = RECTS[0][2:]
    return (y - c) * ((h / 2 - 12) * 0.94 / r) * [1, -1] + [w / 2, h / 2]


ANCHORS = {(side, row): np.array([(TW + 2 * BD) if side == 0 else RECTS[0][2] - TW - 2 * BD,
                                  (TH + 2 * BD) * 0.75 if row == 0 else RECTS[0][3] - (TH + 2 * BD) * 0.75])
           for side in (0, 1) for row in (0, 1)}


def crosses(a, b, c, d):
    o = lambda p, q, r_: (q[0] - p[0]) * (r_[1] - p[1]) - (q[1] - p[1]) * (r_[0] - p[0])
    return o(a, b, c) * o(a, b, d) < 0 and o(c, d, a) * o(c, d, b) < 0


def call_points(call):
    return {(side, row): (0 if side == 0 else NS) + call * T + events(*(('sim', SHOW_S[call]) if side == 0 else ('real', SHOW_R[call])))[row]
            for side in (0, 1) for row in (0, 1)}


def clutter(ys, pts):
    """how much the callouts get in the way at the start and the end: led lines' length and crossings, points covered"""
    total = 0
    w, h = RECTS[0][2:]
    for y, (c, r) in zip((ys[0], ys[-1]), (((y.min(0) + y.max(0)) / 2, np.sqrt(((y - (y.min(0) + y.max(0)) / 2) ** 2).sum(1)).max()) for y in (ys[0], ys[-1]))):
        p = place(y, c, r)
        keys = list(pts)
        total += sum(np.linalg.norm(p[pts[k]] - ANCHORS[k]) for k in keys)
        total += 400 * sum(crosses(ANCHORS[a], p[pts[a]], ANCHORS[b], p[pts[b]]) for n, a in enumerate(keys) for b in keys[n + 1:])
        near_x = np.minimum(p[:, 0], w - p[:, 0]) < TW + 12
        total += 6 * (near_x & (np.minimum(p[:, 1], h - p[:, 1]) < TH + 12)).sum()
    return total


# t-SNE has no up: turn (and maybe mirror) the layout, the same way in both panels, and take the demo pair, so that the
# callouts are out of the way; the pair must be one whose two demos end up together under OT
def turned(ys, k, flip):
    a = k * math.pi / 36
    R = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]]) @ np.diag([1, -1 if flip else 1])
    return [y @ R.T for y in ys]


def apart(call):
    c = call_points(call)
    size = np.sqrt(((Y_OT[-1] - Y_OT[-1].mean(0)) ** 2).sum(1)).max()
    return max(np.linalg.norm(Y_OT[-1][c[0, row]] - Y_OT[-1][c[1, row]]) for row in (0, 1)) / size


GAPS = [apart(c) for c in range(len(SHOW_R))]
best = min(((clutter(turned(Y_OT, k, m), call_points(c)) + clutter(turned(Y_CO, k, m), call_points(c)), c, k, m)
            for c in range(len(SHOW_R)) if GAPS[c] <= max(0.08, min(GAPS)) for k in range(72) for m in (False, True)))
print('callouts: demo pair', best[1], 'turned', best[2] * 5, 'degrees', 'mirrored' if best[3] else '', 'gap', round(GAPS[best[1]], 3))
Y_OT, Y_CO = turned(Y_OT, *best[2:]), turned(Y_CO, *best[2:])
CALLS = [(side, row, k, framed(frame_at(SIM_ROLL, (0.6, 0.98)[row], top=True), SIM_C) if side == 0 else
          framed(frame_at(REAL_ROLL, (2.5, 6.8)[row], REAL_CROP), REAL_C), (SIM_C, REAL_C)[side]) for (side, row), k in call_points(best[1]).items()]
PANELS = [(RECTS[0], 'co-training', Y_CO, False), (RECTS[1], 'OT alignment (ours)', Y_OT, True)]
FRAMING = [framing(ys) for _, _, ys, _ in PANELS]
ORDER = np.random.default_rng(5).permutation(len(Y_CO[0]))              # sim and real interleaved, so neither hides the other


def P4(p):
    return int(round(p[0] * 4)), int(round(p[1] * 4))


enc = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                        '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p', OUT],
                       stdin=subprocess.PIPE)


def draw(fi):
    t = fi / FPS
    f = ease((t - T_HOLD0) / T_TRAIN) * (len(Y_CO) - 1)
    i = min(int(f), len(Y_CO) - 2)
    w_ = f - i
    full = np.full((H * SS, W * SS, 3), BG[::-1], np.uint8)
    for (rect, _, ys, is_ot), (c, r) in zip(PANELS, FRAMING):
        x, y, w, h = (v * SS for v in rect)
        img = full[y:y + h, x:x + w]
        yy = ys[i] * (1 - w_) + ys[i + 1] * w_
        p = place(yy, c[i] * (1 - w_) + c[i + 1] * w_, r[i] * (1 - w_) + r[i + 1] * w_) * SS
        if is_ot:
            a = ease((t - T_HOLD0) / 1.0) * (1 - ease((t - T_HOLD0 - 0.62 * T_TRAIN) / 1.2))      # gone once the strands have met
            for j, k in zip(LINK_J, LINKS[i]):
                cv2.line(img, P4(p[k]), P4(p[NS + j]), tuple(int(v + (196 - v) * a) for v in BG), SS, cv2.LINE_AA, 2)
        for k in ORDER:
            cv2.circle(img, P4(p[k]), int(3.6 * SS * 4), (SIM_C if k < NS else REAL_C)[::-1], -1, cv2.LINE_AA, 2)
        for side, row, k, th_, col in CALLS:
            hh, ww = th_.shape[:2]
            x0, y0 = side * (w - ww), row * (h - hh)
            a = ANCHORS[side, row] * SS
            cv2.line(img, P4(a), P4(p[k]), (255, 255, 255), 5 * SS, cv2.LINE_AA, 2)
            cv2.line(img, P4(a), P4(p[k]), tuple(int(v * 0.8) for v in col[::-1]), 2 * SS, cv2.LINE_AA, 2)
            img[y0:y0 + hh, x0:x0 + ww] = th_
        for side, row, k, th_, col in CALLS:
            cv2.circle(img, P4(p[k]), int(7.5 * SS * 4), (255, 255, 255), -1, cv2.LINE_AA, 2)
            cv2.circle(img, P4(p[k]), int(4.5 * SS * 4), col[::-1], -1, cv2.LINE_AA, 2)
            cv2.circle(img, P4(p[k]), int(8 * SS * 4), (40, 40, 40), 2 * SS, cv2.LINE_AA, 2)
    out = Image.fromarray(full[..., ::-1])
    d = ImageDraw.Draw(out)
    for (x, y, w, h), title, _, _ in PANELS:
        d.text(((x + w / 2) * SS - d.textlength(title, font=font) / 2, 16 * SS), title, font=font, fill=INK)
    lx, ly = W // 2 - 110, H - 44                         # legend, bottom centre
    for col, name in ((SIM_C, 'sim'), (REAL_C, 'real')):
        d.ellipse([(lx - 6) * SS, (ly + 10) * SS, (lx + 6) * SS, (ly + 22) * SS], fill=col)
        d.text(((lx + 14) * SS, (ly + 2) * SS), name, font=font_s, fill=INK)
        lx += 130
    d.line([(W // 2) * SS, 80 * SS, (W // 2) * SS, (H - 70) * SS], fill=(225, 225, 228), width=2 * SS)
    return np.asarray(out.resize((W, H), Image.Resampling.LANCZOS)).tobytes()


n_frames = round(T_END * FPS)
with ThreadPoolExecutor(6) as pool:
    for k in range(0, n_frames, 30):
        for frame in pool.map(draw, range(k, min(k + 30, n_frames))):
            enc.stdin.write(frame)
enc.stdin.close()
enc.wait()
print(OUT, n_frames, 'frames')
