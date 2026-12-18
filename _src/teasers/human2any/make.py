"""Human2Any teaser videos: A (human video | robot wall) and B (human video hub with 8 robots)."""
import os, subprocess, sys

SRC = os.path.abspath(sys.argv[1])
OUT = os.path.abspath(sys.argv[2])         # output folder
MF = os.environ.get('H2A_MF', 'inset')       # manifold variant: dots | glyph | inset | label
MF_FONTS = os.environ.get('H2A_FONTS', '')  # dir with inter_2.ttf / inter_3.ttf, for the label variant
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
L = 8.0                    # loop length, seconds
W, H = 1120, 700
os.makedirs(OUT, exist_ok=True)

# name: (start, end, region x,y,w,h in the 1920x1080 story, focus fx,fy, label, robot)
CLIPS = {
    'human':  (5.0, 11.6, (96, 350, 1040, 560), (0.0, 0.5), None, None),
    'humanw': (5.0, 11.6, (96, 350, 1040, 560), (0.0, 0.75), None, None),
    'steer':  (53.9, 61.7, (96, 314, 1728, 630), (0.5, 0.5), None, None),
    'fbowl':  (6.6, 13.0, (1410, 349, 184, 176), (0.5, 0.5), 'Franka', 'franka'),
    'rbycup': (6.6, 13.0, (1475, 742, 198, 190), (0.5, 0.5), 'RBY-1', 'rby'),
    'sort':   (19.0, 26.6, (96, 108, 1152, 862), (0.5, 0.55), 'Franka', 'franka'),
    'hpour':  (31.0, 35.0, (96, 110, 1152, 860), (0.45, 0.6), 'RBY-1', 'rby'),
    'roller': (39.0, 43.0, (96, 110, 1152, 860), (0.4, 0.65), 'RBY-1', 'rby'),
    'lay1':   (64.2, 70.6, (96, 470, 552, 366), (0.5, 0.5), 'Franka', 'franka'),
    'simA':   (91.55, 92.28, (322, 418, 150, 232), (0.5, 0.5), None, None),
    'steerL': (54.3, 58.45, (340, 410, 540, 505), (0.5, 0.5), None, None),
    'steerR': (54.3, 58.45, (1228, 410, 540, 505), (0.5, 0.5), None, None),
    'gbowl':  (87.0, 88.2, (450, 400, 150, 232), (0.5, 0.5), None, None),
    'gmug2':  (59.5, 60.5, (1596, 336, 84, 130), (0.5, 0.5), None, None),
    'gbox':   (88.75, 89.45, (445, 470, 150, 232), (0.5, 0.5), None, None),
    'ghandle':(84.9, 85.9, (1280, 400, 150, 232), (0.5, 0.5), None, None),
    'simB':   (90.2, 92.8, (1284, 471, 300, 224), (0.5, 0.5), None, None),
    'lay2':   (64.2, 70.6, (684, 470, 552, 366), (0.5, 0.5), 'Franka', 'franka'),
    'lay3':   (64.2, 70.6, (1272, 470, 552, 366), (0.5, 0.5), 'Franka', 'franka'),
    'long':   (73.0, 82.6, (634, 405, 1178, 555), (0.55, 0.5), 'Franka', 'franka'),
    'sim':    (85.0, 92.4, (96, 450, 839, 494), (0.5, 0.2), 'Sim', 'sim'),
}
PILL = {'franka': ('#1d4ed8', '#dbeafe'), 'rby': ('#6d28d9', '#ede9fe'), 'sim': ('#374151', '#e5e7eb')}

def crop_for(region, focus, aspect):
    x, y, w, h = region
    if w / h > aspect:
        cw, ch = h * aspect, h
    else:
        cw, ch = w, w / aspect
    cx = x + (w - cw) * focus[0]
    cy = y + (h - ch) * focus[1]
    return [int(round(v)) // 2 * 2 for v in (cw, ch, cx, cy)]

SLOW = {'steerL': 1.25, 'steerR': 1.25}   # play this much slower, then hold the last frame
REPEAT = {'simA': 4, 'gbowl': 2, 'gmug2': 3, 'gbox': 4, 'ghandle': 3}

def tile_video(name, w, h, tag):
    s, e, region, focus, _, _ = CLIPS[name]
    d = e - s
    n = REPEAT.get(name, 1)
    cw, ch, cx, cy = crop_for(region, focus, w / h)
    out = f'{OUT}/{tag}_{name}.mp4'
    if not os.path.exists(SRC) and os.path.exists(out):
        return out                                # story.mp4 gone: reuse the tile cut last time
    k = SLOW.get(name, L / n / d)
    vf = f'crop={cw}:{ch}:{cx}:{cy},scale={w}:{h}:flags=lanczos,setpts=(PTS-STARTPTS)*{k:.4f},fps=30'
    if name in SLOW:
        vf += f',tpad=stop_mode=clone:stop_duration={L}'
    if n > 1:
        vf += f',loop=loop={n - 1}:size={round(30 * L / n)}:start=0'
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-ss', str(s), '-t', str(d), '-i', SRC, '-vf', vf,
                    '-t', str(L), '-an', '-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p', out], check=True)
    return out

