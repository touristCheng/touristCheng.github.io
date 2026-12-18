"""Classifier-guided diffusion on a 2-mode trajectory manifold.

p(tau): mixture learned from the priors (surface). p(c|tau): robot-constraint classifier
(kinematics, collision), tinting the surface green (feasible) / red (infeasible).
Particles start as noise and follow grad log p(tau) + w * grad log p(c|tau).

usage: python3 manifold_anim.py out.mp4 W H [variant] [fonts dir]
variant: dots (particles + motion trails), glyph (each particle drawn as a small trajectory that
denoises), inset (dots + a side-view panel decoding particles into paths), label (dots + a callout).
"""
import os, subprocess, sys, tempfile
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import to_rgb
from matplotlib import font_manager
from matplotlib.lines import Line2D
from mpl_toolkits.mplot3d import proj3d

out, W, H = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
VARIANT = sys.argv[4] if len(sys.argv) > 4 else 'dots'
FONTS = sys.argv[5] if len(sys.argv) > 5 else ''
FONT = {}
for w, f in (('semibold', 'inter_2.ttf'), ('bold', 'inter_3.ttf')):
    fp = os.path.join(FONTS, f)
    if FONTS and os.path.exists(fp):
        font_manager.fontManager.addfont(fp)
        FONT[w] = font_manager.FontProperties(fname=fp)
FPS, L = 30, 8.0
N_FR = int(FPS * L)
SCALE = 2                                   # render at 2x, downscale with lanczos

MODES = [(-1.25, 0.95, 0.62, 1.0),          # infeasible mode (x, y, sigma, weight)
         (1.25, -0.55, 0.62, 1.0),          # feasible mode
         (-1.95, -1.0, 0.5, 0.5)]           # small infeasible mode

def density(x, y):
    return sum(w * np.exp(-((x - mx) ** 2 + (y - my) ** 2) / (2 * s * s)) for mx, my, s, w in MODES)

def grad_log_density(p):
    x, y = p[:, 0], p[:, 1]
    d = density(x, y) + 1e-6
    gx = sum(w * np.exp(-((x - mx) ** 2 + (y - my) ** 2) / (2 * s * s)) * -(x - mx) / (s * s) for mx, my, s, w in MODES)
    gy = sum(w * np.exp(-((x - mx) ** 2 + (y - my) ** 2) / (2 * s * s)) * -(y - my) / (s * s) for mx, my, s, w in MODES)
    return np.stack([gx / d, gy / d], 1)

K = 2.4                                      # classifier sharpness; boundary: x - 0.35 y = 0.05
def feasible(x, y):
    return 1 / (1 + np.exp(-K * (x - 0.35 * y - 0.05)))

def grad_log_feasible(p):
    f = feasible(p[:, 0], p[:, 1])
    g = K * (1 - f)
    return np.stack([g, -0.35 * g], 1)

# ---------- particle trajectories
rng = np.random.default_rng(3)
NP = 46
pts = rng.normal(0, 1.35, (NP, 2)) + np.array([0.0, 0.1])
T0, T1 = 15, 200                             # flow from frame T0 to T1, then hold
traj = [pts.copy()]
steps = T1 - T0
for i in range(steps):
    a = i / steps
    noise = 0.045 + (1 - a) ** 1.5 * 0.09
    step = 0.010 + 0.016 * a
    pts = pts + step * (grad_log_density(pts) + 3.0 * grad_log_feasible(pts)) + rng.normal(0, noise, pts.shape)
    pts = np.clip(pts, -2.9, 2.9)
    traj.append(pts.copy())
traj = np.array(traj)

# ---------- surface
g = np.linspace(-3, 3, 90)
X, Y = np.meshgrid(g, g)
Z = density(X, Y)
F = feasible(X, Y)
base = np.array(to_rgb('#f3efe6'))
green, red = np.array(to_rgb('#4ade80')), np.array(to_rgb('#f87171'))
tint = F[..., None] * green + (1 - F[..., None]) * red
shade = 0.55 + 0.45 * (Z / Z.max())[..., None]
cols = np.clip((0.45 * base + 0.55 * tint) * (0.78 + 0.22 * shade), 0, 1)

def particle_color(p):
    f = feasible(p[:, 0], p[:, 1])[:, None]
    return f * np.array(to_rgb('#15803d')) + (1 - f) * np.array(to_rgb('#dc2626'))

