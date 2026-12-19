"""Ethogram teaser: behavior tree that keeps branches balanced | real-world zero-shot deployment.

usage: python3 make.py <site repo>/assets/directions <multiview_work dir (out1000/, out1000b/ renders)> <fonts dir> <out dir>
(the real-world tiles reuse the Research Experience data-card clips, made by ../directions/make.py; the dataset grid
plays one simulated Ethogram trajectory per predicate, <multiview_work>/<render set>/<variant>/auto.mp4)
"""
import os, subprocess, sys

SRC, SIM, FONTS, OUT = (os.path.abspath(a) for a in sys.argv[1:5])   # absolute: Chrome needs file:///abs/path
HERE = os.path.dirname(os.path.abspath(__file__))
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
L = 10.0
W, H = 1120, 700
os.makedirs(OUT, exist_ok=True)

# name: (file, start, end, crop x,y,w,h in source pixels (640x360), label)
CLIPS = {
    'knife':  ('data-5.mp4', 0, 5.1, (146, 0, 268, 360), 'Cut the sandwich'),
    'whisk':  ('data-9.mp4', 0, 6.6, (166, 0, 268, 360), 'Stir with a whisk'),
    'kettle': ('data-11.mp4', 0, 4.9, (120, 0, 268, 360), 'Pour from the kettle'),
    'sweep':  ('data-7.mp4', 0, 5.1, (220, 0, 268, 360), 'Sweep into the drawer'),
}
ORDER = ['knife', 'whisk', 'kettle', 'sweep']
REPEAT = {'knife': 2, 'whisk': 2, 'kettle': 2, 'sweep': 2}   # ~5 s clips: twice per 10 s loop, near their own speed
PRED = ['place', 'pour', 'insert', 'press', 'push', 'pull', 'cut', 'stir', 'strike', 'sweep']
SIMCLIP = {   # predicate: render set/variant (whole trajectory, sped up to the loop)
    'place': 'out1000/place-into_receptacle-t145-v06', 'pour': 'out1000/pour-around_obstacle-t74-v02',
    'insert': 'out1000/insert-into_remaining_space-t53-v02', 'press': 'out1000/press-mash_contents-t36-v938',
    'push': 'out1000/push-loaded_carrier-t51-v08', 'pull': 'out1000/pull-lever_up-t06-v08', 'cut': 'out1000/cut-score_face-t09-v02',
    'stir': 'out1000/stir-loop_stir-t27-v03', 'strike': 'out1000b/strike-elevated_target-t15-v1239', 'sweep': 'out1000/sweep-clear_off_board-t16-v10',
}
SIMCROP = {'strike': (222, 0, 682, 480)}   # x,y,w,h in source pixels (default: centred, full height); out1000b's camera is higher and wider: keep the top
PCOL = ['#e07a72', '#e9a23b', '#9bbf3d', '#4fae6e', '#3fae9f', '#5b84d6', '#5b84d6', '#9b6fd3', '#c27bb8', '#dd6fa0']

def crop_for(region, aspect):
    x, y, w, h = region
    if w / h > aspect: cw, ch = h * aspect, h
    else: cw, ch = w, w / aspect
    return [int(round(v)) // 2 * 2 for v in (cw, ch, x + (w - cw) / 2, y + (h - ch) / 2)]

def tile_video(name, w, h):
    f, s, e, region, _ = CLIPS[name]
    d, rep = e - s, REPEAT.get(name, 1)
    cw, ch, cx, cy = crop_for(region, w / h)
    out, one = f'{OUT}/v_{name}.mp4', f'{OUT}/v_{name}_once.mp4'
    vf = f'crop={cw}:{ch}:{cx}:{cy},scale={w}:{h}:flags=lanczos,setpts=(PTS-STARTPTS)*{L / rep / d:.5f},fps=30'
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-ss', str(s), '-t', str(d), '-i', f'{SRC}/{f}', '-vf', vf,
                    '-t', str(L / rep), '-an', '-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p', one], check=True)
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-stream_loop', str(rep - 1), '-i', one, '-t', str(L),
                    '-an', '-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p', out], check=True)
    return out

def tree_video(w, h):
    out = f'{OUT}/v_tree.mp4'
    subprocess.run([sys.executable, '-I', os.path.join(HERE, 'tree_anim.py'), out, str(w), str(h), FONTS], check=True, stdout=subprocess.DEVNULL)
    return out