def shot(html, png, transparent):
    path = png.replace('.png', '.html')
    open(path, 'w').write(html)
    args = [CHROME, '--headless=new', '--disable-gpu', '--hide-scrollbars', f'--window-size={W},{H}',
            '--virtual-time-budget=5000', f'--screenshot={png}', 'file://' + path]
    if transparent:
        args.insert(4, '--default-background-color=00000000')
    subprocess.run(args, check=True, stderr=subprocess.DEVNULL)

HEAD = '''<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@500;600;700;800&display=swap" rel="stylesheet">
<style>html,body{margin:0}body{width:1120px;height:700px;font-family:Inter,sans-serif;color:#111827;position:relative;overflow:hidden}
.abs{position:absolute}.card{position:absolute;background:#fff;border-radius:20px;box-shadow:0 8px 24px rgba(16,32,64,.10),0 1px 3px rgba(16,32,64,.06);overflow:hidden}
.hd{height:52px;display:flex;align-items:center;justify-content:center;gap:10px;font-size:22px;font-weight:800;letter-spacing:-.01em}
.hole{position:absolute;border-radius:10px}
.pill{position:absolute;font-size:12.5px;font-weight:800;padding:3px 9px;border-radius:999px;letter-spacing:.01em}
</style></head><body>'''

def holes(tiles, ring, radius=10):
    return ''.join(f'<div class="hole" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;border-radius:{radius}px;box-shadow:0 0 0 {ring[1]}px {ring[0]}"></div>'
                   for (x, y, w, h) in tiles)

def pills(tiles, names, dx=8, dy=8):
    s = []
    for (x, y, w, h), n in zip(tiles, names):
        lab, rb = CLIPS[n][4], CLIPS[n][5]
        if not lab: continue
        fg, bg = PILL[rb]
        s.append(f'<div class="pill" style="left:{x + dx}px;top:{y + dy}px;color:{fg};background:{bg}">{lab}</div>')
    return ''.join(s)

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

# ================= A: human video | 3x3 robot wall
def manifold_video(w, h):
    out = f'{OUT}/A_manifold.mp4'
    subprocess.run([sys.executable, '-I', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'manifold_anim.py'), out, str(w), str(h), MF, MF_FONTS],
                   check=True, stdout=subprocess.DEVNULL)
    return out

def mark(c):
    if MF != 'glyph':
        return '&#9679;'
    return (f'<svg width="15" height="9" viewBox="0 0 15 9" style="vertical-align:-1px"><path d="M2 7.5Q7.5-2.5 13 7.5" fill="none" '
            f'stroke="{c}" stroke-width="2" stroke-linecap="round"/><circle cx="13" cy="7.5" r="1.6" fill="{c}"/></svg>')

def manifold_labels(r):
    x, y, w, h = r
    arrows = ''.join(f'''<svg class="abs" style="left:{x - 9}px;top:{ay}px" width="8" height="12" viewBox="0 0 8 12"><path d="M1 1l6 5-6 5z" fill="#047857"/></svg>''' for ay in (498, 597))
    return arrows + f'''<div class="abs" style="left:{x + 8}px;top:{y + 6}px;font-family:Georgia,serif;font-style:italic;font-size:12px;color:#374151;white-space:nowrap">
  &nabla;log p(&tau;) + &nabla;log p(c&thinsp;|&thinsp;&tau;)</div>
<div class="abs" style="left:{x + 8}px;top:{y + h - 22}px;display:flex;gap:8px;font-size:11px;font-weight:700;white-space:nowrap">
  <span style="color:#15803d">{mark('#15803d')} feasible</span><span style="color:#dc2626">{mark('#dc2626')} infeasible</span></div>'''

