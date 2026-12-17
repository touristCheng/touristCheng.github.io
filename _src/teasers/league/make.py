"""LEAGUE teaser: the simplified Planning / Execution / Skill-learning loop, filled with the original figure's parts."""
import sys
out = sys.argv[1]

PLAN, PLAN_D = '#f6e3c8', '#9a5b13'
EXEC, EXEC_D = '#f6b3c3', '#a3264a'
LEARN, LEARN_D = '#cfe0e9', '#2f5d75'
ARROW = '#9ca3af'
SKILL = {'Pick': '#eab308', 'Insert': '#16a34a', 'Place': '#db2777'}

def net(color, w=78):
    xs, layers = [10, 39, 68], [[14, 39, 64], [8, 28, 50, 70], [22, 56]]
    s = [f'<svg width="{w}" height="{w}" viewBox="0 0 78 78">']
    for li in range(2):
        for a in layers[li]:
            for b in layers[li + 1]:
                s.append(f'<line x1="{xs[li]}" y1="{a}" x2="{xs[li + 1]}" y2="{b}" stroke="{color}" stroke-opacity=".45" stroke-width="1.6"/>')
    for li, ys in enumerate(layers):
        for y in ys:
            s.append(f'<circle cx="{xs[li]}" cy="{y}" r="6.5" fill="#fff" stroke="{color}" stroke-width="3"/>')
    s.append('</svg>')
    return ''.join(s)

def op(name, args, pre, eff):
    return (f'<div class="op"><div><b>{name}</b>({args})</div>'
            f'<div><span class="k">PRE</span> {pre}</div><div><span class="k">EFF</span> {eff}</div></div>')

def thumb(src, name):
    c = SKILL[name]
    return (f'<div class="sk"><div class="skimg"><img src="img/{src}"><div class="badge" style="border-color:{c}">{net(c, 26)}</div></div>'
            f'<div class="skn" style="color:{c}">{name}</div></div>')

chev = '<svg width="22" height="30" viewBox="0 0 22 30"><path d="M4 3l12 12L4 27" fill="none" stroke="#9ca3af" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/></svg>'

def arrow(d, w=8):
    return f'<path d="{d}" fill="none" stroke="{ARROW}" stroke-width="{w}" stroke-linejoin="round" marker-end="url(#ah)"/>'