def sim_video(pred, w, h):
    src = f'{SIM}/{SIMCLIP[pred]}/auto.mp4'
    d = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', src],
                             capture_output=True, text=True, check=True).stdout)
    sw, sh = 960, 544
    cw = min(sw, round(sh * w / h)) // 2 * 2
    x, y, cw, ch = SIMCROP.get(pred, ((sw - cw) // 2, 0, cw, sh))
    out = f'{OUT}/s_{pred}.mp4'
    vf = f'crop={cw}:{ch}:{x}:{y},scale={w}:{h}:flags=lanczos,setpts=(PTS-STARTPTS)*{L / d:.5f},fps=30'
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', src, '-vf', vf, '-t', str(L), '-an', '-c:v', 'libx264',
                    '-crf', '16', '-pix_fmt', 'yuv420p', out], check=True)
    return out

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
.pill{position:absolute;font-size:12px;font-weight:800;padding:3px 9px;border-radius:999px;background:rgba(255,255,255,.92);color:#111827}
.th{position:absolute;border-radius:7px;overflow:hidden}.th img{display:block;width:100%;height:100%;object-fit:cover}
.tl{position:absolute;font-size:11px;font-weight:800;color:#fff;padding:1px 7px;border-radius:5px}
.box{position:absolute;border-radius:12px;display:flex;align-items:center;justify-content:center;box-sizing:border-box}
</style></head><body>'''

def design():
    lx, lw = 30, 600
    rx, rw = 650, 440
    tree = (lx + 14, 88, 572, 316)

    # dataset grid: one simulated trajectory per predicate
    ty, tg, rg = 432, 7, 6
    tw_, th_ = 108, 76
    tx0 = lx + 14 + (572 - 5 * tw_ - 4 * tg) // 2
    grid = [(tx0 + (i % 5) * (tw_ + tg), ty + (i // 5) * (th_ + rg), tw_, th_) for i in range(10)]
    th_html = ''.join(f'<div class="abs" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;border-radius:7px;box-shadow:0 0 0 4px #fff"></div>'
                      f'<span class="tl" style="left:{x + 4}px;top:{y + 4}px;background:{PCOL[i]}">{p}</span>'
                      for i, ((x, y, w, h), p) in enumerate(zip(grid, PRED)))

    # right tiles: two on top, one wide below
    pad, gap, top = 14, 8, 30 + 52 + 22
    tw = (rw - 2 * pad - gap) // 2 // 2 * 2
    th = (670 - pad - top - gap) // 2 // 2 * 2
    tiles = [(rx + pad + c * (tw + gap), top + r * (th + gap), tw, th) for r in range(2) for c in range(2)]

    bg = HEAD.replace('<body>', '<body style="background:#f4f6fa">') + f'''
<div class="card" style="left:{lx}px;top:30px;width:{lw}px;height:640px">
  <div class="hd" style="background:#dbe8f8;color:#1e3a8a">Agent generates data along a behavior tree</div></div>
<div class="abs" style="left:{lx + 14}px;top:{ty - 24}px;width:572px;display:flex;justify-content:space-between;align-items:baseline">
  <span style="font-size:14px;font-weight:800;color:#111827">Ethogram-100K</span>
  <span style="font-size:12px;font-weight:600;color:#6b7280">32,060 behavior configs &middot; 99,977 agent-generated trajectories</span></div>
<div class="box" style="left:{lx + 14}px;top:600px;width:270px;height:56px;background:#e8f6ef;gap:10px">
  <div style="font-size:26px;font-weight:800;color:#047857;line-height:1">6.1&times;</div>
  <div style="font-size:12px;font-weight:600;color:#065f46;line-height:1.3">more behavior configs<br>than an unguided agent</div></div>
<svg class="abs" style="left:{lx + 292}px;top:620px" width="16" height="16" viewBox="0 0 16 16"><path d="M2 8h10M8 3l5 5-5 5" fill="none" stroke="#9ca3af" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>
<div class="box" style="left:{lx + 316}px;top:600px;width:270px;height:56px;background:#eef2ff;gap:10px">
  <div style="font-size:13px;font-weight:800;color:#3730a3;line-height:1.25">Train dexterous<br>foundation models</div>
  <div style="display:flex;gap:8px">
    <span style="padding:4px 12px;border-radius:999px;background:#fff;border:1.5px solid #6366f1;font-size:13px;font-weight:800;color:#3730a3">WAM</span>
    <span style="padding:4px 12px;border-radius:999px;background:#fff;border:1.5px solid #6366f1;font-size:13px;font-weight:800;color:#3730a3">VLA</span></div></div>

<div class="card" style="left:{rx}px;top:30px;width:{rw}px;height:640px">
  <div class="hd" style="background:#eef0f4;color:#1f2937">Real world, zero-shot</div>
  <div style="text-align:center;font-size:12.5px;font-weight:600;color:#6b7280;margin-top:3px">29-DoF arm&ndash;hand &middot; trained only on Ethogram data</div></div>
''' + ''.join(f'<div class="abs" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;background:#111;border-radius:10px"></div>' for x, y, w, h in tiles + grid) + '</body></html>'

    fg = HEAD + ''.join(f'<div class="abs" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;border-radius:10px;box-shadow:0 0 0 6px #fff"></div>' for x, y, w, h in tiles) + \
        ''.join(f'<div class="pill" style="left:{x + 8}px;top:{y + 8}px">{CLIPS[n][4]}</div>' for (x, y, w, h), n in zip(tiles, ORDER)) + th_html + f'''
<svg class="abs" style="left:{lx + lw - 6}px;top:330px" width="30" height="40" viewBox="0 0 30 40"><path d="M8 6 L22 20 L8 34" fill="none" stroke="#94a3b8" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/></svg>
</body></html>'''
    shot(bg, f'{OUT}/bg.png', False)
    shot(fg, f'{OUT}/fg.png', True)
    vids = [tree_video(tree[2], tree[3])] + [tile_video(n, w, h) for n, (_, _, w, h) in zip(ORDER, tiles)] + \
           [sim_video(p, w, h) for p, (_, _, w, h) in zip(PRED, grid)]
    composite(f'{OUT}/bg.png', f'{OUT}/fg.png', [tree] + tiles + grid, vids, f'{OUT}/teaser.mp4')

design()
print('wrote', f'{OUT}/teaser.mp4')