def design_a():
    lx, cw_l = 30, 410
    rx, cw_r = 482, 608
    ix, iw = lx + 14, cw_l - 28
    mx, mw = ix + 10, iw - 20
    boxes = [(92, 160), (260, 156), (424, 238)]
    hv = (mx, 92 + 38, mw, 112)
    gp = (mx, 260 + 38, mw, 108)
    GN = ['gmug2', 'gbox', 'simA', 'ghandle']
    gps = [(mx + 1 + i * 91, gp[1], 84, 108) for i in range(4)]
    mfv = (mx + 142, 462, 216, 190)
    pad, gap = 14, 8
    tw = (cw_r - 2 * pad - 2 * gap) // 6 * 2
    th = (640 - 52 - 2 * pad - 2 * gap) // 6 * 2
    order = ['roller', 'lay1', 'sort', 'fbowl', 'long', 'hpour', 'lay2', 'rbycup', 'lay3']
    tiles = [(rx + pad + (i % 3) * (tw + gap), 30 + 52 + pad + (i // 3) * (th + gap), tw, th) for i in range(9)]
    vids = [tile_video('humanw', hv[2], hv[3], 'A'), ] + [tile_video(n, g[2], g[3], 'A') for n, g in zip(GN, gps)] + \
           [manifold_video(mfv[2], mfv[3])] + \
           [tile_video(n, w, h, 'A') for n, (_, _, w, h) in zip(order, tiles)]
    sec = [('#fde6d2', '#c2410c', 'Object motion prior', 'from human video'),
           ('#ece5fb', '#6d28d9', 'Grasp prior', 'from sim interaction'),
           ('#ddf2e5', '#047857', 'Test-time composition', 'classifier guidance')]
    secs = ''.join(f'''<div class="abs" style="left:{ix}px;top:{y}px;width:{iw}px;height:{h}px;background:{bgc};border-radius:14px">
      <div style="display:flex;align-items:baseline;justify-content:space-between;padding:9px 12px 0">
        <span style="font-size:17px;font-weight:800;color:{fgc}">{t}</span><span style="font-size:13.5px;font-weight:600;color:#6b7280">{sub}</span></div></div>'''
                   for (y, h), (bgc, fgc, t, sub) in zip(boxes, sec))
    badge = lambda y, sym: (f'<div class="abs" style="left:{ix + iw / 2 - 14}px;top:{y - 14}px;width:28px;height:28px;border-radius:50%;'
                            f'background:#fff;box-shadow:0 1px 4px rgba(0,0,0,.18);display:flex;align-items:center;justify-content:center;'
                            f'font-size:20px;font-weight:800;color:#475569;line-height:1">{sym}</div>')
    bg = HEAD.replace('<body>', '<body style="background:#f4f6fa">') + f'''
<div class="card" style="left:{lx}px;top:30px;width:{cw_l}px;height:640px">
  <div class="hd" style="background:#dbe8f8;color:#1e3a8a;font-size:20px">Learn priors, compose at test time</div>
</div>
{secs}
<div class="abs" style="left:{mx}px;top:462px;width:132px;height:84px;background:#fff;border-radius:10px;padding:7px 8px;box-sizing:border-box">
  <div style="font-size:12.5px;font-weight:800;color:#374151;margin-bottom:5px">Prior <span style="font-family:Georgia,serif;font-style:italic;font-weight:600">p(&tau;)</span></div>
  <div style="display:flex;flex-direction:column;gap:4px;align-items:flex-start;font-size:11.5px;font-weight:700">
    <span style="padding:2px 8px;border-radius:999px;background:#fbd2b0;color:#c2410c">Motion prior</span>
    <span style="padding:2px 8px;border-radius:999px;background:#ddd1fa;color:#6d28d9">+ Grasp prior</span></div>
</div>
<div class="abs" style="left:{mx}px;top:554px;width:132px;height:98px;background:#1f2937;border-radius:10px;padding:7px 8px;box-sizing:border-box;color:#fff">
  <div style="font-size:12.5px;font-weight:800">Robot constraints</div>
  <div style="font-size:11.5px;font-weight:600;color:#cbd5e1;margin:1px 0 5px">as classifier <span style="font-family:Georgia,serif;font-style:italic;color:#fff">p(c&thinsp;|&thinsp;&tau;)</span></div>
  <div style="font-size:11.5px;font-weight:600;line-height:1.45"><span style="color:#4ade80">&#10003;</span> kinematics<br><span style="color:#4ade80">&#10003;</span> collision-free</div>
</div>
<div class="card" style="left:{rx}px;top:30px;width:{cw_r}px;height:640px">
  <div class="hd" style="background:#eef0f4;color:#1f2937">Zero-shot on any robot</div>
</div>
''' + ''.join(f'<div class="abs" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;background:#111;border-radius:10px"></div>' for x, y, w, h in [hv] + gps + [mfv] + tiles) + '</body></html>'
    fg = HEAD + holes([hv], ('#fde6d2', 0)) + \
        ''.join(f'<div class="hole" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;box-shadow:0 0 0 5px {c}"></div>' for (x, y, w, h), c in [(hv, '#fde6d2')] + [(g, '#ece5fb') for g in gps] + [(mfv, '#ddf2e5')]) + \
        holes(tiles, ('#fff', 6)) + pills(tiles, order) + badge(256, '+') + badge(420, '&darr;') + manifold_labels(mfv) + f'''
<svg class="abs" style="left:{lx + cw_l + 2}px;top:330px" width="40" height="40" viewBox="0 0 40 40"><path d="M12 6 L28 20 L12 34" fill="none" stroke="#94a3b8" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/></svg>
</body></html>'''
    shot(bg, f'{OUT}/A_bg.png', False); shot(fg, f'{OUT}/A_fg.png', True)
    composite(f'{OUT}/A_bg.png', f'{OUT}/A_fg.png', [hv] + gps + [mfv] + tiles, vids, f'{OUT}/A.mp4')

# ================= B: hub, human video in the centre, 8 robots around
def design_b():
    m, gap = 26, 34
    tw = (W - 2 * m - 2 * gap) // 6 * 2
    th = (H - 2 * m - 2 * gap) // 6 * 2
    pos = lambda c, r: (m + c * (tw + gap), m + r * (th + gap), tw, th)
    ring = [('fbowl', 0, 0), ('hpour', 1, 0), ('sort', 2, 0), ('roller', 2, 1), ('long', 2, 2), ('sim', 1, 2), ('lay1', 0, 2), ('lay3', 0, 1)]
    tiles = [pos(c, r) for _, c, r in ring]
    hv = pos(1, 1)
    vids = [tile_video('human', tw, th, 'B')] + [tile_video(n, tw, th, 'B') for n, _, _ in ring]
    O = '#ea580c'
    cx, cy = hv[0] + tw / 2, hv[1] + th / 2
    arrows = []
    for _, c, r in ring:
        dx, dy = c - 1, r - 1
        # start on the human tile's border, end on the neighbour's border, both pulled into the gap
        if dx and dy:
            sx, sy = cx + dx * (tw / 2 + 4), cy + dy * (th / 2 + 4)
            ex, ey = sx + dx * (gap - 10), sy + dy * (gap - 10)
        elif dx:
            sx, sy = cx + dx * (tw / 2 + 5), cy
            ex, ey = sx + dx * (gap - 12), cy
        else:
            sx, sy = cx, cy + dy * (th / 2 + 5)
            ex, ey = cx, sy + dy * (gap - 12)
        arrows.append(f'<line x1="{sx:.1f}" y1="{sy:.1f}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="{O}" stroke-width="5" stroke-linecap="round" marker-end="url(#oh)"/>')
    bg = HEAD.replace('<body>', '<body style="background:#f4f6fa">') + ''.join(
        f'<div class="abs" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;background:#111;border-radius:12px;box-shadow:0 6px 18px rgba(16,32,64,.16)"></div>'
        for x, y, w, h in [hv] + tiles) + '</body></html>'
    fg = HEAD + holes([hv] + tiles, ('#f4f6fa', 5), 12) + pills(tiles, [n for n, _, _ in ring]) + f'''
<div class="abs" style="left:{hv[0] - 4}px;top:{hv[1] - 4}px;width:{tw}px;height:{th}px;border:4px solid {O};border-radius:15px"></div>
<svg class="abs" style="left:0;top:0" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
<defs><marker id="oh" viewBox="0 0 10 10" refX="6" refY="5" markerWidth="3.2" markerHeight="3.2" orient="auto"><path d="M0 0L10 5L0 10z" fill="{O}"/></marker></defs>
{''.join(arrows)}</svg>
</body></html>'''
    shot(bg, f'{OUT}/B_bg.png', False); shot(fg, f'{OUT}/B_fg.png', True)
    composite(f'{OUT}/B_bg.png', f'{OUT}/B_fg.png', [hv] + tiles, vids, f'{OUT}/B.mp4')

design_a()
print('done')
