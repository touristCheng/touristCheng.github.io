"""DexScale-Agent teaser: framework (agent -> keypoint constraints -> reusable data) | real-robot deployment wall.

usage: python3 make.py <dir with C0*.MP4> <img dir from fig_overview.pdf> <out dir>
The published teaser's tiles close in on the action: run tiles.py into <out dir> first and give a dir without the C0*.MP4
here, so its v_<name>.mp4 are used; with the raw videos this cuts fixed views (CLIPS) instead.
"""
import os, subprocess, sys
from PIL import Image

SRC, IMG, OUT = (os.path.abspath(a) for a in sys.argv[1:4])   # absolute: Chrome needs file:///abs/path
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
L = 10.0                   # loop length, seconds
W, H = 1120, 700
os.makedirs(OUT, exist_ok=True)

# name: (file, start, end, crop x,y,w,h in source pixels, label)
CLIPS = {
    'spray':   ('C0458', 31.5, 50.0, (560, 560, 1900, 1400), 'Spray the plant'),
    'pour':    ('C0025', 41.0, 66.5, (240, 120, 1000, 740), 'Pour into the bowl'),
    'pancake': ('C0234', 32.3, 68.5, (150, 60, 1480, 1000), 'Flip the pancake'),
    'hammer':  ('C0134', 16.3, 37.5, (320, 230, 1150, 846), 'Use the hammer'),
    'fruit':   ('C0043', 9.8, 24.5, (180, 60, 1080, 795), 'Fruit into the bowl'),
    'mustard': ('C0038', 16.8, 31.5, (150, 60, 1150, 845), 'Bottle onto the plate'),
    'scissors':('C0243', 31.0, 55.0, (150, 150, 1010, 750), 'Place the scissors'),
}
ORDER = ['spray', 'pour', 'pancake', 'hammer', 'fruit', 'scissors']

