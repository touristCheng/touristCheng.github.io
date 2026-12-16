"""OT sim-and-real co-training teaser: the original figure's components, redrawn, 1120x700."""
import math, sys

out = sys.argv[1]
BLUE, BLUE_D, ORANGE, ORANGE_D, PURPLE, GREEN, INK = '#0ea5e9', '#0369a1', '#f97316', '#c2410c', '#9333ea', '#22c55e', '#475569'

def cylinder(cx, top, rx, ry, layer_h, colors):
    """Stacked database cylinder, top layer first."""
    s = []
    n = len(colors)
    for i in reversed(range(n)):
        y = top + i * layer_h
        c = colors[i]
        s.append(f'<path d="M{cx - rx} {y} v{layer_h} a{rx} {ry} 0 0 0 {2 * rx} 0 v{-layer_h} z" fill="{c}"/>')
        s.append(f'<ellipse cx="{cx}" cy="{y}" rx="{rx}" ry="{ry}" fill="{c}" stroke="#fff" stroke-width="1.6"/>')
    return ''.join(s)

def pill(x, y, text, color):
    return (f'<div class="pill" style="left:{x}px;top:{y}px;border-color:{color}">{text}</div>')

# ---------- left cards
sim_over = f'''<svg width="300" height="165" viewBox="0 0 300 165">
<path d="M140 64 L286 58 L296 160 L146 162 Z" fill="{BLUE}" fill-opacity=".18" stroke="{BLUE}" stroke-width="2.2" stroke-linejoin="round"/>
<path d="M112 40 C 112 62 122 76 150 86" fill="none" stroke="{BLUE}" stroke-width="2.4" marker-end="url(#bh)"/>
<defs><marker id="bh" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 0L10 5L0 10z" fill="{BLUE}"/></marker></defs>
</svg>'''
real_over = f'''<svg width="300" height="165" viewBox="0 0 300 165">
<rect x="176" y="77" width="48" height="44" rx="5" fill="{ORANGE}" fill-opacity=".10" stroke="{ORANGE}" stroke-width="2.4"/>
{''.join(f'<path d="M{x - 3} {y - 3}l6 6m0 -6l-6 6" stroke="{ORANGE}" stroke-width="1.8" stroke-linecap="round"/>' for x, y in [(183, 84), (217, 84), (183, 114), (217, 114), (200, 84), (200, 114)])}
<path d="M112 40 C 112 70 130 92 172 96" fill="none" stroke="{ORANGE}" stroke-width="2.4" marker-end="url(#oh2)"/>
<defs><marker id="oh2" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0 0L10 5L0 10z" fill="{ORANGE}"/></marker></defs>
</svg>'''

sim_cyl = f'<svg width="72" height="88" viewBox="0 0 86 104">{cylinder(43, 14, 38, 11, 20, ["#7dd3fc", "#38bdf8", "#0ea5e9", "#0369a1"])}</svg>'
real_cyl = f'<svg width="72" height="88" viewBox="0 0 86 104"><g transform="translate(0,34)">{cylinder(43, 12, 24, 7, 15, ["#fed7aa", "#fdba74"])}</g></svg>'

# ---------- middle: icons
net = ['<svg width="96" height="84" viewBox="0 0 96 84">']
layers = [[14, 42, 70], [10, 32, 54, 74], [24, 60]]
xs = [12, 48, 84]
for li in range(2):
    for y0 in layers[li]:
        for y1 in layers[li + 1]:
            net.append(f'<line x1="{xs[li]}" y1="{y0}" x2="{xs[li + 1]}" y2="{y1}" stroke="#93c5fd" stroke-width="1.6"/>')
for li, ys in enumerate(layers):
    for y in ys:
        net.append(f'<circle cx="{xs[li]}" cy="{y}" r="7" fill="#1e40af" stroke="#fff" stroke-width="1.6"/>')
net.append('</svg>')
net = ''.join(net)

def curve(f, x0, x1, base, amp, color):
    pts = []
    for i in range(61):
        x = x0 + (x1 - x0) * i / 60
        pts.append(f'{x:.1f} {base - amp * f(i / 60):.1f}')
    return f'<path d="M{" L".join(pts)}" fill="{color}" fill-opacity=".14" stroke="{color}" stroke-width="2.6" stroke-linejoin="round"/>'
g = lambda m, s: (lambda t: math.exp(-((t - m) / s) ** 2))
ot = (f'<svg width="130" height="84" viewBox="0 0 130 84">'
      + curve(lambda t: .9 * g(.35, .12)(t) + .75 * g(.62, .1)(t), 4, 56, 74, 62, BLUE)
      + curve(lambda t: .65 * g(.38, .14)(t) + .8 * g(.68, .11)(t), 74, 126, 74, 62, ORANGE)
      + f'<line x1="2" y1="75" x2="128" y2="75" stroke="{INK}" stroke-width="2.4"/>'
      + f'<path d="M48 40h12m-5-5l5 5-5 5M82 52h-12m5-5l-5 5 5 5" fill="none" stroke="{GREEN}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>'
      + '</svg>')

