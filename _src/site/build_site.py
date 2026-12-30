import glob, hashlib, json, os, re, sys, html

SITE = sys.argv[1]
D = json.load(open(sys.argv[2]))

BY_ID = {p['id']: p for p in D['all']}
# Extra links not yet in the CV (from the lab website data)
BY_ID['human2any']['links'].insert(0, ('pdf', 'https://arxiv.org/abs/2606.28813'))
BY_ID['dreamrehearse']['links'].append(('project', 'https://hychen-naza.github.io/vwm/'))
BY_ID['lilovla']['links'].append(('code', 'https://github.com/YY-GX/LiLo-VLA'))

LABEL = {'pdf': 'PDF', 'project': 'Project', 'code': 'Code'}
SHORT = {
    'human2any': 'Human2Any', 'egoengine': 'EgoEngine', 'league': 'LEAGUE', 'nod': 'NOD-TAMP',
    'ot-sim2real': 'Sim-Real Co-Training', 'cont': 'Continual Skills', 'dexscaleagent': 'DexScale-Agent',
    'ethogram': 'Ethogram', 'lilovla': 'LiLo-VLA', 'invar': 'INVAR', 'dreamrehearse': 'DreamRehearse',
    'ucsnet': 'UCSNet', 'vidcap': 'Sport Video Captioning', 'regrasp': 'Regrasp', 'field': 'Neural Field Dynamics',
    'egomimic': 'EgoMimic', 'gensim': 'Active GenSim', 'actdiff': 'Active Perception', 'survey': 'TAMP Survey',
    'legibility': 'Legibility Diffuser', 'discern': 'Learning to Discern', 'normal': 'Normal-Assisted Stereo',
    'cosrec': 'CosRec', 'graphvidcap': 'Graph Captioning', 'hash': 'Progressive Hashing', 'dr2': 'DR²',
    'reid': 'Pose-Transfer Re-ID', 'vidpred': 'Video Prediction',
}

def versioned(rel):
    # content hash as a query string, so browsers drop cached copies when the file changes
    return f'{rel}?v={hashlib.sha1(open(f"{SITE}/{rel}", "rb").read()).hexdigest()[:8]}'

def teaser(pid):
    for ext in ('mp4', 'svg', 'jpg'):
        if os.path.exists(f'{SITE}/assets/teasers/{pid}.{ext}'):
            src = versioned(f'assets/teasers/{pid}.{ext}')
            if ext == 'mp4':
                return f'<video class="teaser" src="{src}" autoplay muted loop playsinline aria-hidden="true"></video>'
            return f'<img class="teaser" src="{src}" alt="" loading="lazy">'
    return f'<div class="teaser teaser-ph" aria-hidden="true"><span>{html.escape(SHORT.get(pid, ""))}</span></div>'

def year(p):
    m = re.search(r'(20\d\d)', p['venues'][0][0])
    return int(m.group(1)) if m else 9999

def award_html(a, venue):
    """Main-conference/journal recognition in deep red, workshop recognition in gray."""
    if not a: return ''
    head, _, rest = a.partition(',')
    rest = f' <span class="award-note">{html.escape(rest.strip())}</span>' if rest else ''
    ws = ' workshop' if 'Workshop' in venue else ''
    return f' <span class="award{ws}">{html.escape(head.strip())}</span>{rest}'

# The robots each paper reports real-robot results on, shown as its "Real robot" line.
TIANJI, RBY1, FRANKA, UR5, VIPERX, YAM = 'Tianji + Sharpa Hands', 'RBY-1 + XHAND', 'Franka Panda', 'UR5', 'ViperX', 'YAM'
ROBOTS = {'dexscaleagent': [TIANJI], 'ethogram': [TIANJI], 'dreamrehearse': [TIANJI], 'invar': [TIANJI, YAM],
          'human2any': [FRANKA, RBY1], 'egoengine': [RBY1], 'league': [FRANKA], 'nod': [FRANKA], 'ot-sim2real': [FRANKA],
          'lilovla': [FRANKA], 'cont': [FRANKA], 'gensim': [FRANKA], 'field': [FRANKA], 'egomimic': [VIPERX], 'regrasp': [UR5]}

