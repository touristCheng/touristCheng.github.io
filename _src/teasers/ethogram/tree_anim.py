"""Ethogram tree growing, with a scheduler that keeps every branch balanced.

usage: python3 tree_anim.py out.mp4 W H fonts_dir
Coordinates below are in 1x pixels of a W x H tile; frames are rendered at 2x.
"""
import os, subprocess, sys, tempfile
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.patches import FancyBboxPatch, Rectangle, Circle
from matplotlib.path import Path
from matplotlib.patches import PathPatch
from matplotlib.colors import to_rgb

out, W, H, FONTS = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
FPS, L, S = 30, 10.0, 2
N_FR = int(FPS * L)
F = {w: fm.FontProperties(fname=os.path.join(FONTS, f'inter_{i}.ttf')) for i, w in enumerate(['med', 'semi', 'bold', 'xbold'], 1)}

def mix(c, t):            # blend colour c toward white by t
    c = np.array(to_rgb(c)); return tuple(c + (1 - c) * t)
def dark(c, t=0.35):
    c = np.array(to_rgb(c)); return tuple(c * (1 - t))

COL = {'place': '#e07a72', 'pour': '#e9a23b', 'cut': '#5b84d6', 'stir': '#9b6fd3', 'sweep': '#dd6fa0'}
ROWS = [  # predicate, qualifier, category
    ('place', 'onto', '(mug, tray, upright)'),
    ('pour', 'into_receptacle', '(pitcher, bowl)'),
    ('cut', 'chop_down', '(knife, lemon)'),
    ('sweep', 'into_pan', '(brush, cubes)'),
]
Y0 = 50
DY = (H - 46 - Y0) / (len(ROWS) - 1)
ry = [Y0 + i * DY for i in range(len(ROWS))]
PX, QX, CX = (74, 130), (146, 254), (268, 396)          # pill x-extents
BX0, BX1 = 410, 476                                     # bar track
AX0, AX1 = 500, W - 2                                   # agent box
ROOT = (2, 68)
PH = 22                                                 # pill height

# ---------------- timeline
T_ROOT, T_P, T_Q, T_C = 0.0, 0.35, 0.95, 1.55            # level appear times (staggered per row)
STAG = 0.09
T_PROPOSE, T_VERIFY = 2.7, 4.7                          # new branch (row 5)
T_FAIL0, T_FAIL1, T_FIX1 = 4.1, 4.9, 5.7                 # row 3 fails, then fixed
T_SCHED0, T_SCHED1 = 2.6, 8.7
TARGET = 10
init = [3, 2, 2, 0]
FAIL, NEW = 2, 3
counts_t = []                                           # (time, counts, chosen row)
c = list(init)
steps = len(ROWS) * TARGET - sum(init) + 3
for k in range(steps):
    t = T_SCHED0 + (T_SCHED1 - T_SCHED0) * k / (steps - 1)
    active = [i for i in range(len(ROWS)) if (i != NEW or t >= T_VERIFY) and not (i == FAIL and T_FAIL0 <= t < T_FAIL1) and c[i] < TARGET]
    if active:
        j = min(active, key=lambda i: (c[i], i))
        c[j] += 1
        counts_t.append((t, list(c), j))

def state_at(t):
    cur, ch = list(init), None
    for tt, cc, j in counts_t:
        if tt <= t: cur, ch = cc, (j if t - tt < 0.12 else None)
    return cur, ch

def ease(x):
    x = min(max(x, 0), 1); return 1 - (1 - x) ** 3

# ---------------- drawing helpers (y grows downward: we flip the axis)
def pill(ax, x0, x1, y, text, fc, ec, tc, font='semi', size=10.5, alpha=1, dashed=False, lw=1.3):
    p = FancyBboxPatch((x0, y - PH / 2), x1 - x0, PH, boxstyle=f'round,pad=0,rounding_size={PH / 2}',
                       fc=fc, ec=ec, lw=lw * S / 2 * 2, alpha=alpha, ls=(0, (3, 2)) if dashed else '-')
    ax.add_patch(p)
    ax.text((x0 + x1) / 2, y + 0.5, text, ha='center', va='center', fontproperties=F[font], fontsize=size * S * 0.75,
            color=tc, alpha=alpha)

def edge(ax, x0, y0, x1, y1, color, prog, dashed=False, alpha=1):
    if prog <= 0: return
    xm = (x0 + x1) / 2
    verts = [(x0, y0), (xm, y0), (xm, y1), (x1, y1)]
    ts = np.linspace(0, prog, 30)
    pts = [((1 - u) ** 3 * np.array(verts[0]) + 3 * (1 - u) ** 2 * u * np.array(verts[1]) + 3 * (1 - u) * u ** 2 * np.array(verts[2]) + u ** 3 * np.array(verts[3])) for u in ts]
    pts = np.array(pts)
    ax.plot(pts[:, 0], pts[:, 1], color=color, lw=1.7 * S * 0.75, alpha=alpha, solid_capstyle='round', ls=(0, (3, 2.2)) if dashed else '-')

