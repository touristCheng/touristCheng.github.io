"""Neural Field Dynamics teaser: a simulated push around an obstacle beside the how-it-works tile (explain.py: the
convolutional field dynamics on that clip's own fields, then the paper's real-robot trajectory optimization replayed),
five zero-shot sim tasks | four real-robot pushes and the headline numbers.

usage: python3 make.py <dir with the project-page videos> <paper.pdf (arXiv 2311.00802)> <dir with Inter TTFs: inter_1..4.ttf> <out dir>
the videos are the Google Drive files embedded on https://sites.google.com/view/nfd-corl23/home (2_cp.mp4 ... rw_big_more.mp4)
"""
import os, subprocess, sys
import cv2
import numpy as np

SRC, PAPER, FONTS, OUT = (os.path.abspath(a) for a in sys.argv[1:5])
HERE = os.path.dirname(os.path.abspath(__file__))   # absolute: Chrome needs file:///abs/path
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
L = 10.0
W, H = 1120, 700
os.makedirs(OUT, exist_ok=True)

PANEL_X = [86, 533, 979, 1426]           # the four 396x792 sim panels of each 1920x1080 qualitative clip
PANEL_Y, PANEL_W, PANEL_H = 230, 396, 792
MAIN = ('3_oa', 2)                        # obstacle avoidance, third panel: pile below, obstacle between it and the goal
ZERO = [('6_s', 1, 'Splitting'), ('9_spd', 0, 'Spreading'), ('7_so', 0, 'Split + obstacle'),
        ('4_do', 3, 'Large disk'), ('5_dp', 0, 'Longer pusher')]
# name: (file, crop x, y, w, h or None for the whole frame, start, end)
REAL = [('rw_blocks', None, 0, 20.2, 'Blocks'), ('rw_blocks_oa', None, 0, 20.16, 'Around an obstacle'),
        ('rw_beans', None, 0, 20.22, 'Beans (unseen)'), ('rw_big_more', (420, 0, 1080, 1080), 0, 24.0, 'Large blocks (unseen)')]


def encode(src, vf, out, s=0.0, e=None):
    d = (e if e is not None else float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', src],
                                                       capture_output=True, text=True).stdout)) - s
    vf += f',setpts=(PTS-STARTPTS)*{L / d:.5f},fps=30,tpad=stop_mode=clone:stop_duration={L}'
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-ss', str(s), '-t', str(d), '-i', src, '-vf', vf, '-t', str(L),
                    '-an', '-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p', out], check=True)
    return out


def panel(name, k, w, h, out, ch=PANEL_H):
    """one sim panel, optionally cropped to its middle ch rows, scaled to w x h"""
    y = PANEL_Y + (PANEL_H - ch) // 2
    return encode(f'{SRC}/{name}.mp4', f'crop={PANEL_W}:{ch}:{PANEL_X[k]}:{y},scale={w}:{h}:flags=lanczos', out)


def real(k, w, h):
    name, crop, s, e, _ = REAL[k]
    vf = (f'crop={crop[2]}:{crop[3]}:{crop[0]}:{crop[1]},' if crop else '') + f'scale={w}:{h}:flags=lanczos'
    return encode(f'{SRC}/{name}.mp4', vf, f'{OUT}/v_{name}.mp4', s, e)


def shot(html, png, transparent):
    path = png.replace('.png', '.html')
    open(path, 'w').write(html)
    args = [CHROME, '--headless=new', '--disable-gpu', '--hide-scrollbars', f'--window-size={W},{H}',
            '--virtual-time-budget=5000', f'--screenshot={png}', 'file://' + path]
    if transparent: args.insert(4, '--default-background-color=00000000')
    subprocess.run(args, check=True, stderr=subprocess.DEVNULL)


def composite(bg, fg, tiles, vids, out):
    cmd = ['ffmpeg', '-loglevel', 'error', '-y', '-loop', '1', '-t', str(L), '-i', bg]
    for v in vids: cmd += ['-i', v]
    cmd += ['-loop', '1', '-t', str(L), '-i', fg]
    chain, last = [], '0:v'
    for i, (x, y, w, h) in enumerate(tiles):
        chain.append(f'[{last}][{i + 1}:v]overlay={x}:{y}:shortest=1[t{i}]'); last = f't{i}'
    chain.append(f'[{last}][{len(vids) + 1}:v]overlay=0:0:shortest=1,format=yuv420p[o]')
    cmd += ['-filter_complex', ';'.join(chain), '-map', '[o]', '-t', str(L), '-r', '30',
            '-c:v', 'libx264', '-crf', '24', '-preset', 'slow', '-movflags', '+faststart', '-an', out]
    subprocess.run(cmd, check=True)


HEAD = '''<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@500;600;700;800&display=swap" rel="stylesheet">
<style>html,body{margin:0}body{width:1120px;height:700px;font-family:Inter,sans-serif;color:#111827;position:relative;overflow:hidden}
.abs{position:absolute}.card{position:absolute;background:#fff;border-radius:20px;box-shadow:0 8px 24px rgba(16,32,64,.10),0 1px 3px rgba(16,32,64,.06);overflow:hidden}
.hd{height:52px;display:flex;align-items:center;justify-content:center;font-size:21px;font-weight:800;letter-spacing:-.01em}
.sub{text-align:center;font-size:12.5px;font-weight:600;color:#6b7280;margin-top:4px}
.pill{position:absolute;font-size:11.5px;font-weight:800;padding:2px 8px;border-radius:999px;background:rgba(255,255,255,.93);color:#111827;white-space:nowrap}
.lab{position:absolute;font-size:12.5px;font-weight:700;color:#374151;white-space:nowrap}
.box{position:absolute;border-radius:12px;display:flex;align-items:center;justify-content:center;box-sizing:border-box}
.step{border-radius:10px;padding:7px 10px;font-size:12.5px;font-weight:700;text-align:center;line-height:1.3}
.dn{text-align:center;color:#9ca3af;font-size:14px;line-height:1;margin:3px 0}
</style></head><body>'''
O = '#ea580c'