def clip_robot(f):
    """The real robot in a clip of assets/directions, '' for simulated, synthesized or human footage."""
    group, n = re.match(r'([a-z]+)-(\d+)', os.path.basename(f)).groups()
    return {'dexterity': TIANJI, 'data': TIANJI, 'yam': YAM, 'regrasp': UR5, 'composition': RBY1 if n == '7' else FRANKA,
            'human': {'6': RBY1, '7': VIPERX, '9': RBY1, '10': RBY1, '11': FRANKA, '12': FRANKA}.get(n, ''),
            'representation': {'4': FRANKA, '5': FRANKA}.get(n, '')}.get(group, '')

def badge(robot):
    return (f'<span class="robot-badge"{"" if robot else " hidden"}><span class="robot-dot"></span>'
            f'<span class="robot-name">{html.escape(robot)}</span></span>')

def pub_html(p, with_id):
    (v0, a0), extra = p['venues'][0], p['venues'][1:]
    status = ' status' if v0 == 'In Submission' else ''
    lines = [f'<div class="venue"><span class="venue-main{status}">{html.escape(v0)}</span>{award_html(a0, v0)}</div>']
    for v, a in extra:
        lines.append(f'<div class="venue venue-sub">{html.escape(v)}{award_html(a, v)}</div>')
    links = ''.join(f'<a class="btn" href="{html.escape(u)}">{LABEL.get(l, l)}</a>' for l, u in p['links'])
    links = f'<div class="links">{links}</div>' if links else ''
    tldr = f'<p class="tldr"><b>TL;DR</b> {html.escape(p["tldr"], quote=False)}</p>' if p.get('tldr') else ''
    robots = (f'<div class="robots"><span class="robot-dot"></span>Real robot: {html.escape(", ".join(ROBOTS[p["id"]]))}</div>'
              if p['id'] in ROBOTS else '')
    idattr = f' id="pub-{p["id"]}"' if with_id else ''
    return f'''<li class="pub"{idattr}>
  {teaser(p['id'])}
  <div class="pub-body">
    <h3 class="pub-title">{p['title']}</h3>
    <p class="authors">{p['authors']}</p>
    {''.join(lines)}
    {robots}
    {tldr}
    {links}
  </div>
</li>'''

selected = [BY_ID[i] for i in D['selected']]
allp = sorted(D['all'], key=lambda p: -year(p))  # stable: keeps CV order within a year
sel_html = '\n'.join(pub_html(p, True) for p in selected)
all_html = '\n'.join(pub_html(p, False) for p in allp)

# Research experience: one thesis sentence over two pillars. Each card: (clips, title, one sentence naming its papers
# as [pub id], which become links to them, selected publications shown as chips). Clips are real-robot videos
# assets/directions/<group>-<n>.mp4 made by _src/teasers/directions/make.py, given as (group, clip numbers or None for
# all), played in this order. A paper spanning several directions is listed under each. Dexterous manipulation is
# the testbed across the cards rather than a card of its own.
THESIS = ('Robot foundation models are bottlenecked by both data acquisition and compositional generalization. I address '
          'both with <b>data engines</b>—scaling demonstrations beyond teleoperation—and <b>structured representations '
          'and skills</b> that recombine across task orders, layouts, and embodiments, validated across real robots, '
          'including dexterous hands.')
