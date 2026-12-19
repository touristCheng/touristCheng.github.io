"""Learning to Regrasp teaser: learning to place (dataset point clouds: proposed poses, stability check, the stable pose
kept) | the three real-robot regrasping experiments, the tile for the current pair lit in step with the left card.

usage: python3 make.py <corl_real_world_video.mp4> <dataset dir> <dir with Inter TTFs: inter_1..4.ttf> <out dir>
"""
import os, subprocess, sys

VIDEO, DS, FONTS, OUT = (os.path.abspath(a) for a in sys.argv[1:5])   # absolute: Chrome needs file:///abs/path
HERE = os.path.dirname(os.path.abspath(__file__))
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
L = 10.0
W, H = 1120, 700
os.makedirs(OUT, exist_ok=True)

# the three experiments in corl_real_world_video.mp4 (scene cuts at 3.5, 48.1, 52.7, 101.5, 105.8 s), same order as
# place_anim.PAIRS; each is fitted to the whole 10 s loop
EXPS = [('Spoon → mug', 3.6, 47.9), ('Spoon → bowl', 52.8, 101.3), ('Wrench → box', 105.9, 149.3)]
CROP = (96, 40, 1088, 612)     # x, y, w, h of the 1280x720 frame: trims the couch and the far wall a little


def tile_video(k, w, h):
    _, s, e = EXPS[k]
    x, y, cw, ch = CROP
    out = f'{OUT}/v_real{k}.mp4'
    vf = (f'crop={cw}:{ch}:{x}:{y},scale={w}:{h}:flags=lanczos,eq=brightness=0.03:saturation=1.08,'
          f'setpts=(PTS-STARTPTS)*{L / (e - s):.5f},fps=30,tpad=stop_mode=clone:stop_duration={L}')
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-ss', str(s), '-t', str(e - s), '-i', VIDEO, '-vf', vf,
                    '-t', str(L), '-an', '-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p', out], check=True)
    return out


def shot(html, png, transparent):
    path = png.replace('.png', '.html')
    open(path, 'w').write(html)
    args = [CHROME, '--headless=new', '--disable-gpu', '--hide-scrollbars', f'--window-size={W},{H}',
            '--virtual-time-budget=5000', f'--screenshot={png}', 'file://' + path]
    if transparent: args.insert(4, '--default-background-color=00000000')
    subprocess.run(args, check=True, stderr=subprocess.DEVNULL)


def composite(bg, fg, rings, tiles, vids, out):
    """bg, video tiles, the static fg, then one ring overlay per third of the loop"""
    cmd = ['ffmpeg', '-loglevel', 'error', '-y', '-loop', '1', '-t', str(L), '-i', bg]
    for v in vids: cmd += ['-i', v]
    for p in [fg] + rings: cmd += ['-loop', '1', '-t', str(L), '-i', p]
    chain, last = [], '0:v'
    for i, (x, y, w, h) in enumerate(tiles):
        chain.append(f'[{last}][{i + 1}:v]overlay={x}:{y}:shortest=1[t{i}]'); last = f't{i}'
    n = len(vids) + 1
    chain.append(f'[{last}][{n}:v]overlay=0:0:shortest=1[f]'); last = 'f'
    for k in range(len(rings)):
        a, b = k * L / len(rings), (k + 1) * L / len(rings)
        chain.append(f"[{last}][{n + 1 + k}:v]overlay=0:0:shortest=1:enable='gte(t,{a:.4f})*lt(t,{b:.4f})'[r{k}]"); last = f'r{k}'
    chain.append(f'[{last}]format=yuv420p[o]')
    cmd += ['-filter_complex', ';'.join(chain), '-map', '[o]', '-t', str(L), '-r', '30',
            '-c:v', 'libx264', '-crf', '24', '-preset', 'slow', '-movflags', '+faststart', '-an', out]
    subprocess.run(cmd, check=True)


HEAD = '''<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@500;600;700;800&display=swap" rel="stylesheet">
<style>html,body{margin:0}body{width:1120px;height:700px;font-family:Inter,sans-serif;color:#111827;position:relative;overflow:hidden}
.abs{position:absolute}.card{position:absolute;background:#fff;border-radius:20px;box-shadow:0 8px 24px rgba(16,32,64,.10),0 1px 3px rgba(16,32,64,.06);overflow:hidden}
.hd{height:52px;display:flex;align-items:center;justify-content:center;font-size:21px;font-weight:800;letter-spacing:-.01em}
.sub{text-align:center;font-size:12.5px;font-weight:600;color:#6b7280;margin-top:4px}
.pill{position:absolute;font-size:12px;font-weight:800;padding:2px 9px;border-radius:999px;background:rgba(255,255,255,.93);color:#111827;white-space:nowrap}
.box{position:absolute;border-radius:12px;display:flex;align-items:center;box-sizing:border-box}
</style></head><body>'''
G, GS = '#16a34a', '#effaf3'       # stable green
O = '#ea580c'                       # highlight orange