# ---------- middle: latent sheet with markers
sheet = f'''<svg width="172" height="132" viewBox="0 0 196 150">
<defs><linearGradient id="lg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#f3e8ff"/><stop offset="1" stop-color="#e9d5ff"/></linearGradient>
<marker id="gh" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="4.2" markerHeight="4.2" orient="auto"><path d="M0 0L10 5L0 10z" fill="{GREEN}"/></marker></defs>
<path d="M10 22 C 50 4 80 40 120 26 C 150 16 170 10 188 20 C 182 60 192 100 186 132 C 160 120 130 138 96 132 C 60 126 40 144 18 130 C 22 96 4 60 10 22 Z" fill="url(#lg)" stroke="#a855f7" stroke-width="2.4" stroke-linejoin="round"/>
<path d="M30 58 l9 -15 l9 15 z" fill="none" stroke="{BLUE}" stroke-width="2.6" stroke-linejoin="round"/>
<path d="M40 106 l9 -9 l9 9 l-9 9 z" fill="none" stroke="{BLUE}" stroke-width="2.6" stroke-linejoin="round"/>
<circle cx="150" cy="42" r="8.5" fill="none" stroke="{ORANGE}" stroke-width="2.6"/>
<path d="M146 86h12M152 80v12" stroke="{ORANGE}" stroke-width="3" stroke-linecap="round"/>
<line x1="60" y1="52" x2="88" y2="46" stroke="{GREEN}" stroke-width="3.2" stroke-linecap="round" marker-end="url(#gh)"/>
<line x1="136" y1="42" x2="106" y2="44" stroke="{GREEN}" stroke-width="3.2" stroke-linecap="round" marker-end="url(#gh)"/>
<line x1="68" y1="104" x2="92" y2="98" stroke="{GREEN}" stroke-width="3.2" stroke-linecap="round" marker-end="url(#gh)"/>
<line x1="138" y1="88" x2="114" y2="94" stroke="{GREEN}" stroke-width="3.2" stroke-linecap="round" marker-end="url(#gh)"/>
</svg>'''

# ---------- right: deployment overlay
cx, cy = 187, 355
arrows = []
for ang in range(0, 360, 45):
    a = math.radians(ang)
    r0, r1 = 52, 118 if ang % 90 == 0 else 128
    sx, sy = cx + r0 * math.cos(a), cy + r0 * math.sin(a) * .8
    ex, ey = cx + r1 * math.cos(a), cy + r1 * math.sin(a) * .8
    arrows.append(f'<line x1="{sx:.1f}" y1="{sy:.1f}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="{ORANGE}" stroke-width="5" stroke-linecap="round" marker-end="url(#oh)"/>')
deploy_over = (
    f'<defs><marker id="oh" viewBox="0 0 10 10" refX="6" refY="5" markerWidth="3.4" markerHeight="3.4" orient="auto"><path d="M0 0L10 5L0 10z" fill="{ORANGE}"/></marker></defs>'
    f'<rect x="{cx - 152}" y="{cy - 120}" width="304" height="226" rx="16" fill="#fff" fill-opacity=".16" stroke="{ORANGE}" stroke-width="2.6" stroke-dasharray="9 7"/>'
    f'<rect x="{cx - 42}" y="{cy - 36}" width="84" height="72" rx="8" fill="none" stroke="{ORANGE}" stroke-width="3"/>'
    f'<path d="M{cx + 40} 198 C {cx + 60} 212 {cx + 64} 222 {cx + 58} 232" fill="none" stroke="{ORANGE}" stroke-width="2.6" marker-end="url(#oh)"/>'
    + ''.join(arrows))

chev = lambda x, y, c: (f'<svg class="abs" style="left:{x}px;top:{y}px" width="26" height="90" viewBox="0 0 26 90">'
                        f'<path d="M4 4 L22 45 L4 86" fill="none" stroke="{c}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/></svg>')