DIRECTIONS = [
    # Ethogram's room of robots, then the bimanual pan flip (dexterity-3), the scissors cut (dexterity-2), the plant spray (dexterity-9) and DreamRehearse's
    # tongs (dexterity-8) first, then a few single-hand tasks
    ([('mosaic', None), ('dexterity', [3, 2, 9, 8, 1]), ('data', [5]), ('dexterity', [5]), ('data', [9, 7])],
     'Robot Data Engines',
     'Where robot data comes from: generating demonstrations from agentic simulation pipelines '
     '([dexscaleagent], [ethogram]), egocentric human videos ([egoengine]), and video world models '
     '([dreamrehearse]), and curating the training data ([gensim], [ethogram]) for dexterous robot policies and '
     'foundation models (WAM, VLA) so data scales beyond teleoperation.',
     ['dexscaleagent', 'ethogram', 'egoengine', 'dreamrehearse', 'gensim']),
    # the human cut beside the robot's replay of it (human-6), then EgoEngine's mosaic; not the Franka tabletop clips (human-11, -12)
    ([('human', [6]), ('egoengine', None), ('human', [1, 2, 3, 4, 5, 7, 8, 9, 10])],
     'Learning from Human Data',
     'From fine-grained human action understanding ([vidcap]) to using egocentric human videos as robot training '
     'signal: co-training policies across human and robot data ([egomimic]), converting them into dexterous '
     'demonstrations ([egoengine]), and learning object-centric interaction priors that transfer across embodiments '
     'without robot demonstrations ([human2any]).',
     ['egomimic', 'egoengine', 'human2any', 'vidcap']),
    ([('representation', None)],
     'Representation Learning',
     'Generalizable representations bridging perception and robot learning: domain-randomized visual features for '
     'zero-shot sim-to-real ([invar]), aligned sim-real feature spaces for OOD generalization '
     '([ot-sim2real]), adaptive cost volumes for efficient stereo ([ucsnet]), shape-transferable neural object '
     'descriptors ([nod]), and convolutional density fields for granular dynamics sim-to-real ([field]).',
     ['invar', 'ot-sim2real', 'ucsnet', 'nod', 'field']),
    ([('composition', None)],
     'Compositional Generalization',
     'Frameworks for scalable, long-horizon skill composition: continual skill growth '
     '([league]), automated via LLM-generated abstractions and rewards ([cont]), motion adaptation ([nod]), '
     'foundation model chaining ([lilovla]), and interaction priors from human videos '
     '([human2any]), for generalizing across novel task orders, scene layouts, and embodiments.',
     ['league', 'cont', 'nod', 'lilovla', 'human2any']),
]
ARROW = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="{}"/></svg>'

def group_clips(name, keep):
    """A clip group's files, each [robot] or [robot, human] for a pair: all in number order, or the numbers in keep in
    that order (a number may repeat, to show a clip more often)."""
    clips = {}
    for f in glob.glob(f'{SITE}/assets/directions/{name}-*.mp4'):
        n, side = re.fullmatch(rf'{name}-(\d+)(?:-(human|robot))?\.mp4', os.path.basename(f)).groups()
        clips.setdefault(int(n), {})[side] = versioned(os.path.relpath(f, SITE))
    order = sorted(clips) if keep is None else keep
    return [[clips[n][None]] if None in clips[n] else [clips[n]['robot'], clips[n]['human']] for n in order]

def card_media(groups):
    """The card's clips played in turn in one video (the script below swaps the source), arrows when there are several.
    A <n>-human / <n>-robot pair plays the robot clip under the human one, which shows left of a moving cut."""
    clips = [c for name, keep in groups for c in group_clips(name, keep)]
    first = clips[0]
    human = f' src="{first[1]}" autoplay' if len(first) > 1 else ''
    out = [f'<video class="robot" src="{first[0]}" autoplay muted playsinline aria-hidden="true"></video>',
           f'<video class="human"{human} muted playsinline aria-hidden="true"></video><span class="cut"></span>']
    if len(clips) > 1:
        out.append(f'<button class="clip-nav prev" type="button" aria-label="Previous clip">{ARROW.format("M15 5l-7 7 7 7")}</button>'
                   f'<button class="clip-nav next" type="button" aria-label="Next clip">{ARROW.format("M9 5l7 7-7 7")}</button>')
    pair = ' compare' if len(first) > 1 else ''
    robots = [clip_robot(c[0]) for c in clips]
    return (f'<div class="direction-media{pair}" data-clips=\'{json.dumps(clips)}\' data-robots=\'{json.dumps(robots)}\'>'
            f'{"".join(out)}{badge(robots[0])}</div>')