# ---------- variant helpers
GREEN, RED = np.array(to_rgb('#15803d')), np.array(to_rgb('#dc2626'))
prog = lambda k: k / steps                    # diffusion progress 0..1
rg = np.random.default_rng(11)
PH = rg.uniform(0, 2 * np.pi, (NP, 3, 3))      # per-particle smooth noise (dim, harmonic)
TH0 = rg.uniform(-np.pi, np.pi, NP)
SUB_GLYPH = np.arange(0, NP, 2)                 # 23 glyphs keeps the surface readable
GL = []

def smooth_noise(j, s, amp):
    return np.stack([amp * sum(np.sin((h + 1) * np.pi * s * 1.6 + PH[j, d, h]) / (h + 1) for h in range(3))
                     for d in range(3)], 0)

def resp(p):
    r = np.array([w * np.exp(-((p[0] - mx) ** 2 + (p[1] - my) ** 2) / (2 * s * s)) for mx, my, s, w in MODES])
    return r / (r.sum() + 1e-9)

HM = [0.06, 0.62, 1.02]                          # path apex per mode: through block / over block / out of reach
SUB_INSET = np.arange(1, NP, 3)

def inset_path(j, p, a):
    s = np.linspace(0, 1, 40)
    h = float(resp(p) @ np.array(HM))
    n = smooth_noise(j, s, 0.13 * (1 - a) ** 1.3 + 0.008) * np.sin(np.pi * s)
    x = 0.1 + 0.8 * s + n[0] * 0.5
    y = 0.22 + h * np.sin(np.pi * s) ** 1.2 + n[1]
    return x, y

def to_fig(ax, fig, x, y, z):
    x2, y2, _ = proj3d.proj_transform(x, y, z, ax.get_proj())
    return fig.transFigure.inverted().transform(ax.transData.transform((x2, y2)))

final = traj[-1]
d_end = np.hypot(final[:, 0] - MODES[1][0], final[:, 1] - MODES[1][1])
J_STAR = int(np.argmax(np.where(d_end < 0.5, np.hypot(*(traj[0] - final).T), -1)))

