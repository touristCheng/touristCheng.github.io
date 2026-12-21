"""DreamRehearse teaser: any source of action -> rendered skeleton + the initial real frame -> world-model dream (also in unseen scenes) -> filter
-> student | real-robot rollouts of the student and its success rates.

usage: python3 make.py <download dir> <out dir>
clips are fetched from the project page (https://hychen-naza.github.io/vwm/) into <download dir> on first use
"""
import os, subprocess, sys, urllib.request
import numpy as np
from PIL import Image, ImageChops, ImageEnhance, ImageFilter

DL, OUT = (os.path.abspath(a) for a in sys.argv[1:3])   # absolute: Chrome needs file:///abs/path
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
BASE = 'https://hychen-naza.github.io/vwm/videos'
L = 10.0
W, H = 1120, 700
os.makedirs(DL, exist_ok=True)
os.makedirs(OUT, exist_ok=True)

# name: (path under videos/, start, end in seconds); each clip is fitted to the 10 s loop
CLIPS = {
    'skel':   ('realworld_dreams/hammer_demo_137_skeleton.mp4', 0, 12.65),
    'dream':  ('realworld_dreams/hammer_demo_137_dream.mp4', 0, 12.65),
    'init':   ('realworld_dreams/hammer_demo_137_dream.mp4', 0, 0.04),   # its first frame: the real observation it starts from
    'ood1':   ('realworld_dreams/ood_vision_demo_17_dream.mp4', 0, 12.0),
    'ood2':   ('realworld_dreams/ood_vision_demo_47_dream.mp4', 0, 12.0),
    'ood3':   ('realworld_dreams/ood_position_demo_112_dream.mp4', 0, 10.2),
    'real1':  ('realworld/tongs_ours.mp4', 0, 28.0),
    'real2':  ('realworld/hammer_ours.mp4', 0, 19.0),
    'real3':  ('realworld/ood_vision_ours_1.mp4', 0, 22.0),
}

SKEL_BOX = (76, 0, 330, 188)   # x, y, w, h in the 448x256 skeleton render: the arm's whole sweep at the tile's 1.75 aspect

def local(path):
    f = f'{DL}/{os.path.basename(path)}'
    if not os.path.exists(f):
        urllib.request.urlretrieve(f'{BASE}/{path}', f)
    return f

def bold_skeleton(src):
    """The skeleton renders are 1-px lines on black, invisible at tile size: redraw each frame at 2x with the lines
    dilated, brightened and given a soft glow, zoomed to the region the arm and hand sweep through (SKEL_BOX)."""
    out = f'{OUT}/skeleton_bold.mp4'
    sw, sh = size(src)
    bx, by, bw, bh = SKEL_BOX
    W2, H2 = bw * 3, bh * 3
    dec = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-i', src, '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                           stdout=subprocess.PIPE)
    enc = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W2}x{H2}',
                            '-r', '20', '-i', '-', '-c:v', 'libx264', '-crf', '14', '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
    n = sw * sh * 3
    while True:
        buf = dec.stdout.read(n)
        if len(buf) < n: break
        im = Image.frombytes('RGB', (sw, sh), buf).crop((bx, by, bx + bw, by + bh)).resize((W2, H2), Image.Resampling.BICUBIC)
        a = np.asarray(im).astype(np.float32)
        peak = a.max(-1, keepdims=True)
        a = np.where(peak > 25, a * (255 / np.maximum(peak, 1)), 0)          # full-strength colour on every line pixel
        line = Image.fromarray(a.astype(np.uint8)).filter(ImageFilter.MaxFilter(5))
        glow = ImageEnhance.Brightness(line.filter(ImageFilter.GaussianBlur(6))).enhance(0.8)
        enc.stdin.write(ImageChops.lighter(glow, line).tobytes())
    enc.stdin.close(); enc.wait(); dec.wait()
    return out

def size(f):
    out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height',
                          '-of', 'csv=p=0', f], capture_output=True, text=True, check=True).stdout
    return [int(v) for v in out.strip().split(',')]

