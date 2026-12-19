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
    'ucsnet': 'UCSNet', 'vidcap': 'Sports Captioning', 'regrasp': 'Regrasp', 'field': 'Neural Field Dynamics',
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

def award_html(a):
    if not a: return ''
    head, _, rest = a.partition(',')
    rest = f' <span class="award-note">{html.escape(rest.strip())}</span>' if rest else ''
    return f' <span class="award">{html.escape(head.strip())}</span>{rest}'

def pub_html(p, with_id):
    (v0, a0), extra = p['venues'][0], p['venues'][1:]
    status = ' status' if v0 == 'In Submission' else ''
    lines = [f'<div class="venue"><span class="venue-main{status}">{html.escape(v0)}</span>{award_html(a0)}</div>']
    for v, a in extra:
        lines.append(f'<div class="venue venue-sub">{html.escape(v)}{award_html(a)}</div>')
    links = ''.join(f'<a class="btn" href="{html.escape(u)}">{LABEL.get(l, l)}</a>' for l, u in p['links'])
    links = f'<div class="links">{links}</div>' if links else ''
    idattr = f' id="pub-{p["id"]}"' if with_id else ''
    return f'''<li class="pub"{idattr}>
  {teaser(p['id'])}
  <div class="pub-body">
    <h3 class="pub-title">{p['title']}</h3>
    <p class="authors">{p['authors']}</p>
    {''.join(lines)}
    {links}
  </div>
</li>'''

selected = [BY_ID[i] for i in D['selected']]
allp = sorted(D['all'], key=lambda p: -year(p))  # stable: keeps CV order within a year
sel_html = '\n'.join(pub_html(p, True) for p in selected)
all_html = '\n'.join(pub_html(p, False) for p in allp)

# Research experience: (real-robot clips assets/directions/<name>-<n>.mp4, made by _src/teasers/directions/make.py,
# title, one sentence, selected publications shown as chips)
DIRECTIONS = [
    ('data', 'Robot Data Engines',
     'Generating and curating training data for robot foundation models (VLA, WAM) from simulation, human videos, '
     'and video world models.',
     ['dexscaleagent', 'ethogram', 'egoengine', 'dreamrehearse', 'ot-sim2real', 'invar']),
    ('dexterity', 'Dexterous Manipulation',
     'Learning and deploying real-world multi-fingered manipulation policies using data from simulation agents, '
     'retargeted human videos, and video models.',
     ['dexscaleagent', 'ethogram', 'egoengine', 'invar', 'dreamrehearse']),
    ('human', 'Learning from Human Data',
     'Turning egocentric human videos into robot demonstrations, and transferring human skills to robots '
     'with different bodies.',
     ['egoengine', 'egomimic', 'human2any']),
    ('composition', 'Compositional Generalization',
     'Spatially and temporally structured skill representations, and learning paradigms that let these skills '
     'recombine to solve new long-horizon tasks.',
     ['league', 'nod', 'human2any', 'lilovla', 'cont']),
]
ARROW = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><path d="{}"/></svg>'

def card_media(name):
    """The card's clips as slides shown one at a time (the script below advances them), arrows when there are several.
    A <n>-human / <n>-robot pair is one slide: the robot clip under the human one, which shows left of a moving cut."""
    slides = {}
    for f in glob.glob(f'{SITE}/assets/directions/{name}-*.mp4'):
        n, side = re.fullmatch(rf'{name}-(\d+)(?:-(human|robot))?\.mp4', os.path.basename(f)).groups()
        slides.setdefault(int(n), {})[side] = versioned(os.path.relpath(f, SITE))
    out = []
    for k, n in enumerate(sorted(slides)):
        first, clip = k == 0, slides[n]
        on = ' on' if first else ''
        load = 'autoplay' if first else 'preload="none"'
        video = lambda src, cls: f'<video class="{cls}" src="{src}" {load} muted playsinline aria-hidden="true"></video>'
        if None in clip:
            out.append(video(clip[None], f'slide{on}'))
        else:
            out.append(f'<div class="slide compare{on}">{video(clip["robot"], "robot")}{video(clip["human"], "human")}'
                       f'<span class="cut"></span></div>')
    if len(slides) > 1:
        out.append(f'<button class="clip-nav prev" type="button" aria-label="Previous clip">{ARROW.format("M15 5l-7 7 7 7")}</button>'
                   f'<button class="clip-nav next" type="button" aria-label="Next clip">{ARROW.format("M9 5l7 7-7 7")}</button>')
    return f'<div class="direction-media">{"".join(out)}</div>'