def design():
    lx, lw = 30, 640
    rx, rw = 690, 400
    ix = lx + 16
    th = 280; tw = th // 2
    sim = (ix, 108, tw, th)
    exw = (lw - 32 - tw - 22) // 2 * 2
    exp = (lx + lw - 16 - exw, 108, exw, th)     # how-it-works tile (explain.py)
    zw = (lw - 32 - 4 * 7) // 5 // 2 * 2
    zh = 670 - 16 - 422
    zh -= zh % 2
    zeros = [(ix + k * (zw + 7), 422, zw, zh) for k in range(5)]
    sq = (rw - 28 - 10) // 2 // 2 * 2
    reals = [(rx + 14 + (k % 2) * (rw - 28 - sq), 108 + (k // 2) * (sq + 10), sq, sq) for k in range(4)]
    tiles = [sim, exp] + zeros + reals

    bg = HEAD.replace('<body>', '<body style="background:#f4f6fa">') + f'''
<div class="card" style="left:{lx}px;top:30px;width:{lw}px;height:640px">
  <div class="hd" style="background:#dbe8f8;color:#1e3a8a">Granular piles as density fields</div>
  <div class="sub">a fully convolutional dynamics model on images of the pile and the pusher, planned through by gradient</div></div>
<div class="lab" style="left:{ix}px;top:400px">Zero-shot: new tasks, objects and pushers, no retraining</div>

<div class="card" style="left:{rx}px;top:30px;width:{rw}px;height:640px">
  <div class="hd" style="background:#eef0f4;color:#1f2937">Real robot</div>
  <div class="sub">curvilinear pushes, also with unseen objects</div></div>
<div class="box" style="left:{rx + 14}px;top:{reals[2][1] + sq + 14}px;width:{rw - 28}px;height:76px;background:#fff7ed;flex-direction:column;gap:1px">
  <div style="font-size:12px;font-weight:700;color:#9a3412">Pushing a pile past an obstacle &middot; success</div>
  <div style="font-size:24px;font-weight:800;color:{O}">83.8% <span style="font-size:13px;font-weight:700;color:#9a3412">vs 8.8% Transporter (10k expert pushes)</span></div></div>
<div class="box" style="left:{rx + 14}px;top:{reals[2][1] + sq + 100}px;width:{rw - 28}px;height:{670 - 14 - reals[2][1] - sq - 100}px;background:#eef2ff;flex-direction:column;gap:1px">
  <div style="font-size:12px;font-weight:700;color:#3730a3">Compute per prediction, 200 particles</div>
  <div style="font-size:24px;font-weight:800;color:#4338ca">1000&times; <span style="font-size:13px;font-weight:700;color:#3730a3">fewer FLOPs than particle-based DPI-Net</span></div></div>
''' + ''.join(f'<div class="abs" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;background:#111;border-radius:10px"></div>' for x, y, w, h in tiles) + '</body></html>'

    ring = lambda t: f'<div class="abs" style="left:{t[0]}px;top:{t[1]}px;width:{t[2]}px;height:{t[3]}px;border-radius:10px;box-shadow:0 0 0 6px #fff"></div>'
    pills = [(sim, 'Top-down view')] + [(t, z[2]) for t, z in zip(zeros, ZERO)] + [(t, r[4]) for t, r in zip(reals, REAL)]
    fg = HEAD + ''.join(ring(t) for t in tiles if t != exp) + ''.join(
        f'<span class="pill" style="left:{t[0] + 6}px;top:{t[1] + 6}px{";font-size:10.5px;padding:2px 6px" if t in zeros else ""}">{p}</span>' for t, p in pills) + f'''
<svg class="abs" style="left:{lx + lw - 6}px;top:330px" width="30" height="40" viewBox="0 0 30 40"><path d="M8 6 L22 20 L8 34" fill="none" stroke="#94a3b8" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/></svg>
</body></html>'''
    shot(bg, f'{OUT}/bg.png', False)
    shot(fg, f'{OUT}/fg.png', True)

    v_sim = panel(MAIN[0], MAIN[1], tw, th, f'{OUT}/v_sim.mp4')
    full = panel(MAIN[0], MAIN[1], PANEL_W, PANEL_H, f'{OUT}/v_sim_full.mp4')     # fields are computed at full resolution
    v_exp = f'{OUT}/v_explain.mp4'
    subprocess.run([sys.executable, '-I', f'{HERE}/explain.py', full, PAPER, FONTS, v_exp, str(exw), str(th)], check=True)
    ch = round(PANEL_W * zh / zw) // 2 * 2                    # zero-shot tiles: the panel's middle rows at the tile's aspect
    v_zero = [panel(n, k, zw, zh, f'{OUT}/v_zero{i}.mp4', min(ch, PANEL_H)) for i, (n, k, _) in enumerate(ZERO)]
    v_real = [real(k, sq, sq) for k in range(4)]
    composite(f'{OUT}/bg.png', f'{OUT}/fg.png', tiles, [v_sim, v_exp] + v_zero + v_real, f'{OUT}/teaser.mp4')


design()
print('wrote', f'{OUT}/teaser.mp4')