tmp = tempfile.mkdtemp()
fig = plt.figure(figsize=(W * SCALE / 100, H * SCALE / 100), dpi=100)
ax = fig.add_axes([-0.12, -0.16, 1.24, 1.34], projection='3d', computed_zorder=False)
for f in range(N_FR):
    ax.cla()
    ax.set_axis_off()
    ax.set_xlim(-3, 3); ax.set_ylim(-3, 3); ax.set_zlim(0, 1.15)
    ax.view_init(elev=34, azim=-62 + 10 * f / N_FR)
    ax.plot_surface(X, Y, Z, facecolors=cols, rstride=2, cstride=2, linewidth=0.15,
                    edgecolor=(1, 1, 1, 0.35), antialiased=True, shade=False, zorder=1)
    k = min(max(f - T0, 0), steps)
    p = traj[k]
    a = prog(k)
    if VARIANT == 'dots' and f >= T0:
        lo = max(k - 14, 0)
        for j in range(NP):
            seg = traj[lo:k + 1, j]
            ax.plot(seg[:, 0], seg[:, 1], density(seg[:, 0], seg[:, 1]) + 0.03, color=(0.15, 0.15, 0.15, 0.22), lw=0.9 * SCALE / 2, zorder=3)
    alpha = min(1, f / T0) if f < T0 else 1
    col = particle_color(p)
    if VARIANT == 'glyph':
        GL.clear()
        for j in SUB_GLYPH:
            GL.append((j, *to_fig(ax, fig, p[j, 0], p[j, 1], density(p[j, 0], p[j, 1]) + 0.04)))
    else:
      ax.scatter(p[:, 0], p[:, 1], density(p[:, 0], p[:, 1]) + 0.04, s=30 * SCALE, c=particle_color(p), alpha=alpha,
               edgecolors='white', linewidths=0.8 * SCALE / 2, depthshade=False, zorder=4)
    zs = 0.2 if VARIANT == 'glyph' else 0.12
    if f >= T1:
        a = min(1, (f - T1) / 15)
        mx, my = MODES[1][:2]
        ax.scatter([mx], [my], [density(mx, my) + zs], marker='*', s=260 * SCALE, c='#16a34a', alpha=a,
                   edgecolors='white', linewidths=1.2 * SCALE / 2, depthshade=False, zorder=6)
        for mx, my, _, _ in (MODES[0], MODES[2]):
            ax.scatter([mx], [my], [density(mx, my) + 0.10], marker='X', s=150 * SCALE, c='#dc2626', alpha=a,
                       edgecolors='white', linewidths=1.0 * SCALE / 2, depthshade=False, zorder=6)
    for art in list(fig.artists) + list(fig.lines) + list(fig.texts):
        art.remove()
    for extra in fig.axes[1:]:
        extra.remove()
    if VARIANT == 'glyph':
        sg = np.linspace(0, 1, 24)
        amp = 0.032 * (1 - a) ** 1.4 + 0.0015
        for j, gx, gy in sorted(GL, key=lambda t: -t[2]):
            n = smooth_noise(j, sg, amp)
            th = TH0[j] * 0.5 * (1 - a) ** 1.6
            lx, ly = (sg - 0.5) * 0.085 + n[0], 0.042 * np.sin(np.pi * sg) + n[1] * 1.2
            x = gx + lx * np.cos(th) - ly * np.sin(th) * H / W
            y = gy + lx * np.sin(th) * W / H + ly * np.cos(th)
            c = col[j]
            fig.add_artist(Line2D(x, y, color=(*c, 0.9 * alpha), lw=1.15 * SCALE, solid_capstyle='round', transform=fig.transFigure))
            fig.add_artist(Line2D([x[0]], [y[0]], marker='o', ms=2.2 * SCALE, mfc='white', mec=c, mew=0.6 * SCALE,
                                  alpha=alpha, transform=fig.transFigure))
            fig.add_artist(Line2D([x[-1]], [y[-1]], marker='o', ms=2.4 * SCALE, mfc=c, mec='white', mew=0.4 * SCALE,
                                  alpha=alpha, transform=fig.transFigure))
    if VARIANT == 'inset':
        ia = fig.add_axes([0.685, 0.61, 0.27, 0.24])
        ia.set_xlim(0, 1); ia.set_ylim(0, 1.25); ia.set_xticks([]); ia.set_yticks([])
        for sp in ia.spines.values():
            sp.set_color('#cbd5e1'); sp.set_linewidth(0.8 * SCALE / 2)
        ia.add_patch(plt.Rectangle((0, 0), 1, 0.14, color='#e5e7eb', lw=0))
        ia.add_patch(plt.Rectangle((0.43, 0.14), 0.14, 0.42, color='#64748b', lw=0, zorder=5))
        ia.axhline(1.06, color='#94a3b8', lw=0.8 * SCALE / 2, ls=(0, (2, 2)))
        for j in SUB_INSET:
            x, y = inset_path(j, p[j], a)
            ia.plot(x, y, color=(*col[j], 0.85 * alpha), lw=0.75 * SCALE, solid_capstyle='round', zorder=3)
        ia.scatter([0.1], [0.22], s=10 * SCALE, c='#111827', zorder=6)
        ia.scatter([0.9], [0.22], s=14 * SCALE, marker='s', c='#f97316', edgecolors='white', linewidths=0.5 * SCALE, zorder=6)
    if VARIANT == 'label':
        fx, fy = 0.50, 0.80
        kw = dict(fontproperties=FONT['bold']) if 'bold' in FONT else dict(weight='bold')
        fig.text(fx + 0.11, fy, 'each point', fontsize=7.2 * SCALE, color='#374151', va='center', **kw)
        fig.text(fx + 0.11, fy - 0.07, '= a trajectory', fontsize=7.2 * SCALE, color='#111827', va='center', **kw)
        s_ = np.linspace(0, 1, 30)
        fig.add_artist(Line2D(fx + 0.085 * s_, fy - 0.07 + 0.075 * np.sin(np.pi * s_) + 0.012 * np.sin(5 * np.pi * s_) * 0,
                              color='#111827', lw=1.2 * SCALE, transform=fig.transFigure, solid_capstyle='round'))
        fig.add_artist(Line2D([fx + 0.085], [fy - 0.07], marker='o', ms=2.6 * SCALE, color='#111827', transform=fig.transFigure))
        q = p[J_STAR]
        tx, ty = to_fig(ax, fig, q[0], q[1], density(q[0], q[1]) + 0.04)
        fig.add_artist(Line2D([fx + 0.03, tx], [fy - 0.105, ty], color='#111827', lw=0.8 * SCALE, alpha=alpha,
                              transform=fig.transFigure))
        ax.scatter([q[0]], [q[1]], [density(q[0], q[1]) + 0.04], s=90 * SCALE, facecolors='none', edgecolors='#111827',
                   linewidths=1.0 * SCALE, alpha=alpha, depthshade=False, zorder=5)
    fig.savefig(os.path.join(tmp, f'{f:04d}.png'), facecolor='white')
plt.close(fig)

subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-framerate', str(FPS), '-i', os.path.join(tmp, '%04d.png'),
                '-vf', f'scale={W}:{H}:flags=lanczos', '-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p', out], check=True)
print('wrote', out)