def crop_for(region, aspect):
    x, y, w, h = region
    if w / h > aspect:
        cw, ch = h * aspect, h
    else:
        cw, ch = w, w / aspect
    cx, cy = x + (w - cw) / 2, y + (h - ch) / 2
    return [int(round(v)) // 2 * 2 for v in (cw, ch, cx, cy)]

def speed(name):
    _, s, e, _, _ = CLIPS[name]
    return (e - s) / L

def fmt_speed(v):
    v = round(v * 2) / 2
    return f'{v:g}'

def tile_video(name, w, h):
    f, s, e, region, _ = CLIPS[name]
    d = e - s
    cw, ch, cx, cy = crop_for(region, w / h)
    out = f'{OUT}/v_{name}.mp4'
    if not os.path.exists(f'{SRC}/{f}.MP4') and os.path.exists(out):
        return out                                # raw video gone: reuse the tile cut last time
    vf = f'crop={cw}:{ch}:{cx}:{cy},scale={w}:{h}:flags=lanczos,setpts=(PTS-STARTPTS)*{L / d:.5f},fps=30'
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-ss', str(s), '-t', str(d), '-i', f'{SRC}/{f}.MP4', '-vf', vf,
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

# ---------- cropped figure images (keypoint coordinates are in the original image pixels)
def crop_img(name, box, width, out):
    im = Image.open(f'{IMG}/{name}.png').convert('RGB').crop(box)
    s = width / im.width
    im.resize((width * 2, round(im.height * s) * 2), Image.Resampling.LANCZOS).save(f'{OUT}/{out}.png')
    return s, (width, round(im.height * s))

def kp(n, x, y, c):
    return (f'<div class="abs kp" style="left:{x - 9}px;top:{y - 9}px;background:{c}">{n}</div>')

HEAD = '''<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@500;600;700;800&family=JetBrains+Mono:wght@500;700&display=swap" rel="stylesheet">
<style>html,body{margin:0}body{width:1120px;height:700px;font-family:Inter,sans-serif;color:#111827;position:relative;overflow:hidden}
.abs{position:absolute}.card{position:absolute;background:#fff;border-radius:20px;box-shadow:0 8px 24px rgba(16,32,64,.10),0 1px 3px rgba(16,32,64,.06);overflow:hidden}
.hd{height:52px;display:flex;align-items:center;justify-content:center;font-size:21px;font-weight:800;letter-spacing:-.01em}
.sec{position:absolute;border-radius:14px}
.st{display:flex;align-items:baseline;justify-content:space-between;padding:9px 12px 0}
.st b{font-size:16px;font-weight:800;white-space:nowrap}.st span{white-space:nowrap;font-size:12.5px;font-weight:600;color:#6b7280}
.kp{width:18px;height:18px;border-radius:50%;color:#fff;font-size:11px;font-weight:800;display:flex;align-items:center;justify-content:center;
    border:2px solid #fff;box-sizing:border-box;box-shadow:0 1px 3px rgba(0,0,0,.35)}
.chip{display:inline-flex;align-items:center;gap:5px;padding:3px 8px;border-radius:999px;font-size:12px;font-weight:700;white-space:nowrap}
.n{display:inline-flex;align-items:center;justify-content:center;width:15px;height:15px;border-radius:4px;background:#374151;color:#fff;font-size:10px;font-weight:800}
.code{font-family:'JetBrains Mono',monospace;font-size:10.5px;line-height:1.55;color:#1f2937}
.img{position:absolute;border-radius:8px;overflow:hidden}
.img img{display:block;width:100%;height:100%;object-fit:cover}
.arr{position:absolute}
.pill{position:absolute;font-size:12px;font-weight:800;padding:3px 9px;border-radius:999px;background:rgba(255,255,255,.92);color:#111827}
.spd{position:absolute;font-size:11px;font-weight:800;padding:2px 7px;border-radius:999px;background:rgba(17,24,39,.78);color:#fff}
</style></head><body>'''

BLUE, PURP, GRN = '#3b82f6', '#8b5cf6', '#10b981'
KP1, KP2, KP4 = '#3b82f6', '#ef4444', '#8b5cf6'     # nozzle, trigger, plant.aim

def arrow(x, y, c='#9ca3af', w=14):
    return f'<svg class="arr" style="left:{x}px;top:{y}px" width="{w}" height="14" viewBox="0 0 {w} 14"><path d="M1 7H{w - 5}M{w - 8} 2l5 5-5 5" fill="none" stroke="{c}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>'

# Logos from Simple Icons (CC0): Claude (Anthropic) and OpenAI, the latter standing for Codex
LOGO_CLAUDE = '<svg width="18" height="18" viewBox="0 0 24 24"><path fill="#D97757" d="m4.7144 15.9555 4.7174-2.6471.079-.2307-.079-.1275h-.2307l-.7893-.0486-2.6956-.0729-2.3375-.0971-2.2646-.1214-.5707-.1215-.5343-.7042.0546-.3522.4797-.3218.686.0608 1.5179.1032 2.2767.1578 1.6514.0972 2.4468.255h.3886l.0546-.1579-.1336-.0971-.1032-.0972L6.973 9.8356l-2.55-1.6879-1.3356-.9714-.7225-.4918-.3643-.4614-.1578-1.0078.6557-.7225.8803.0607.2246.0607.8925.686 1.9064 1.4754 2.4893 1.8336.3643.3035.1457-.1032.0182-.0728-.164-.2733-1.3539-2.4467-1.445-2.4893-.6435-1.032-.17-.6194c-.0607-.255-.1032-.4674-.1032-.7285L6.287.1335 6.6997 0l.9957.1336.419.3642.6192 1.4147 1.0018 2.2282 1.5543 3.0296.4553.8985.2429.8318.091.255h.1579v-.1457l.1275-1.706.2368-2.0947.2307-2.6957.0789-.7589.3764-.9107.7468-.4918.5828.2793.4797.686-.0668.4433-.2853 1.8517-.5586 2.9021-.3643 1.9429h.2125l.2429-.2429.9835-1.3053 1.6514-2.0643.7286-.8196.85-.9046.5464-.4311h1.0321l.759 1.1293-.34 1.1657-1.0625 1.3478-.8804 1.1414-1.2628 1.7-.7893 1.36.0729.1093.1882-.0183 2.8535-.607 1.5421-.2794 1.8396-.3157.8318.3886.091.3946-.3278.8075-1.967.4857-2.3072.4614-3.4364.8136-.0425.0304.0486.0607 1.5482.1457.6618.0364h1.621l3.0175.2247.7892.522.4736.6376-.079.4857-1.2142.6193-1.6393-.3886-3.825-.9107-1.3113-.3279h-.1822v.1093l1.0929 1.0686 2.0035 1.8092 2.5075 2.3314.1275.5768-.3218.4554-.34-.0486-2.2039-1.6575-.85-.7468-1.9246-1.621h-.1275v.17l.4432.6496 2.3436 3.5214.1214 1.0807-.17.3521-.6071.2125-.6679-.1214-1.3721-1.9246L14.38 17.959l-1.1414-1.9428-.1397.079-.674 7.2552-.3156.3703-.7286.2793-.6071-.4614-.3218-.7468.3218-1.4753.3886-1.9246.3157-1.53.2853-1.9004.17-.6314-.0121-.0425-.1397.0182-1.4328 1.9672-2.1796 2.9446-1.7243 1.8456-.4128.164-.7164-.3704.0667-.6618.4008-.5889 2.386-3.0357 1.4389-1.882.929-1.0868-.0062-.1579h-.0546l-6.3385 4.1164-1.1293.1457-.4857-.4554.0608-.7467.2307-.2429 1.9064-1.3114Z"/></svg>'
LOGO_CODEX = '<svg width="18" height="18" viewBox="0 0 24 24"><path fill="#111827" d="M22.2819 9.8211a5.9847 5.9847 0 0 0-.5157-4.9108 6.0462 6.0462 0 0 0-6.5098-2.9A6.0651 6.0651 0 0 0 4.9807 4.1818a5.9847 5.9847 0 0 0-3.9977 2.9 6.0462 6.0462 0 0 0 .7427 7.0966 5.98 5.98 0 0 0 .511 4.9107 6.051 6.051 0 0 0 6.5146 2.9001A5.9847 5.9847 0 0 0 13.2599 24a6.0557 6.0557 0 0 0 5.7718-4.2058 5.9894 5.9894 0 0 0 3.9977-2.9001 6.0557 6.0557 0 0 0-.7475-7.0729zm-9.022 12.6081a4.4755 4.4755 0 0 1-2.8764-1.0408l.1419-.0804 4.7783-2.7582a.7948.7948 0 0 0 .3927-.6813v-6.7369l2.02 1.1686a.071.071 0 0 1 .038.052v5.5826a4.504 4.504 0 0 1-4.4945 4.4944zm-9.6607-4.1254a4.4708 4.4708 0 0 1-.5346-3.0137l.142.0852 4.783 2.7582a.7712.7712 0 0 0 .7806 0l5.8428-3.3685v2.3324a.0804.0804 0 0 1-.0332.0615L9.74 19.9502a4.4992 4.4992 0 0 1-6.1408-1.6464zM2.3408 7.8956a4.485 4.485 0 0 1 2.3655-1.9728V11.6a.7664.7664 0 0 0 .3879.6765l5.8144 3.3543-2.0201 1.1685a.0757.0757 0 0 1-.071 0l-4.8303-2.7865A4.504 4.504 0 0 1 2.3408 7.872zm16.5963 3.8558L13.1038 8.364 15.1192 7.2a.0757.0757 0 0 1 .071 0l4.8303 2.7913a4.4944 4.4944 0 0 1-.6765 8.1042v-5.6772a.79.79 0 0 0-.407-.667zm2.0107-3.0231l-.142-.0852-4.7735-2.7818a.7759.7759 0 0 0-.7854 0L9.409 9.2297V6.8974a.0662.0662 0 0 1 .0284-.0615l4.8303-2.7866a4.4992 4.4992 0 0 1 6.6802 4.66zM8.3065 12.863l-2.02-1.1638a.0804.0804 0 0 1-.038-.0567V6.0742a4.4992 4.4992 0 0 1 7.3757-3.4537l-.142.0805L8.704 5.459a.7948.7948 0 0 0-.3927.6813zm1.0976-2.3654l2.602-1.4998 2.6069 1.4998v2.9994l-2.5974 1.4997-2.6067-1.4997Z"/></svg>'

def design():
    lx, lw = 30, 524
    rx, rw = 572, 518
    ix, iw = lx + 14, lw - 28
    mx = ix + 10

    # --- section 1: agent decomposes the task
    s1y, s1h = 92, 174
    # --- section 2: keypoints -> constraints
    s2y, s2h = 274, 198
    # --- section 3: reuse across layouts -> train
    s3y, s3h = 480, 178

    # images
    sA, (wA, hA) = crop_img('im-000', (0, 120, 1204, 1100), 158, 'kp_scene')      # scene with keypoints
    sC, (wC, hC) = crop_img('im-004', (280, 150, 1120, 1010), 130, 'kp_aim')       # solved "aim" stage
    _, (wG, hG) = crop_img('im-006', (0, 40, 1200, 634), 206, 'layouts')           # many layouts
    _, (wT, hT) = crop_img('im-003', (0, 60, 1120, 1100), 104, 'traj')             # ghosted motion = trajectory

    ay = s2y + 36
    A = (mx, ay)
    kps_scene = [(1, 182, 330, KP1), (2, 196, 455, KP2), (3, 1010, 640, KP4)]
    kpA = ''.join(kp(n, A[0] + (x - 0) * sA, A[1] + (y - 120) * sA, c) for n, x, y, c in kps_scene)
    cx = mx + wA + 20
    C = (mx + 472 - wC, ay)
    n1 = (C[0] + (540 - 280) * sC, C[1] + (340 - 150) * sC)
    n4 = (C[0] + (956 - 280) * sC, C[1] + (740 - 150) * sC)
    kpC = kp(1, *n1, KP1) + kp(3, *n4, KP4)
    alignC = (f'<svg class="abs" style="left:0;top:0" width="{W}" height="{H}"><defs><marker id="ah" markerWidth="7" markerHeight="7" refX="5" refY="3.5" orient="auto">'
              f'<path d="M0 0L7 3.5 0 7z" fill="#1f2937"/></marker></defs>'
              f'<line x1="{n1[0] + 8}" y1="{n1[1] + 8}" x2="{n4[0] - 9}" y2="{n4[1] - 9}" stroke="#1f2937" stroke-width="2" stroke-dasharray="4 3" marker-end="url(#ah)"/></svg>')

    G = (mx, s3y + 40)
    T = (mx + wG + 26, s3y + 40)
    P = (T[0] + wT + 26, s3y + 40)
    pw = mx + 472 - P[0]

    sec = lambda y, h, bg, fg, t, sub: (f'<div class="sec" style="left:{ix}px;top:{y}px;width:{iw}px;height:{h}px;background:{bg}">'
                                        f'<div class="st"><b style="color:{fg}">{t}</b><span>{sub}</span></div></div>')
    badge = lambda y: (f'<div class="abs" style="left:{ix + iw / 2 - 13}px;top:{y - 13}px;width:26px;height:26px;border-radius:50%;background:#fff;'
                       f'box-shadow:0 1px 4px rgba(0,0,0,.18);display:flex;align-items:center;justify-content:center;font-size:17px;font-weight:800;color:#475569">&darr;</div>')

    # right card tiles: 2 x 3
    pad, gap, top = 14, 8, 30 + 52 + 22
    tw = (rw - 2 * pad - gap) // 2 // 2 * 2
    th = (670 - top - pad - 2 * gap) // 3 // 2 * 2
    tiles = [(rx + pad + (i % 2) * (tw + gap), top + (i // 2) * (th + gap), tw, th) for i in range(6)]

    bg = HEAD.replace('<body>', '<body style="background:#f4f6fa">') + f'''
<div class="card" style="left:{lx}px;top:30px;width:{lw}px;height:640px">
  <div class="hd" style="background:#dbe8f8;color:#1e3a8a">Agent-built data engine</div></div>
{sec(s1y, s1h, '#eaf1fd', '#1d4ed8', 'Agentic task development', 'coding agent + library')}
{sec(s2y, s2h, '#f3edfd', '#6d28d9', 'Keypoints &rarr; constraints', 'on object &amp; scene geometry')}
{sec(s3y, s3h, '#e8f6ef', '#047857', 'Large-scale simulation &amp; generation', 'solve constraints')}

<!-- section 1 -->
<div class="abs" style="left:{mx}px;top:{s1y + 86}px;width:140px;padding:8px 10px;box-sizing:border-box;background:#fff;border-radius:12px 12px 12px 3px;
     font-size:13px;font-weight:700;line-height:1.35;box-shadow:0 1px 3px rgba(0,0,0,.08)">&ldquo;Spray the plant with the bottle.&rdquo;</div>
<div class="abs" style="left:{mx}px;top:{s1y + 144}px;font-size:11px;font-weight:600;color:#6b7280">task instruction</div>
{arrow(mx + 146, s1y + 104)}
<div class="abs" style="left:{mx + 164}px;top:{s1y + 80}px;width:140px;height:58px;background:#fff;border:2px solid {BLUE};border-radius:12px;box-sizing:border-box;
     display:flex;flex-direction:column;align-items:center;justify-content:center;gap:4px">
  <div style="font-size:14px;font-weight:800;color:#1d4ed8;line-height:1">Coding agent</div>
  <div style="display:flex;gap:12px;align-items:center;line-height:0;margin-top:5px">{LOGO_CLAUDE}{LOGO_CODEX}</div></div>
<div class="abs" style="left:{mx + 156}px;top:{s1y + 36}px;width:156px;height:28px;border:1.5px solid #0f766e;border-radius:8px;box-sizing:border-box;background:#fff;
     display:flex;align-items:center;justify-content:center;gap:4px;font-size:10px;font-weight:700">
  <span style="padding:2px 5px;border-radius:5px;background:#fde7e1;color:#b45309">skills</span>
  <span style="padding:2px 5px;border-radius:5px;background:#fef3c7;color:#a16207">experience</span>
  <span style="padding:2px 5px;border-radius:5px;background:#ede9fe;color:#6d28d9">tools</span></div>
<svg class="abs" style="left:{mx + 228}px;top:{s1y + 66}px" width="12" height="12" viewBox="0 0 14 14"><path d="M7 1v11M2 8l5 5 5-5" fill="none" stroke="#9ca3af" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>
{arrow(mx + 308, s1y + 104)}
<div class="abs" style="left:{mx + 324}px;top:{s1y + 80}px;width:148px;display:grid;grid-template-columns:1fr 1fr;gap:6px">
  <span class="chip" style="background:#fff"><span class="n">1</span>grasp</span><span class="chip" style="background:#fff"><span class="n">2</span>lift</span>
  <span class="chip" style="background:#fff"><span class="n">3</span>aim</span><span class="chip" style="background:#fff"><span class="n">4</span>spray</span>
  <span style="grid-column:1/3;font-size:11px;font-weight:600;color:#6b7280;margin-top:1px">stages of a task program</span></div>

<!-- section 2 -->
<div class="img" style="left:{A[0]}px;top:{A[1]}px;width:{wA}px;height:{hA}px"><img src="kp_scene.png"></div>
<div class="abs" style="left:{A[0]}px;top:{A[1] + hA + 4}px;font-size:11px;font-weight:600;color:#6b7280">keypoints on geometry</div>
{arrow(A[0] + wA + 4, A[1] + hA / 2 - 7)}
<div class="abs code" style="left:{cx}px;top:{ay}px;width:{C[0] - cx - 20}px;height:{hA}px;background:#fff;border-radius:10px;padding:9px 10px;box-sizing:border-box">
  <div style="color:#6b7280"><b style="color:{KP1}">&#9312;</b> bottle.nozzle<br><b style="color:{KP2}">&#9313;</b> bottle.trigger<br><b style="color:{KP4}">&#9314;</b> plant.aim</div>
  <div style="margin-top:8px"><b style="color:#6d28d9">grasp</b> contact(<b style="color:{KP2}">&#9313;</b>)</div>
  <div><b style="color:#6d28d9">aim</b>&nbsp;&nbsp; point(<b style="color:{KP1}">&#9312;</b>&rarr;<b style="color:{KP4}">&#9314;</b>)</div>
  <div><b style="color:#6d28d9">spray</b> press(<b style="color:{KP2}">&#9313;</b>)</div></div>
<div class="abs" style="left:{cx}px;top:{ay + hA + 4}px;font-size:11px;font-weight:600;color:#6b7280">constraints on keypoints</div>
{arrow(C[0] - 17, A[1] + hA / 2 - 7)}
<div class="img" style="left:{C[0]}px;top:{C[1]}px;width:{wC}px;height:{hC}px"><img src="kp_aim.png"></div>
<div class="abs" style="left:{C[0]}px;top:{C[1] + hC + 4}px;font-size:11px;font-weight:600;color:#6b7280">solved: align &#9312; &rarr; &#9314;</div>

<!-- section 3 -->
<div class="img" style="left:{G[0]}px;top:{G[1]}px;width:{wG}px;height:{hG}px"><img src="layouts.png"></div>
<div class="abs" style="left:{G[0]}px;top:{G[1] + hG + 5}px;width:{wG}px;font-size:11px;font-weight:600;color:#6b7280;line-height:1.35">same constraints, new layouts &amp; objects</div>
{arrow(G[0] + wG + 6, G[1] + hG / 2 - 7)}
<div class="abs" style="left:{T[0]}px;top:{T[1]}px;width:{wT}px;height:{hG}px;background:#fff;border-radius:12px;display:flex;align-items:center;justify-content:center">
  <svg width="58" height="66" viewBox="0 0 58 66">
    <g fill="#d1fae5" stroke="#047857" stroke-width="2.6">
      <path d="M4 12v42c0 5.5 11.2 10 25 10s25-4.5 25-10V12"/>
      <path d="M4 26c0 5.5 11.2 10 25 10s25-4.5 25-10M4 40c0 5.5 11.2 10 25 10s25-4.5 25-10" fill="none"/>
      <ellipse cx="29" cy="12" rx="25" ry="10" fill="#a7f3d0"/></g>
  </svg></div>
<div class="abs" style="left:{T[0]}px;top:{T[1] + hG + 5}px;width:{wT}px;font-size:11px;font-weight:600;color:#6b7280;text-align:center">robot demos</div>
{arrow(T[0] + wT + 6, G[1] + hG / 2 - 7)}
<div class="abs" style="left:{P[0]}px;top:{P[1]}px;width:{pw}px;height:{hG}px;background:#fff;border:2px solid {GRN};border-radius:12px;box-sizing:border-box;
     display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px">
  <div style="display:flex;gap:3px">{''.join('<span style="width:9px;height:7px;border-radius:2px;background:#1e3a8a"></span>' for _ in range(4))}</div>
  <div style="width:{pw - 30}px;height:18px;border-radius:6px;background:#dbeafe;border:1.5px solid #3b82f6"></div>
  <div style="display:flex;gap:3px">{''.join(f'<span style="width:9px;height:7px;border-radius:2px;background:{c}"></span>' for c in ('#cbd5e1', '#93c5fd', '#6ee7b7', '#93c5fd'))}</div>
  <div style="font-size:12.5px;font-weight:800;color:#047857">Robot policy</div></div>
<div class="abs" style="left:{P[0]}px;top:{P[1] + hG + 5}px;width:{pw}px;font-size:11px;font-weight:600;color:#6b7280;text-align:center">trained on the data</div>

<div class="card" style="left:{rx}px;top:30px;width:{rw}px;height:640px">
  <div class="hd" style="background:#eef0f4;color:#1f2937">Real-world deployment</div>
  <div style="text-align:center;font-size:12.5px;font-weight:600;color:#6b7280;margin-top:0">policies trained on agent-generated data &middot; dexterous hands</div></div>
''' + ''.join(f'<div class="abs" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;background:#111;border-radius:10px"></div>' for x, y, w, h in tiles) + '</body></html>'

    fg = HEAD + ''.join(f'<div class="abs" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;border-radius:10px;box-shadow:0 0 0 6px #fff"></div>' for x, y, w, h in tiles) + \
        ''.join(f'<div class="pill" style="left:{x + 8}px;top:{y + 8}px">{CLIPS[n][4]}</div>'
                for (x, y, w, h), n in zip(tiles, ORDER)) + \
        kpA + kpC + alignC + badge(s1y + s1h + 4) + badge(s2y + s2h + 4) + f'''
<svg class="abs" style="left:{lx + lw - 6}px;top:330px" width="30" height="40" viewBox="0 0 30 40"><path d="M8 6 L22 20 L8 34" fill="none" stroke="#94a3b8" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/></svg>
</body></html>'''
    shot(bg, f'{OUT}/bg.png', False)
    shot(fg, f'{OUT}/fg.png', True)
    vids = [tile_video(n, w, h) for n, (_, _, w, h) in zip(ORDER, tiles)]
    composite(f'{OUT}/bg.png', f'{OUT}/fg.png', tiles, vids, f'{OUT}/teaser.mp4')

design()
print('wrote', f'{OUT}/teaser.mp4')