html = f'''<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@500;600;700;800&display=swap" rel="stylesheet">
<style>
html,body{{margin:0}}
body{{width:1120px;height:700px;background:#f4f6fa;font-family:Inter,sans-serif;color:#111827;position:relative;overflow:hidden}}
.abs{{position:absolute}}
.card{{position:absolute;background:#fff;border-radius:20px;box-shadow:0 8px 24px rgba(16,32,64,.10),0 1px 3px rgba(16,32,64,.06);overflow:hidden}}
.shot{{position:relative;width:300px;height:165px;overflow:hidden}}
.shot img{{position:absolute;left:0}}
.shot svg{{position:absolute;left:0;top:0}}
.pill{{position:absolute;background:rgba(255,255,255,.94);border:2px solid;border-radius:999px;padding:4px 12px;font-size:14.5px;font-weight:600;color:#1f2937;white-space:nowrap}}
.data{{display:flex;align-items:center;gap:10px;padding:14px 12px 0 12px}}
.dt{{font-size:21px;font-weight:800;letter-spacing:-.01em}}
.data ul{{margin:6px 0 0;padding:0;list-style:none;font-size:15.5px;font-weight:500;color:#374151;line-height:1.45}}
.data li::before{{content:"";display:inline-block;width:7px;height:7px;border-radius:50%;margin-right:9px;vertical-align:3px;background:currentColor}}
.lbl{{font-size:18px;font-weight:800;text-align:center;line-height:1.2;color:#111827}}
.thumb{{width:70px;height:66px;object-fit:cover;border-radius:10px;border:3px solid;display:block}}
</style></head><body>

<div class="card" style="left:30px;top:30px;width:300px;height:305px">
  <div class="shot"><img src="img/im-002.png" style="width:300px;height:285px;top:-119px">{sim_over}</div>
  {pill(14, 12, 'Densely covered by sim demos', BLUE)}
  <div class="data">{sim_cyl}<div><div class="dt" style="color:{BLUE_D}">Simulation Data</div>
    <ul style="color:{BLUE}"><li><span style="color:{BLUE_D};font-weight:700">Large</span><span style="color:#374151"> number of demos</span></li>
    <li><span style="color:{BLUE_D};font-weight:700">Diverse</span><span style="color:#374151"> settings</span></li></ul></div></div>
</div>
<div class="card" style="left:30px;top:365px;width:300px;height:305px">
  <div class="shot"><img src="img/im-006.png" style="width:300px;height:285px;top:-122px">{real_over}</div>
  {pill(14, 12, 'Sparsely covered by real demos', ORANGE)}
  <div class="data">{real_cyl}<div><div class="dt" style="color:{ORANGE_D}">Real-world Data</div>
    <ul style="color:{ORANGE}"><li><span style="color:{ORANGE_D};font-weight:700">Small</span><span style="color:#374151"> number of demos</span></li>
    <li><span style="color:{ORANGE_D};font-weight:700">Limited</span><span style="color:#374151"> settings</span></li></ul></div></div>
</div>

{chev(338, 135, '#7dd3fc')}
{chev(338, 472, '#fdba74')}

<div class="card" style="left:372px;top:30px;width:348px;height:640px">
  <div style="display:flex;justify-content:center;align-items:flex-start;gap:8px;padding:30px 14px 0">
    <div style="display:flex;flex-direction:column;align-items:center;gap:10px;width:130px">{net}<div class="lbl">Policy<br>Co-Training</div></div>
    <div style="font-size:44px;font-weight:800;color:#111827;margin-top:14px">+</div>
    <div style="display:flex;flex-direction:column;align-items:center;gap:10px;width:140px">{ot}<div class="lbl">Optimal Transport<br>Alignment</div></div>
  </div>
  <svg class="abs" style="left:154px;top:206px" width="40" height="36" viewBox="0 0 40 36"><path d="M8 4h24v12h8L20 34 0 16h8z" fill="#e5e7eb"/></svg>
  <div class="abs" style="left:10px;top:252px;width:328px;display:flex;align-items:center;justify-content:space-between">
    <img class="thumb" src="img/im-010.png" style="border-color:{BLUE}">
    <div>{sheet}</div>
    <img class="thumb" src="img/im-011.png" style="border-color:{ORANGE}">
  </div>
  <div class="abs" style="left:0;width:348px;top:448px;text-align:center;font-family:'Times New Roman',serif;font-size:50px;color:#111827">
    <i>&pi;</i>(<span style="background:#ead7fb;border-radius:10px;padding:0 8px"><i>f</i><sub style="font-size:28px"><i>&phi;</i></sub>(<i>o</i>)</span>)
  </div>
  <div class="abs" style="left:0;width:348px;top:566px;text-align:center;font-size:21px;font-weight:700;color:{PURPLE}">Shared Policy Latent Space</div>
</div>

{chev(728, 305, '#cbd5e1')}

<div class="card" style="left:762px;top:30px;width:328px;height:640px">
  <div style="position:relative;width:328px;height:540px;overflow:hidden">
    <img src="img/im-004.png" style="position:absolute;width:557px;height:529px;left:-185px;top:-52px">
    <div class="abs" style="left:0;top:477px;width:328px;height:63px;background:linear-gradient(#fff0,#fff)"></div>
    <svg width="328" height="540" viewBox="0 0 328 540" style="position:absolute;left:0;top:0">{deploy_over}</svg>
  </div>
  {pill(18, 176, 'Generalize to states seen only in sim', ORANGE)}
  <div style="text-align:center;font-size:24px;font-weight:800;color:{ORANGE_D};margin-top:20px">Real-world Deployment</div>
</div>
</body></html>'''
open(out, 'w').write(html)