def bez(p0, p1, u):
    xm = (p0[0] + p1[0]) / 2
    v = [np.array(p0), np.array((xm, p0[1])), np.array((xm, p1[1])), np.array(p1)]
    return (1 - u) ** 3 * v[0] + 3 * (1 - u) ** 2 * u * v[1] + 3 * (1 - u) * u ** 2 * v[2] + u ** 3 * v[3]

def draw_agent(ax, ay, a):
    bh = 96
    ax.add_patch(FancyBboxPatch((AX0, ay - bh / 2), AX1 - AX0, bh, boxstyle='round,pad=0,rounding_size=12', fc='#312e81', ec='none', alpha=a))
    cx, cy = (AX0 + AX1) / 2, ay - 14
    ax.plot([cx, cx], [cy - 15, cy - 21], color='white', lw=1.6 * S * 0.75, alpha=a)                 # antenna
    ax.add_patch(Circle((cx, cy - 22), 2.6, fc='#a5b4fc', ec='none', alpha=a))
    ax.add_patch(FancyBboxPatch((cx - 17, cy - 14), 34, 26, boxstyle='round,pad=0,rounding_size=7', fc='white', ec='none', alpha=a))
    for dx in (-7, 7): ax.add_patch(Circle((cx + dx, cy - 2), 3.2, fc='#312e81', ec='none', alpha=a))
    ax.plot([cx - 5, cx + 5], [cy + 6, cy + 6], color='#312e81', lw=1.6 * S * 0.75, alpha=a, solid_capstyle='round')
    ax.text(cx, ay + 22, 'Agent', ha='center', va='center', fontproperties=F['xbold'], fontsize=12 * S * 0.75, color='white', alpha=a)
    ax.text(cx, ay + bh / 2 + 16, 'proposes\nbranches,\ngenerates\ndemos', ha='center', va='top', fontproperties=F['semi'],
            fontsize=8.8 * S * 0.75, color='#4338ca', alpha=a, linespacing=1.25)