def tile_video(name, w, h):
    path, s, e = CLIPS[name]
    src = local(path)
    if name == 'skel': src = bold_skeleton(src)
    sw, sh = size(src)
    if sw / sh > w / h: cw, ch = round(sh * w / h) // 2 * 2, sh
    else: cw, ch = sw, round(sw * h / w) // 2 * 2
    out = f'{OUT}/v_{name}.mp4'
    vf = (f'crop={cw}:{ch}:{(sw - cw) // 2}:{(sh - ch) // 2},scale={w}:{h}:flags=lanczos,'
          f'setpts=(PTS-STARTPTS)*{L / (e - s):.5f},fps=30,tpad=stop_mode=clone:stop_duration={L}')
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-ss', str(s), '-t', str(e - s), '-i', src, '-vf', vf,
                    '-t', str(L), '-an', '-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p', out], check=True)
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
.pill{position:absolute;font-size:11.5px;font-weight:800;padding:2px 8px;border-radius:999px;background:rgba(255,255,255,.92);color:#111827;white-space:nowrap}
.gen{position:absolute;font-size:10px;font-weight:800;letter-spacing:.04em;padding:2px 6px;border-radius:5px;background:#ea580c;color:#fff}
.lab{position:absolute;font-size:12.5px;font-weight:700;color:#374151;white-space:nowrap}
.chip{padding:5px 11px;border-radius:999px;font-size:12.5px;font-weight:700;background:#fff;border:1.5px solid #cbd5e1;color:#1f2937;white-space:nowrap}
.box{position:absolute;border-radius:12px;display:flex;align-items:center;justify-content:center;box-sizing:border-box}
</style></head><body>'''

O, OS = '#ea580c', '#fff1e6'          # dream orange
ARROW = lambda x, y, w=18, rot=0, c='#9ca3af': (
    f'<svg class="abs" style="left:{x}px;top:{y}px;transform:rotate({rot}deg)" width="{w}" height="16" viewBox="0 0 {w} 16">'
    f'<path d="M2 8h{w - 6}M{w - 9} 3l5 5-5 5" fill="none" stroke="{c}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>')

def design():
    lx, lw = 30, 640
    rx, rw = 690, 400
    ix = lx + 16                      # inner left edge of the left card

    # row 2: skeleton and the initial real frame, stacked -> world model -> dream. The world model is conditioned on the
    # skeleton chunk and the history frames, starting from one real RGB observation (the project page's pipeline figure)
    tw, th = 196, 112
    iw, ih = 120, 68
    skel = (ix + 2, 178, iw, ih)
    init = (ix + 2, 178 + ih + 6, iw, ih)
    dream = (lx + lw - 18 - tw, 182, tw, th)
    wm_x = skel[0] + iw + 34
    wm_w = dream[0] - wm_x - 30
    wm_y, wm_h = 238 - 42, 84
    # row 3: dreams in unseen scenes
    ow, oh = 186, 106
    og = (lw - 32 - 3 * ow) // 2
    oods = [(ix + i * (ow + og), 360, ow, oh) for i in range(3)]
    # right card: one large real rollout, two smaller ones below
    vw, vh = rw - 28, (rw - 28) * 9 // 16 // 2 * 2
    sw2, sh2 = (vw - 10) // 2 // 2 * 2, 150
    reals = [(rx + 14, 112, vw, vh), (rx + 14, 112 + vh + 10, sw2, sh2), (rx + 14 + vw - sw2, 112 + vh + 10, sw2, sh2)]
    tiles = [skel, init, dream] + oods + reals
    names = ['skel', 'init', 'dream', 'ood1', 'ood2', 'ood3', 'real1', 'real2', 'real3']

    sources = ''.join(f'<span class="chip">{s}</span>' for s in ['Coding agent', 'VLA policy', 'Specialist policy', 'Simulator'])
    bars = [('Strike peg', 0, 80), ('Pour', 15, 85), ('Tongs', 25, 85)]
    by = 112 + vh + 10 + sh2 + 24
    bar_html = ''.join(f'''<div class="abs" style="left:{rx + 16}px;top:{by + 28 + i * 34}px;width:{rw - 32}px;display:flex;align-items:center;gap:8px">
  <span style="width:70px;font-size:12px;font-weight:700;color:#374151">{t}</span>
  <div style="flex:1;position:relative;height:14px;background:#f1f5f9;border-radius:4px">
    <div style="position:absolute;left:0;top:0;height:14px;width:{b}%;background:#9ca3af;border-radius:4px"></div>
    <div style="position:absolute;left:0;top:3px;height:8px;width:{o}%;background:{O};border-radius:3px;opacity:.95"></div></div>
  <span style="width:74px;font-size:12px;font-weight:800;color:{O};text-align:right">{b}% &rarr; {o}%</span></div>'''
                       for i, (t, b, o) in enumerate(bars))

    bg = HEAD.replace('<body>', '<body style="background:#f4f6fa">') + f'''
<div class="card" style="left:{lx}px;top:30px;width:{lw}px;height:640px">
  <div class="hd" style="background:#dbe8f8;color:#1e3a8a">Any source of action, dreamed into robot demos</div></div>
<div class="lab" style="left:{ix}px;top:94px">Behavior sources</div>
<div class="abs" style="left:{ix}px;top:116px;width:{lw - 32}px;display:flex;gap:8px;align-items:center">{sources}
  <span style="font-size:12px;font-weight:600;color:#6b7280">&hellip; any action sequence</span></div>
<div class="lab" style="left:{skel[0]}px;top:160px"><span style="color:#9ca3af">&darr;</span> rendered as a skeleton</div>
<div class="lab" style="left:{dream[0]}px;top:160px;color:{O}">Dream</div>
<div class="box" style="left:{wm_x}px;top:{wm_y}px;width:{wm_w}px;height:{wm_h}px;background:#fff7ed;border:2px solid #fdba74;flex-direction:column;gap:3px">
  <div style="font-size:14px;font-weight:800;color:#9a3412">Video world model</div>
  <div style="font-size:11px;font-weight:600;color:#9a3412;opacity:.8;text-align:center;line-height:1.35">conditioned on the skeleton<br>and past frames, chunk by chunk</div></div>
<svg class="abs" style="left:{skel[0] + iw + 4}px;top:{skel[1]}px" width="30" height="{2 * ih + 6}" viewBox="0 0 30 {2 * ih + 6}">
  <path d="M2 {ih // 2}C 16 {ih // 2}, 14 {ih + 3}, 26 {ih + 3}M2 {ih + 6 + ih // 2}C 16 {ih + 6 + ih // 2}, 14 {ih + 3}, 26 {ih + 3}M21 {ih - 2}l5 5-5 5"
    fill="none" stroke="#9ca3af" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>
{ARROW(dream[0] - 26, wm_y + wm_h // 2 - 8, 20)}
<div class="lab" style="left:{ix}px;top:336px">Dreams in scenes never recorded</div>
<div class="box" style="left:{ix}px;top:500px;width:{lw - 32}px;height:62px;background:#f8fafc;border:1.5px dashed #cbd5e1;gap:14px;justify-content:flex-start;padding:0 16px">
  <div style="font-size:13px;font-weight:800;color:#111827;line-height:1.3">Filter with<br>Robometer</div>
  <div style="display:flex;gap:6px">
    <span style="padding:3px 9px;border-radius:6px;background:#dcfce7;color:#166534;font-size:12px;font-weight:800">&#10003; success: keep</span>
    <span style="padding:3px 9px;border-radius:6px;background:#fee2e2;color:#991b1b;font-size:12px;font-weight:800">&#10007; failure: drop</span></div>
  {ARROW(0, 0, 22).replace('class="abs" style="left:0px;top:0px;', 'style="')}
  <div style="font-size:13px;font-weight:800;color:#3730a3;line-height:1.3">Train the<br>student policy</div></div>
<div class="box" style="left:{ix}px;top:574px;width:{(lw - 32 - 10) // 2}px;height:82px;background:#fff7ed;flex-direction:column;gap:2px">
  <div style="font-size:12px;font-weight:700;color:#9a3412">RoboTwin &middot; &pi;<sub>0.5</sub>, 5 teachers pooled</div>
  <div style="font-size:24px;font-weight:800;color:{O}">1.9% &rarr; 70.6%</div></div>
<div class="box" style="left:{ix + (lw - 32 + 10) // 2}px;top:574px;width:{(lw - 32 - 10) // 2}px;height:82px;background:#fff7ed;flex-direction:column;gap:2px">
  <div style="font-size:12px;font-weight:700;color:#9a3412">Dexterous hands &middot; unseen rooms</div>
  <div style="font-size:24px;font-weight:800;color:{O}">10.4% &rarr; 61.1%</div></div>

<div class="card" style="left:{rx}px;top:30px;width:{rw}px;height:640px">
  <div class="hd" style="background:#eef0f4;color:#1f2937">Real robot, trained on dreams</div>
  <div style="text-align:center;font-size:12.5px;font-weight:600;color:#6b7280;margin-top:3px">22-DoF hand &middot; 5 real demos + 40 dreamed demos</div></div>
<div class="abs" style="left:{rx + 16}px;top:{by}px;width:{rw - 32}px;display:flex;justify-content:space-between;align-items:baseline">
  <span style="font-size:13px;font-weight:800;color:#111827">Success over 20 trials</span>
  <span style="font-size:11.5px;font-weight:700;color:#6b7280"><span style="color:#9ca3af">&#9632;</span> real only &nbsp;<span style="color:{O}">&#9632;</span> + dreams</span></div>
{bar_html}
''' + ''.join(f'<div class="abs" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;background:#111;border-radius:10px"></div>' for x, y, w, h in tiles) + '</body></html>'

    ring = lambda t, c, wdt: f'<div class="abs" style="left:{t[0]}px;top:{t[1]}px;width:{t[2]}px;height:{t[3]}px;border-radius:10px;box-shadow:0 0 0 {wdt}px {c}"></div>'
    fg = HEAD + ring(skel, '#fff', 6) + ring(init, '#fff', 6) + ring(dream, '#fff', 6) + ''.join(ring(t, '#fff', 6) for t in oods + reals) + \
        ring(dream, O, 2.5) + ''.join(ring(t, O, 2.5) for t in oods) + \
        f'<span class="gen" style="left:{dream[0] + dream[2] - 72}px;top:{dream[1] + 7}px">GENERATED</span>' + \
        f'<span class="pill" style="left:{init[0] + 5}px;top:{init[1] + 5}px;font-size:10px;padding:1px 6px">real first frame</span>' + \
        ''.join(f'<span class="pill" style="left:{x + 7}px;top:{y + 7}px">{p}</span>'
                for (x, y, w, h), p in zip(oods, ['unseen tablecloth', 'unseen objects', 'new block position'])) + \
        ''.join(f'<span class="pill" style="left:{x + 8}px;top:{y + 8}px">{p}</span>'
                for (x, y, w, h), p in zip(reals, ['Tongs', 'Strike peg', 'Unseen scene'])) + f'''
<svg class="abs" style="left:{lx + lw - 6}px;top:330px" width="30" height="40" viewBox="0 0 30 40"><path d="M8 6 L22 20 L8 34" fill="none" stroke="#94a3b8" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/></svg>
<svg class="abs" style="left:{ix + (lw - 32) // 2 - 8}px;top:{182 + th + 12}px" width="16" height="22" viewBox="0 0 16 22"><path d="M8 2v16M3 13l5 5 5-5" fill="none" stroke="#fdba74" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>
<svg class="abs" style="left:{ix + (lw - 32) // 2 - 8}px;top:{360 + oh + 10}px" width="16" height="22" viewBox="0 0 16 22"><path d="M8 2v16M3 13l5 5 5-5" fill="none" stroke="#9ca3af" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>
</body></html>'''
    shot(bg, f'{OUT}/bg.png', False)
    shot(fg, f'{OUT}/fg.png', True)
    vids = [tile_video(n, w, h) for n, (_, _, w, h) in zip(names, tiles)]
    composite(f'{OUT}/bg.png', f'{OUT}/fg.png', tiles, vids, f'{OUT}/teaser.mp4')

design()
print('wrote', f'{OUT}/teaser.mp4')