CLIP_JS = """<script>
document.querySelectorAll('.direction-media').forEach(m => {
  const clips = JSON.parse(m.dataset.clips), [robot, human] = m.querySelectorAll('video');
  const robots = JSON.parse(m.dataset.robots), badge = m.querySelector('.robot-badge');
  let i = 0, held = false;
  const play = v => v.play().catch(() => {});  // a newer source interrupting a pending play is expected
  const show = k => {
    i = (k + clips.length) % clips.length;
    const [r, h] = clips[i];
    m.classList.toggle('compare', !!h);
    robot.src = r; play(robot);
    badge.hidden = !robots[i]; badge.lastElementChild.textContent = robots[i];
    if (h) { human.src = h; play(human); } else { human.pause(); human.removeAttribute('src'); }
  };
  robot.addEventListener('ended', () => show(i + 1));
  m.querySelector('.prev')?.addEventListener('click', () => show(i - 1));
  m.querySelector('.next')?.addEventListener('click', () => show(i + 1));
  // browsers pause muted video in background tabs: on return, go on from where the card stopped
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) robot.ended ? show(i + 1) : (play(robot), clips[i][1] && play(human));
  });
  const cut = p => m.style.setProperty('--cut', p + '%');
  m.addEventListener('pointermove', e => {
    held = !e.target.closest('button');
    const r = m.getBoundingClientRect();
    if (held) cut(Math.min(100, Math.max(0, 100 * (e.clientX - r.left) / r.width)));
  });
  m.addEventListener('pointerleave', () => { held = false; });
  const sweep = t => { if (!held && clips[i][1]) cut(50 + 40 * Math.sin(t / 1300)); requestAnimationFrame(sweep); };
  requestAnimationFrame(sweep);
});
</script>"""

# A card's sentence is hidden until its title is clicked; clicking again hides it.
FOLD_JS = """<script>
document.querySelectorAll('.direction .fold').forEach(fold => {
  const card = fold.closest('.direction');
  fold.addEventListener('click', () => {
    const open = !card.classList.contains('open');
    card.classList.toggle('open', open);
    fold.setAttribute('aria-expanded', open);
  });
});
</script>"""

def pub_name(pid, cls=''):
    """A publication's short name, linking to it in the selected list; one not listed there links to its project page
    (else its first link) in a new tab, and is plain text if it has no links."""
    attr = f' class="{cls}"' if cls else ''
    if pid in D['selected']:
        return f'<a{attr} href="#pub-{pid}">{html.escape(SHORT[pid])}</a>'
    links = dict(BY_ID[pid]['links'])
    url = links.get('project') or next(iter(links.values()), None)
    if url:
        return f'<a{attr} href="{html.escape(url)}" target="_blank" rel="noopener">{html.escape(SHORT[pid])}</a>'
    return f'<span{attr}>{html.escape(SHORT[pid])}</span>'

def pub_line(pid):
    """A card's publication on one row: its name, its venue, then its recognitions styled as in the publication list,
    the main venue's award first, then the workshop ones, each with its conference ("CoRL Workshop Oral"), repeats counted."""
    (v0, a0), extra = BY_ID[pid]['venues'][0], BY_ID[pid]['venues'][1:]
    status = ' status' if v0 == 'In Submission' else ''
    awards = [award_html(re.sub(r' presentation$', '', a0.partition(',')[0]), v0)] if a0 else []
    ws = [f"{v.split()[0]} Workshop {re.sub(r' presentation$', '', a)}" for v, a in extra if a]
    for a in dict.fromkeys(ws):
        n = ws.count(a)
        awards.append(award_html(f'{n}× {a}' if n > 1 else a, 'Workshop'))
    return (f'<li>{pub_name(pid)} <span class="venue-main{status}">{html.escape(v0)}</span>'
            f'{"".join(awards)}</li>')