tmp = tempfile.mkdtemp()
fig = plt.figure(figsize=(W * S / 100, H * S / 100), dpi=100)
ax = fig.add_axes([0, 0, 1, 1])
for f in range(N_FR):
    t = f / FPS
    ax.cla(); ax.set_xlim(0, W); ax.set_ylim(H, 0); ax.axis('off')
    # column headers
    for x, s in ((ROOT[0] + 2, ''), (PX[0], 'Predicate'), (QX[0], 'Qualifier'), (CX[0], 'Category'), (BX0, 'Data')):
        ax.text(x, 18, s, ha='left', va='center', fontproperties=F['bold'], fontsize=10 * S * 0.75, color='#6b7280')
    ax.plot([0, W], [30, 30], color='#eceff3', lw=1 * S * 0.75)
    # root
    rootY = (ry[0] + ry[-1]) / 2
    a = ease(t / 0.3)
    pill(ax, ROOT[0], ROOT[1], rootY, 'Ethogram', '#1f2937', '#1f2937', 'white', 'bold', 10, a)
    ag = ease((t - 1.2) / 0.4)
    draw_agent(ax, rootY, ag)
    A = (AX0, rootY)
    for i in range(len(ROWS)):
        if i == NEW and t < T_PROPOSE: continue
        pts = np.array([bez(A, (BX1 + 3, ry[i]), u) for u in np.linspace(0, 1, 30)])
        ax.plot(pts[:, 0], pts[:, 1], color='#a5b4fc', lw=1.8 * S * 0.75, alpha=ag, ls=(0, (2, 2)) if (i == NEW and t < T_VERIFY) else '-')
    for tt, cc, j in counts_t:                      # agent -> branch: one generated demo
        u = (t - (tt - 0.32)) / 0.32
        if 0 <= u <= 1:
            x, y = bez(A, (BX1 + 3, ry[j]), 1 - u)  # travel from agent toward the branch
            ax.add_patch(Circle((x, y), 5.8, fc=COL[ROWS[j][0]], ec='white', lw=1.4 * S * 0.75))
    for k in range(3):                              # failing branch -> agent: diagnostics
        u = (t - T_FAIL0 - 0.12 - k * 0.22) / 0.45
        if 0 <= u <= 1:
            x, y = bez(A, (BX1 + 3, ry[FAIL]), u)
            ax.add_patch(Circle((x, y), 5.8, fc='#dc2626', ec='white', lw=1.4 * S * 0.75))
    u = (t - T_PROPOSE + 0.45) / 0.45                # agent -> new branch: proposal
    if 0 <= u <= 1:
        x, y = bez(A, (BX1 + 3, ry[NEW]), 1 - u)
        ax.add_patch(Circle((x, y), 5.8, fc='#9ca3af', ec='white', lw=1.4 * S * 0.75))
    seen_p = {}
    for i, (p, q, cat) in enumerate(ROWS):
        colr = COL[p]
        proposed = i == NEW
        if proposed:
            if t < T_PROPOSE: continue
            tp = T_PROPOSE
            tq, tc = tp + 0.25, tp + 0.5
        else:
            tp, tq, tc = T_P + STAG * i, T_Q + STAG * i, T_C + STAG * i
        verified = (not proposed) or t >= T_VERIFY
        ecol = colr if verified else '#9ca3af'
        dashed = not verified
        py = np.mean([ry[k] for k, r in enumerate(ROWS) if r[0] == p])
        # root -> predicate
        if p not in seen_p:
            edge(ax, ROOT[1], rootY, PX[0], py, ecol, ease((t - tp + 0.25) / 0.3), dashed)
            if t >= tp:
                pill(ax, PX[0], PX[1], py, p, mix(colr, .82) if verified else '#f3f4f6', ecol, dark(colr) if verified else '#6b7280', 'bold', 10.5, ease((t - tp) / 0.25), dashed)
            seen_p[p] = py
        # predicate -> qualifier
        edge(ax, PX[1], py, QX[0], ry[i], ecol, ease((t - tq + 0.25) / 0.3), dashed)
        if t >= tq:
            pill(ax, QX[0], QX[1], ry[i], q, mix(colr, .88) if verified else '#f3f4f6', ecol, dark(colr, .45) if verified else '#6b7280', 'semi', 10, ease((t - tq) / 0.25), dashed)
        # qualifier -> category
        edge(ax, QX[1], ry[i], CX[0], ry[i], ecol, ease((t - tc + 0.25) / 0.3), dashed)
        if t >= tc:
            failing = i == FAIL and T_FAIL0 <= t < T_FAIL1
            ec = '#dc2626' if failing else ecol
            pill(ax, CX[0], CX[1], ry[i], cat, 'white', ec, '#374151', 'med', 9.2, ease((t - tc) / 0.25), dashed, lw=1.6 if failing else 1.3)
        # proposed tag
        if proposed and T_PROPOSE <= t < T_VERIFY:
            a = ease((t - T_PROPOSE) / 0.3)
            ax.text(BX0, ry[i], '+ proposed', ha='left', va='center', fontproperties=F['semi'], fontsize=9.6 * S * 0.75, color='#6b7280', alpha=a, style='italic')
        if proposed and T_VERIFY <= t < T_VERIFY + 0.8:
            ax.text(CX[1] + 4, ry[i] - 13, '✓ verified', ha='right', va='center', fontproperties=F['bold'], fontsize=8.6 * S * 0.75, color='#15803d',
                    alpha=1 - ease((t - T_VERIFY - 0.5) / 0.3))
        # failure / fix badge
        if i == FAIL and T_FAIL0 <= t < T_FIX1:
            fail = t < T_FAIL1
            ax.text(CX[1] - 2, ry[i] - 14.5, '✗ rollout fails → feedback to agent' if fail else '✓ agent revised the recipe',
                    ha='right', va='center', fontproperties=F['bold'], fontsize=8.4 * S * 0.75, color='#dc2626' if fail else '#15803d')
        # bars
        if (not proposed and t >= tc) or (proposed and t >= T_VERIFY):
            cur, ch = state_at(t)
            frac = cur[i] / TARGET
            ax.add_patch(FancyBboxPatch((BX0, ry[i] - 6), BX1 - BX0, 12, boxstyle='round,pad=0,rounding_size=6', fc='#eef0f4', ec='none'))
            if frac > 0:
                ax.add_patch(FancyBboxPatch((BX0, ry[i] - 6), max((BX1 - BX0) * frac, 12), 12, boxstyle='round,pad=0,rounding_size=6',
                                            fc='#f87171' if (i == FAIL and T_FAIL0 <= t < T_FAIL1) else colr, ec='none'))
            if ch == i:
                ax.add_patch(Circle((BX0 + (BX1 - BX0) * frac + 0.5, ry[i]), 7.5, fc='none', ec='#111827', lw=1.6 * S * 0.75))
    # scheduler caption
    a = ease((t - T_SCHED0) / 0.4)
    ax.add_patch(Circle((QX[0] + 56 + 6, H - 12), 6, fc='none', ec='#111827', lw=1.5 * S * 0.75, alpha=a))
    ax.text(QX[0] + 56 + 17, H - 12, 'scheduler asks the agent for the emptiest branch', ha='left', va='center', fontproperties=F['semi'], fontsize=9.4 * S * 0.75, color='#374151', alpha=a)
    ax.text(PX[0] - 6, H - 12, '··· 10 predicates', ha='left', va='center', fontproperties=F['med'],
            fontsize=9.4 * S * 0.75, color='#9ca3af', alpha=ease((t - T_P) / 0.5))
    fig.savefig(os.path.join(tmp, f'{f:04d}.png'), facecolor='white')
plt.close(fig)

subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-framerate', str(FPS), '-i', os.path.join(tmp, '%04d.png'),
                '-vf', f'scale={W}:{H}:flags=lanczos', '-c:v', 'libx264', '-crf', '14', '-pix_fmt', 'yuv420p', out], check=True)
print('wrote', out)
