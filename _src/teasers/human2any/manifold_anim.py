"""Classifier-guided diffusion on a 2-mode trajectory manifold.

p(tau): mixture learned from the priors (surface). p(c|tau): robot-constraint classifier
(kinematics, collision), tinting the surface green (feasible) / red (infeasible).
Particles start as noise and follow grad log p(tau) + w * grad log p(c|tau).

usage: python3 manifold_anim.py out.mp4 W H
"""
import os, subprocess, sys, tempfile
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import to_rgb

out, W, H = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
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
    if f >= T0:
        lo = max(k - 14, 0)
        for j in range(NP):
            seg = traj[lo:k + 1, j]
            ax.plot(seg[:, 0], seg[:, 1], density(seg[:, 0], seg[:, 1]) + 0.03, color=(0.15, 0.15, 0.15, 0.22), lw=0.9 * SCALE / 2, zorder=3)
    alpha = min(1, f / T0) if f < T0 else 1
    ax.scatter(p[:, 0], p[:, 1], density(p[:, 0], p[:, 1]) + 0.04, s=30 * SCALE, c=particle_color(p), alpha=alpha,
               edgecolors='white', linewidths=0.8 * SCALE / 2, depthshade=False, zorder=4)
    if f >= T1:
        a = min(1, (f - T1) / 15)
        mx, my = MODES[1][:2]
        ax.scatter([mx], [my], [density(mx, my) + 0.12], marker='*', s=260 * SCALE, c='#16a34a', alpha=a,
                   edgecolors='white', linewidths=1.2 * SCALE / 2, depthshade=False, zorder=6)
        for mx, my, _, _ in (MODES[0], MODES[2]):
            ax.scatter([mx], [my], [density(mx, my) + 0.10], marker='X', s=150 * SCALE, c='#dc2626', alpha=a,
                       edgecolors='white', linewidths=1.0 * SCALE / 2, depthshade=False, zorder=6)
    fig.savefig(os.path.join(tmp, f'{f:04d}.png'), facecolor='white')
plt.close(fig)

subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-framerate', str(FPS), '-i', os.path.join(tmp, '%04d.png'),
                '-vf', f'scale={W}:{H}:flags=lanczos', '-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p', out], check=True)
print('wrote', out)