def named(text):
    """A card sentence with each [pub id] turned into a chip linking to that publication, as under the card. In a
    parenthesized group the opening parenthesis stays with the first chip and the closing one with the last, so no
    line starts with a parenthesis; the group may still break between chips."""
    chip = lambda pid: pub_name(pid, 'chip')
    def group(m):
        ids = re.findall(r'\[([\w-]+)\]', m[1])
        if len(ids) == 1:
            return f'<span class="nowrap">({chip(ids[0])})</span>'
        mid = ''.join(f', {chip(k)}' for k in ids[1:-1])
        return f'<span class="nowrap">({chip(ids[0])}</span>{mid}, <span class="nowrap">{chip(ids[-1])})</span>'
    text = html.escape(text)
    text = re.sub(r'\((\[[\w-]+\](?:, \[[\w-]+\])*)\)', group, text)
    return re.sub(r'\[([\w-]+)\]', lambda m: chip(m[1]), text)

def card_title(title):
    """A card's title, also the switch that shows or hides its sentence; the chevron turns when it is open."""
    return (f'<h3><button class="fold" type="button" aria-expanded="false">{title}'
            f'<span class="chev">{ARROW.format("M6 9l6 6 6-6")}</span></button></h3>')

directions_html = '\n'.join(f'''<article class="direction">
  {card_media(video)}
  <div class="direction-body">
    {card_title(title)}
    <p class="direction-text">{named(text)}</p>
    <ul class="direction-pubs">{''.join(pub_line(p) for p in pubs)}</ul>
  </div>
</article>''' for video, title, text, pubs in DIRECTIONS)

# Real-World Deployment: one tile per robot, the first two large, each playing its clips in turn: (clip group, number, task, paper)
DEPLOY = ('Methods from my work have been deployed on <b>six real-robot platforms</b>, from a single arm with a gripper to '
          'bimanual and humanoid robots with <b>dexterous hands</b>.')
WALL = [
    [('dexterity', 2, 'Cutting with scissors', 'dexscaleagent'), ('dexterity', 3, 'Serving from a pan', 'dexscaleagent'),
     ('dexterity', 1, 'Hammering', 'dexscaleagent'), ('dexterity', 9, 'Spraying a plant', 'dexscaleagent')],
    [('human', 10, 'Rolling dough', 'human2any'), ('human', 9, 'Pouring', 'human2any')],
    [('composition', 9, 'Hanging a mug', 'human2any'), ('composition', 1, 'Making coffee', 'nod'),
     ('representation', 4, 'Sweeping a pile', 'field')],
    [('regrasp', 1, 'Regrasping a spoon', 'regrasp'), ('regrasp', 2, 'Regrasping a wrench', 'regrasp')],
    [('human', 7, 'Bagging groceries', 'egomimic')],
    [('yam', 1, 'Putting a bottle in a bin', 'invar')],
]
def wall_tile(clips):
    """A tile links to the paper of the clip it is playing."""
    clips = [(group_clips(group, [n])[0][0], task, f'#pub-{pid}') for group, n, task, pid in clips]
    src, task, href = clips[0]
    return (f'<a class="wall-tile" href="{href}" data-clips=\'{json.dumps(clips)}\'>'
            f'<video src="{src}" autoplay muted playsinline aria-hidden="true"></video>'
            f'{badge(clip_robot(src))}<span class="wall-task">{html.escape(task)}</span></a>')
wall_html = ''.join(wall_tile(clips) for clips in WALL)

WALL_JS = """<script>
document.querySelectorAll('.wall-tile').forEach(tile => {
  const clips = JSON.parse(tile.dataset.clips), video = tile.querySelector('video'), task = tile.querySelector('.wall-task');
  let i = 0;
  const next = () => {
    i = (i + 1) % clips.length;
    [video.src, task.textContent, tile.href] = clips[i];
    video.play().catch(() => {});
  };
  video.addEventListener('ended', next);
  // as for the cards: go on from where the tile stopped after a background tab
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) video.ended ? next() : video.play().catch(() => {});
  });
});
</script>"""