html = f'''<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@500;600;700;800&family=JetBrains+Mono:wght@500;700&display=swap" rel="stylesheet">
<style>
html,body{{margin:0}}
body{{width:1120px;height:700px;background:#f4f6fa;font-family:Inter,sans-serif;color:#111827;position:relative;overflow:hidden}}
.abs{{position:absolute}}
.card{{position:absolute;background:#fff;border-radius:20px;box-shadow:0 8px 24px rgba(16,32,64,.10),0 1px 3px rgba(16,32,64,.06);overflow:hidden}}
.hd{{height:50px;display:flex;align-items:center;justify-content:center;font-size:25px;font-weight:800;letter-spacing:-.01em}}
.op{{font-family:"JetBrains Mono",monospace;font-size:15px;line-height:1.55;background:#f3f4f6;border-radius:10px;padding:10px 14px;color:#4b5563;white-space:nowrap}}
.op b{{color:#1d4ed8}}
.k{{color:#9ca3af}}
.goal{{font-family:"JetBrains Mono",monospace;font-size:13.5px;color:#374151;border:2px dashed #d1d5db;border-radius:10px;padding:6px 12px;white-space:nowrap}}
.goal b{{font-family:Inter;font-weight:800;color:#111827}}
.planner{{background:#e8edf5;border:2px solid #cbd5e1;border-radius:12px;padding:6px 12px;font-size:16px;font-weight:700;color:#334155;white-space:nowrap}}
.sk{{display:flex;flex-direction:column;align-items:center;gap:5px}}
.skimg{{position:relative;width:94px;height:110px}}
.skimg img{{width:94px;height:110px;object-fit:cover;border-radius:12px;display:block}}
.badge{{position:absolute;left:5px;top:5px;width:30px;height:30px;border-radius:8px;background:#fff;border:2px solid;display:flex;align-items:center;justify-content:center}}
.skn{{font-size:16px;font-weight:800}}
.lab{{position:absolute;font-size:19px;font-weight:700;color:#4b5563;white-space:nowrap}}
.sub{{font-size:15px;font-weight:600;color:#6b7280}}
</style></head><body>

<svg class="abs" style="left:0;top:0" width="1120" height="700" viewBox="0 0 1120 700">
<defs><marker id="ah" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="3" markerHeight="3" orient="auto"><path d="M0 0L10 5L0 10z" fill="{ARROW}"/></marker></defs>
{arrow('M574 112 H 850 V 196')}
{arrow('M850 548 V 600 H 582')}
{arrow('M170 320 V 380')}
{arrow('M330 384 V 324')}
</svg>
<span class="lab" style="left:640px;top:76px">Skill instantiation</span>
<span class="lab" style="left:612px;top:616px">Feedback &amp; Initialization</span>
<span class="lab" style="left:48px;top:338px">Abstraction</span>
<span class="lab" style="left:350px;top:338px">Integration</span>

<!-- Planning -->
<div class="card" style="left:30px;top:30px;width:530px;height:270px">
  <div class="hd" style="background:{PLAN};color:{PLAN_D}">Planning</div>
  <div style="display:flex;align-items:center;gap:8px;padding:20px 18px 0">
    <div class="goal"><b>Goal</b> In(peg1,hole1) &and; In(peg2,hole2)</div>
    <svg width="26" height="20" viewBox="0 0 26 20"><path d="M2 10h18M14 4l6 6-6 6" fill="none" stroke="#9ca3af" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/></svg>
    <div class="planner">Task Planner</div>
  </div>
  <div class="sub" style="padding:20px 20px 8px">Symbolic task plan</div>
  <div style="display:flex;align-items:center;gap:6px;padding:0 18px">
    {op('Pick', 'peg2', 'P4(peg2)', 'P2(peg2)')}
    {chev}<span style="color:#9ca3af;font-weight:800;font-size:20px">&middot;&middot;&middot;</span>{chev}
    {op('Insert', 'peg1, hole1', 'P1(peg1)', 'P3(hole1)')}
  </div>
</div>

<!-- Skill learning -->
<div class="card" style="left:30px;top:400px;width:530px;height:270px">
  <div class="hd" style="background:{LEARN};color:{LEARN_D}">Skill Learning</div>
  <div style="display:flex;align-items:center;padding:14px 14px 0 18px;gap:14px">
    <div style="display:flex;flex-direction:column;align-items:center;gap:8px">
      <div style="display:flex;align-items:center;gap:8px">
        <img src="img/im-000.png" style="width:60px;height:60px;mix-blend-mode:multiply;filter:contrast(1.08)">
        <svg width="34" height="26" viewBox="0 0 34 26"><path d="M3 8h26M23 3l6 5-6 5M31 18H5M11 13l-6 5 6 5" fill="none" stroke="#374151" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>
        {net('#f59e0b', 60)}
      </div>
      <div class="sub" style="text-align:center">RL with rewards from<br>symbolic operators</div>
    </div>
    <div style="width:1.5px;align-self:stretch;background:#e5e7eb;margin:4px 0 8px"></div>
    <div style="display:flex;flex-direction:column;gap:6px;align-items:center"><div class="sub">Skill library</div><div style="display:flex;gap:9px">
      {thumb('im-003.png', 'Pick')}{thumb('im-005.png', 'Place')}{thumb('im-004.png', 'Insert')}
    </div></div>
  </div>
</div>

<!-- Task execution -->
<div class="card" style="left:600px;top:200px;width:490px;height:348px">
  <div class="hd" style="background:{EXEC};color:{EXEC_D}">Task Execution</div>
  <div style="display:flex;align-items:center;justify-content:center;gap:8px;padding:70px 18px 0">
    <img src="img/im-001.png" style="width:190px;height:158px;object-fit:cover;border-radius:12px">
    <div style="display:flex;align-items:center">{chev}<span style="color:#9ca3af;font-weight:800;font-size:18px">&middot;&middot;&middot;</span>{chev}</div>
    <img src="img/im-002.png" style="width:190px;height:158px;object-fit:cover;border-radius:12px">
  </div>
</div>
</body></html>'''
open(out, 'w').write(html)