CLIP_JS = """<script>
const cards = [...document.querySelectorAll('.direction-media')].map(m => {
  const slides = [...m.querySelectorAll('.slide')], vids = s => s.matches('video') ? [s] : [...s.querySelectorAll('video')];
  let i = 0;
  const show = k => {
    vids(slides[i]).forEach(v => v.pause());
    slides[i].classList.remove('on');
    i = (k + slides.length) % slides.length;
    slides[i].classList.add('on');
    vids(slides[i]).forEach(v => { v.currentTime = 0; v.play(); });
  };
  slides.forEach(s => vids(s)[0].addEventListener('ended', () => show(i + 1)));
  m.querySelector('.prev')?.addEventListener('click', () => show(i - 1));
  m.querySelector('.next')?.addEventListener('click', () => show(i + 1));
  // browsers pause muted video in background tabs: on return, go on from where the card stopped
  return () => { const v = vids(slides[i])[0]; v.ended ? show(i + 1) : vids(slides[i]).forEach(x => x.play()); };
});
document.addEventListener('visibilitychange', () => { if (!document.hidden) cards.forEach(resume => resume()); });
document.querySelectorAll('.compare').forEach(c => {
  let held = false;
  const cut = p => c.style.setProperty('--cut', p + '%');
  c.addEventListener('pointermove', e => {
    held = true;
    const r = c.getBoundingClientRect();
    cut(Math.min(100, Math.max(0, 100 * (e.clientX - r.left) / r.width)));
  });
  c.addEventListener('pointerleave', () => { held = false; });
  const sweep = t => { if (!held) cut(50 + 40 * Math.sin(t / 1300)); requestAnimationFrame(sweep); };
  requestAnimationFrame(sweep);
});
</script>"""

directions_html = '\n'.join(f'''<article class="direction">
  {card_media(video)}
  <div class="direction-body">
    <h3>{title}</h3>
    <p>{html.escape(text)}</p>
    <div class="direction-pubs">{''.join(f'<a class="chip" href="#pub-{p}">{html.escape(SHORT[p])}</a>' for p in pubs)}</div>
  </div>
</article>''' for video, title, text, pubs in DIRECTIONS)

ICON = {
 'mail': '<path d="M4 6h16v12H4z"/><path d="m4 7 8 6 8-6"/>',
 'scholar': '<path d="M2 9.5 12 4l10 5.5-10 5.5z"/><path d="M6 11.7V16c0 1.5 2.7 3 6 3s6-1.5 6-3v-4.3"/>',
 'github': '<path d="M9 19c-4.3 1.4-4.3-2.5-6-3m12 5v-3.5c0-1 .1-1.4-.5-2 2.8-.3 5.5-1.4 5.5-6a4.6 4.6 0 0 0-1.3-3.2 4.2 4.2 0 0 0-.1-3.2s-1.1-.3-3.5 1.3a12.3 12.3 0 0 0-6.2 0C6.5 2.8 5.4 3.1 5.4 3.1a4.2 4.2 0 0 0-.1 3.2A4.6 4.6 0 0 0 4 9.5c0 4.6 2.7 5.7 5.5 6-.6.6-.6 1.2-.5 2V21"/>',
 'x': '<path d="M4 4l16 16M20 4 4 20"/>',
 'cv': '<path d="M14 3H6v18h12V7z"/><path d="M14 3v4h4M9 12h6M9 16h6"/>',
}
def icon(n): return f'<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ICON[n]}</svg>'

SOCIAL = [('mail', 'Email', 'mailto:shuocheng@gatech.edu'),
          ('scholar', 'Google Scholar', 'https://scholar.google.com/citations?user=5CL_0qMAAAAJ'),
          ('github', 'GitHub', 'https://github.com/touristCheng'),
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
<link rel="stylesheet" href="style.css">
</head>
<body>
<header class="topbar">
  <nav class="wrap nav" aria-label="Sections">
    <a class="brand" href="#about">Shuo Cheng</a>
    <div class="nav-links">
      <a href="#research">Research</a><a href="#publications">Publications</a><a href="#experience">Experience</a><a href="#service">Service</a>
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
  <p>I am a fifth-year Ph.D. student at <a href="https://www.gatech.edu/">Georgia Tech</a>, advised by Prof. <a href="https://faculty.cc.gatech.edu/~danfei/">Danfei Xu</a>. My research is in robot learning: I build <b>data engines for robot foundation models</b> that generate and curate training data from simulation, human videos, and world models, and I study <b>structured representations</b> that let robots compose skills for long-horizon tasks.</p>
  <p>Previously, I interned at Amazon FAR and NVIDIA SRL, and worked as a computer vision engineer at ByteDance. Before Georgia Tech, I was fortunate to work with Prof. Hao Su, Prof. Ravi Ramamoorthi, Prof. Lin Shao, and Prof. Bingbing Ni.</p>
  <ul class="tags" aria-label="Research keywords"><li>Robot Learning</li><li>Dexterous Manipulation</li><li>Robot Data Engines</li><li>Sim-to-Real</li><li>Learning from Human Videos</li><li>Task &amp; Motion Planning</li></ul>
</section>

<section id="research">
  <h2>Research Experience</h2>
  <div class="directions">
{directions_html}
  </div>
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
</body>
</html>
'''
open(f'{SITE}/index.html', 'w').write(page)
print('selected', len(selected), 'all', len(allp), 'directions', len(DIRECTIONS))