ICON = {
 'mail': '<path d="M4 6h16v12H4z"/><path d="m4 7 8 6 8-6"/>',
 'scholar': '<path d="M2 9.5 12 4l10 5.5-10 5.5z"/><path d="M6 11.7V16c0 1.5 2.7 3 6 3s6-1.5 6-3v-4.3"/>',
 'github': '<path d="M9 19c-4.3 1.4-4.3-2.5-6-3m12 5v-3.5c0-1 .1-1.4-.5-2 2.8-.3 5.5-1.4 5.5-6a4.6 4.6 0 0 0-1.3-3.2 4.2 4.2 0 0 0-.1-3.2s-1.1-.3-3.5 1.3a12.3 12.3 0 0 0-6.2 0C6.5 2.8 5.4 3.1 5.4 3.1a4.2 4.2 0 0 0-.1 3.2A4.6 4.6 0 0 0 4 9.5c0 4.6 2.7 5.7 5.5 6-.6.6-.6 1.2-.5 2V21"/>',
 'x': '<path d="M4 4l16 16M20 4 4 20"/>',
 'linkedin': '<path d="M16 8a6 6 0 0 1 6 6v7h-4v-7a2 2 0 0 0-4 0v7h-4v-7a6 6 0 0 1 6-6z"/><path d="M2 9h4v12H2z"/><circle cx="4" cy="4" r="2"/>',
 'cv': '<path d="M14 3H6v18h12V7z"/><path d="M14 3v4h4M9 12h6M9 16h6"/>',
}
def icon(n): return f'<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ICON[n]}</svg>'

SOCIAL = [('mail', 'Email', 'mailto:shuocheng@gatech.edu'),
          ('scholar', 'Google Scholar', 'https://scholar.google.com/citations?user=5CL_0qMAAAAJ'),
          ('github', 'GitHub', 'https://github.com/touristCheng'),
          ('linkedin', 'LinkedIn', 'https://www.linkedin.com/in/shuo-sean-cheng-002a46253/'),
          ('x', 'X / Twitter', 'https://x.com/ShuoCheng94'),
          ('cv', 'CV', 'assets/cv.pdf')]
social_html = ''.join(f'<a class="social" href="{u}">{icon(i)}<span>{l}</span></a>' for i, l, u in SOCIAL)

# TODO(verify): news dates are approximate placeholders.
NEWS = [
 ('Oct 2026', 'LiLo-VLA received the <b>Best Paper Award</b> at the IROS 2026 Workshop on Compositional and Modular Learning.'),
 ('2026', '<a href="#pub-human2any">Human2Any</a> and <a href="#pub-egoengine">EgoEngine</a> accepted to <b>CoRL 2026</b>.'),
 ('2026', '<a href="#pub-cont">Continual Robot Learning</a> accepted to <b>TMLR</b> with J2C Certification; to be presented at NeurIPS 2026.'),
 ('Jul 2026', 'Human2Any and EgoEngine selected as <b>oral presentations</b> at RSS 2026 workshops.'),
 ('May 2026', 'Started a research internship at <b>Amazon FAR</b>, working on dexterous manipulation and agentic robotics.'),
 ('Sep 2025', '<a href="#pub-ot-sim2real">Sim-and-real policy co-training</a> accepted to <b>NeurIPS 2025</b>.'),
]
news_html = '\n'.join(f'<li><span class="date">{d}</span><span>{t}</span></li>' for d, t in NEWS)

EXP = [
 ('Amazon (FAR)', 'Research Intern', 'May 2026 – Nov. 2026', 'Dexterous manipulation and agentic robotics.'),
 ('NVIDIA (SRL)', 'Research Intern', 'June 2024 – Nov. 2024', 'Large-scale imitation learning with simulation data generation and sim-to-real policy transfer.'),
 ('ByteDance', 'Computer Vision Engineer', 'June 2020 – July 2022', 'Virtual human modeling and 3D perception.'),
 ('SenseTime', 'Research Intern', 'Mar. 2018 – Aug. 2018', 'Large-scale learning for pedestrian attribute recognition.'),
 ('Horizon Robotics', 'Research Intern', 'Feb. 2017 – July 2017', 'Visual recognition for autonomous driving.'),
]
EDU = [
 ('Georgia Institute of Technology', 'Ph.D. in Computer Science', 'Aug. 2022 – present'),
 ('University of California San Diego', 'M.S. in Computer Science', 'Sep. 2018 – June 2020'),
 ('University of Electronic Science and Technology of China', 'B.Eng. in Internet of Things Engineering', 'Sep. 2013 – June 2017'),
]
exp_html = '\n'.join(f'<li><div class="row"><span class="org">{o}</span><span class="muted">{d}</span></div><div class="role">{r}</div><div class="muted">{x}</div></li>' for o, r, d, x in EXP)
edu_html = '\n'.join(f'<li><div class="row"><span class="org">{o}</span><span class="muted">{d}</span></div><div class="role">{r}</div></li>' for o, r, d in EDU)