def design():
    lx, lw = 30, 472
    rx, rw = 522, 568
    place = (lx + 16, 108, lw - 32, 344)
    bw = rw - 28
    big = (rx + 14, 108, bw, bw * 9 // 16 // 2 * 2)
    sw = (bw - 10) // 2 // 2 * 2
    sh = sw * 9 // 16 // 2 * 2
    sy = big[1] + big[3] + 10
    smalls = [(rx + 14, sy, sw, sh), (rx + 14 + bw - sw, sy, sw, sh)]
    reals = [big] + smalls

    bars = [('Ours', 84.5, G), ('Jiang et al. + heuristic', 28.1, '#94a3b8'), ('Random poses', 2.0, '#cbd5e1')]
    by = place[1] + place[3] + 18
    bar_html = ''.join(f'''<div class="abs" style="left:{lx + 18}px;top:{by + 26 + i * 27}px;width:{lw - 36}px;display:flex;align-items:center;gap:10px">
  <span style="width:150px;font-size:12.5px;font-weight:{800 if i == 0 else 700};color:{'#111827' if i == 0 else '#4b5563'}">{t}</span>
  <div style="flex:1;height:14px;background:#f1f5f9;border-radius:4px"><div style="height:14px;width:{v}%;background:{c};border-radius:4px"></div></div>
  <span style="width:46px;text-align:right;font-size:12.5px;font-weight:800;color:{G if i == 0 else '#6b7280'}">{v:.1f}%</span></div>'''
                       for i, (t, v, c) in enumerate(bars))
    ry = sy + sh + 14

    bg = HEAD.replace('<body>', '<body style="background:#f4f6fa">') + f'''
<div class="card" style="left:{lx}px;top:30px;width:{lw}px;height:640px">
  <div class="hd" style="background:#dbe8f8;color:#1e3a8a">Learning to place</div>
  <div class="sub">partial point clouds &rarr; diverse, stable placement poses</div></div>
<div class="abs" style="left:{place[0]}px;top:{place[1]}px;width:{place[2]}px;height:{place[3]}px;background:#f8fafc;border-radius:12px"></div>
<div class="abs" style="left:{lx + 18}px;top:{by}px;width:{lw - 36}px;display:flex;justify-content:space-between;align-items:baseline">
  <span style="font-size:13.5px;font-weight:800">Stable placement accuracy</span>
  <span style="font-size:11.5px;font-weight:700;color:#6b7280">8 object&ndash;support categories, simulated</span></div>
{bar_html}
<div class="box" style="left:{lx + 16}px;top:{by + 116}px;width:{lw - 32}px;height:{670 - 16 - by - 116}px;background:{GS};justify-content:center;gap:10px">
  <span style="font-size:26px;font-weight:800;color:{G}">3&times;</span>
  <span style="font-size:13px;font-weight:700;color:#166534;line-height:1.35">more distinct stable poses than the baseline<br><span style="font-weight:600;opacity:.8">28.1 vs 9.6 per pair</span></span></div>

<div class="card" style="left:{rx}px;top:30px;width:{rw}px;height:640px">
  <div class="hd" style="background:#eef0f4;color:#1f2937">Regrasping on a real robot</div>
  <div class="sub">pick &rarr; place on a learned stable pose &rarr; grasp again in the target pose &nbsp;&middot;&nbsp; 4.5&times; speed</div></div>
<div class="box" style="left:{rx + 14}px;top:{ry}px;width:{bw}px;height:{670 - 14 - ry}px;background:#fff7ed;justify-content:center;gap:14px">
  <span style="font-size:13px;font-weight:700;color:#9a3412;text-align:right;line-height:1.35">Regrasp success<br><span style="font-weight:600;opacity:.8">30 simulated scenes</span></span>
  <span style="font-size:30px;font-weight:800;color:{O}">83.3%</span>
  <span style="font-size:12.5px;font-weight:700;color:#9a3412;line-height:1.35">vs <b>0%</b> with random<br>placement proposals</span></div>
''' + ''.join(f'<div class="abs" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;background:#111;border-radius:10px"></div>' for x, y, w, h in reals) + '</body></html>'

    ring = lambda t, c, wd: f'<div class="abs" style="left:{t[0]}px;top:{t[1]}px;width:{t[2]}px;height:{t[3]}px;border-radius:12px;box-shadow:0 0 0 {wd}px {c}"></div>'
    fg = HEAD + ring(place, '#fff', 6) + ''.join(ring(t, '#fff', 6) for t in reals) + \
        ''.join(f'<span class="pill" style="left:{x + 8}px;top:{y + 8}px">{EXPS[k][0]}</span>' for k, (x, y, w, h) in enumerate(reals)) + f'''
<svg class="abs" style="left:{lx + lw - 8}px;top:{place[1] + place[3] // 2 - 20}px" width="30" height="40" viewBox="0 0 30 40"><path d="M8 6 L22 20 L8 34" fill="none" stroke="#94a3b8" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/></svg>
</body></html>'''
    shot(bg, f'{OUT}/bg.png', False)
    shot(fg, f'{OUT}/fg.png', True)
    rings = []
    for k, t in enumerate(reals):
        shot(HEAD + ring(t, G, 3) + '</body></html>', f'{OUT}/ring{k}.png', True)
        rings.append(f'{OUT}/ring{k}.png')

    subprocess.run([sys.executable, '-I', f'{HERE}/place_anim.py', DS, FONTS, f'{OUT}/v_place.mp4', str(place[2]), str(place[3]), str(L)], check=True)
    vids = [f'{OUT}/v_place.mp4'] + [tile_video(k, w, h) for k, (_, _, w, h) in enumerate(reals)]
    composite(f'{OUT}/bg.png', f'{OUT}/fg.png', rings, [place] + reals, vids, f'{OUT}/teaser.mp4')


design()
print('wrote', f'{OUT}/teaser.mp4')