page = f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Shuo Cheng</title>
<meta name="description" content="Shuo Cheng — Ph.D. student at Georgia Tech working on robot learning, robot data engines, and sim-to-real transfer.">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{versioned("style.css")}">
</head>
<body>
<header class="topbar">
  <nav class="wrap nav" aria-label="Sections">
    <a class="brand" href="#about">Shuo Cheng</a>
    <div class="nav-links">
      <a href="#research">Research</a><a href="#deployment">Deployment</a><a href="#publications">Publications</a><a href="#experience">Experience</a><a href="#service">Service</a>
    </div>
  </nav>
</header>

<main class="wrap">
<section id="about" class="hero">
  <img class="photo" src="assets/img/photo.jpg" alt="Portrait of Shuo Cheng">
  <div>
    <h1>Shuo Cheng</h1>
    <p class="subtitle">Ph.D. Student in Computer Science, Georgia Tech</p>
    <p class="callout"><b>I am on the job market.</b> Feel free to <a href="mailto:shuocheng@gatech.edu">reach out</a>!</p>
    <div class="socials">{social_html}</div>
  </div>
</section>

<section class="bio">
  <p>I am a fifth-year Ph.D. student at <a href="https://www.gatech.edu/">Georgia Tech</a>, advised by Prof. <a href="https://faculty.cc.gatech.edu/~danfei/">Danfei Xu</a>. My research focuses on robot learning: building <b>data engines</b> that turn simulation, human videos, and world models into scalable robot data, and developing <b>generalizable representations and compositional skills</b> for long-horizon manipulation.</p>
  <p>Previously, I interned at Amazon FAR and NVIDIA SRL, and worked as a computer vision engineer at ByteDance. Before Georgia Tech, I was fortunate to work with Prof. Hao Su, Prof. Ravi Ramamoorthi, Prof. Lin Shao, and Prof. Bingbing Ni.</p>
</section>

<section id="research">
  <h2>Research Experience</h2>
  <p class="thesis">{THESIS}</p>
  <div class="directions">
{directions_html}
  </div>
</section>

<section id="deployment">
  <h2>Real-World Deployment</h2>
  <p class="thesis">{DEPLOY}</p>
  <div class="wall">{wall_html}</div>
</section>

<section id="publications">
  <h2>Selected Publications</h2>
  <p class="muted small">* equal contribution &nbsp;·&nbsp; † equal advising</p>
  <ul class="pubs">
{sel_html}
  </ul>
</section>

<section id="experience">
  <h2>Experience</h2>
  <ul class="timeline">
{exp_html}
  </ul>
  <h3 class="sub">Education</h3>
  <ul class="timeline">
{edu_html}
  </ul>
</section>

<section id="service">
  <h2>Service</h2>
  <p><b>Reviewer:</b> RSS, CoRL, ICRA, IROS, IJRR, RA-L, NeurIPS, ICML, ICLR, CVPR, ICCV, ECCV, T-PAMI</p>
  <p><b>Co-organizer:</b> Learning for Task and Motion Planning Workshop, RSS 2023</p>
</section>
</main>

<footer class="wrap footer muted small">© 2026 Shuo Cheng · Last updated Dec 2026</footer>
{CLIP_JS}
{WALL_JS}
{FOLD_JS}
</body>
</html>
'''
open(f'{SITE}/index.html', 'w').write(page)
print('selected', len(selected), 'all', len(allp), 'directions', len(DIRECTIONS))
