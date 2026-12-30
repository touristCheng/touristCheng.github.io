"""Research Experience card videos: single-camera real-robot clips, no text, one file per clip (the page plays a card's
clips in turn).

usage: FFMPEG=<ffmpeg> python3 make.py <site repo root> <dir with the DexScale project page videos (real/, vla/)>
       <dir with the curated real-world videos (adaptation/)> <download dir>
writes <site>/assets/directions/<card>-<n>.mp4, or <card>-<n>-human.mp4 and -robot.mp4 for a pair the page slides
between; clips from other project pages are downloaded into <download dir> first
env NFD=<dir with the Neural Field Dynamics project videos (rw_*.mp4, 2_cp.mp4, Google Drive files on the project site)>
for N/ and F/ sources; env ETHOGRAM=<Ethogram multiview_work dir> and ETHOGRAM_ASSETS=<unpacked release assets> for E/ sources (Blender, about 50 min) (G/ sources download their own); env ONLY=<card>[,<card>...] remakes only those cards and keeps the other cards' files
"""
import glob, os, re, subprocess, sys, urllib.request

SITE, DEX, REAL, DL = (os.path.abspath(a) for a in sys.argv[1:5])
FFMPEG = os.environ.get('FFMPEG', 'ffmpeg')
NFD = os.environ.get('NFD', '')
ETHOGRAM = os.environ.get('ETHOGRAM', '')
ONLY = [c for c in os.environ.get('ONLY', '').split(',') if c]
W, H = 640, 360

H2A = 'https://human2any.github.io/real_demos'
EGO = 'https://egoengine.github.io/videos/rollout/teaser'
LILO = 'https://yy-gx.github.io/LiLo-VLA/static/videos'
BLEND = 'https://egoengine.github.io/videos/blending/human'   # 6x3 mosaics of 640x640 tiles: human, robot
NOD = 'https://raw.githubusercontent.com/touristCheng/nod_tamp_web/main/demos/real_videos'
# a list for a crop is a view that closes in on the action (focus.py): (s in the finished clip, x, y, width) in 640x360 pixels
# card: [(source, start s, end s, crop x,y,w,h in source pixels, speed-up)]; a (human, robot) source pair is cut alike
# D/ = the DexScale project page videos, R/ = the curated real-world camera videos, N/ = the NFD project videos,
# S/ = files of the site itself, F/ = made by field_latent.py from N/2_cp.mp4, E/ = rendered by ethogram_scene/tour.py from
# the Ethogram trajectories and assets, G/ = made by egoengine_mosaic.py from EgoEngine's synthesized robot videos, O/ = made by ot_align.py
# (needs POT) from the Sim-and-Real Co-Training project page videos, I/ = made by invar_zoom.py from the INVAR teaser,
# K/ = EgoEngine's human cut inset in its robot replay. Crops are the whole frame unless the
# source has captions on it.
FULL_720, FULL_1080, FULL_H2A = (0, 0, 1280, 720), (0, 0, 1920, 1080), (0, 0, 720, 405)
# a filter instead of a crop: the story's human video below its caption, shifted right to keep the cup in frame, with
# its 3D-path inset moved back into the corner
TRACK_H2A = '[0:v]split[a][b];[a]crop=810:456:300:452[m];[b]crop=356:222:98:686[i];[m][i]overlay=0:234'
CARDS = {
    'data': [   # the active span of each camera take
        ('R/adaptation/C0060.MP4', 10, 31, FULL_1080, 4),
        ('R/adaptation/C0067.MP4', 9, 32, FULL_1080, 4.5),
        ('R/adaptation/C0071.MP4', 5, 23, FULL_1080, 3.5),
        ('R/adaptation/C0073.MP4', 9, 19, FULL_1080, 2),
        ('R/adaptation/C0077.MP4', 1, 24, FULL_1080, 4.5),
        ('R/adaptation/C0107.MP4', 10, 21, FULL_1080, 2),
        ('R/adaptation/C0128.MP4', 9, 32, FULL_1080, 4.5),
        ('R/adaptation/C0143.MP4', 3, 33, FULL_1080, 5),
        ('R/adaptation/C0155.MP4', 1, 34, FULL_1080, 5),
        ('R/adaptation/C0246.MP4', 5, 31, FULL_1080, 5),
        ('R/adaptation/C0247.MP4', 5, 27, FULL_1080, 4.5),
    ],
    'dexterity': [
        ('D/real/hammer.mp4', 6, 18, [(1.9, 48, 67, 438), (2.8, 128, 115, 336)], 3),
        ('D/real/cut.mp4', 12, 28, [(0.6, 35, 16, 464), (1.8, 115, 86, 328)], 4),
        ('D/real/donut.mp4', 20, 38, [(0.3, 0, 0, 640), (1.4, 115, 13, 435)], 4.5),
        ('D/real/spray.mp4', 6, 18, FULL_720, 3),
        ('D/real/pour.mp4', 12, 26, [(0, 80, 86, 360)], 3.5),
        ('D/vla/potato_bowl.mp4', 2, 14, FULL_720, 3),
        ('D/vla/mustard_plate.mp4', 4, 16, FULL_720, 3),
        ('https://hychen-naza.github.io/vwm/assets/hero.mp4', 2, 18, [(0, 168, 141, 378)], 3),   # DreamRehearse
        ('Z/spray_zoom.mp4', 0, 8.2, FULL_720, 1),   # sprays a plant: grasp sped up, the mist close and slow (spray_zoom.py)
    ],
    'egoengine': [   # second in Learning from Human Data: the same pull-back over 34 of EgoEngine's synthesized robot videos
        ('G/egoengine_mosaic.mp4', 0, 9.5, FULL_720, 1),
    ],
    'human': [
        ((f'{BLEND}/A.mp4', f'{BLEND}/B.mp4'), 0, 7, (0, 230, 640, 360), 1),   # a 16:9 band of one tile each
        ((f'{BLEND}/A.mp4', f'{BLEND}/B.mp4'), 0, 7, (1920, 1480, 640, 360), 1),
        ((f'{BLEND}/A.mp4', f'{BLEND}/B.mp4'), 0, 7, (1280, 910, 640, 360), 1),
        ((f'{BLEND}/A.mp4', f'{BLEND}/B.mp4'), 0, 7, (3200, 230, 640, 360), 1),
        ((f'{BLEND}/A.mp4', f'{BLEND}/B.mp4'), 0, 7, (2560, 1500, 640, 360), 1),
        ('K/knife_pip.mp4', 0, 6.2, FULL_720, 1),   # a human cut replayed on the robot, the human inset bottom right
        ('https://egomimic.github.io/static/videos/groceries.mp4', 1, 8, (187, 0, 1733, 975), 1),   # caption bottom left
        (f'{H2A}/story.mp4', 5, 11.6, TRACK_H2A, 1),   # Human2Any: a human pour with the cup's point tracks and 3D path
        (f'{H2A}/pourcup/trial1.mp4', 0, 9, FULL_H2A, 1.5),
        (f'{H2A}/useroller/trial1.mp4', 0, 11.5, FULL_H2A, 2),      # RBY-1 rolls dough
        (f'{H2A}/sortutensils/trial1.mp4', 0, 11.7, FULL_H2A, 2),   # Franka pick and place
        (f'{H2A}/hangmugtree/trial1.mp4', 0, 12.3, FULL_H2A, 2),
    ],
    'mosaic': [   # Ethogram: 144 simulated demonstrations in one room, four close-ups, then the camera pulling back
        ('E/ethogram_scene.mp4', 0, 17.9, FULL_720, 1),
    ],
    'representation': [
        # INVAR: the sim <-> real wipe of the wine pour pulling back into the middle tile of the 3x3 grid of tasks and
        # embodiments, made from the site's INVAR teaser (the project page with the source videos is gone)
        ('I/invar_zoom.mp4', 0, 6.7, FULL_720, 1),
        # Sim-and-Real Co-Training: a small run of its OT latent alignment beside co-training, sim and real Stack frames
        # called out on their points
        ('O/ot_align.mp4', 0, 10.5, FULL_720, 1),
        ('F/field_latent.mp4', 0, 20.6, FULL_720, 1.5),   # NFD: sim pushes beside their density-field latent state
        # NFD: 16:9 out of the square real-robot takes, the pile, pusher and goal in frame
        ('N/rw_blocks.mp4', 0, 20, (0, 380, 1440, 810), 2),
        ('N/rw_beans.mp4', 0, 20, (0, 380, 1440, 810), 2),
    ],
    'yam': [   # Real-World Deployment tile: the YAM arms' bottle in bin, out of the real-robot grid in INVAR's teaser (small: 256x144)
        ('S/assets/teasers/invar.mp4', 5.75, 8.35, (273, 348, 256, 144), 0.625),
    ],
    'regrasp': [   # Real-World Deployment tile: Learning to Regrasp's UR5, from its project page video
        ('https://drive.usercontent.google.com/download?id=1GwwapQDn5SRut8JHHTN61w-Osw-ClcrG&export=download&confirm=t', 5, 46, (96, 40, 1088, 612), 6),
        ('https://drive.usercontent.google.com/download?id=1GwwapQDn5SRut8JHHTN61w-Osw-ClcrG&export=download&confirm=t', 104.5, 147, (96, 40, 1088, 612), 6),
    ],
    'composition': [   # LiLo-VLA: 16:9 out of the frame between the task name above and the setting below
        (f'{NOD}/b2.mp4', 0, 8.1, FULL_720, 1),
        (f'{LILO}/a1.mp4', 5, 29, (4, 185, 532, 299), 4),
        (f'{NOD}/a2.mp4', 0, 10.3, FULL_720, 1.5),
        (f'{LILO}/b1.mp4', 0, 21, (4, 185, 530, 298), 3.5),
        (f'{NOD}/d1.mp4', 0, 10.9, FULL_720, 1.5),
        (f'{LILO}/c1.mp4', 3, 27, (8, 185, 532, 299), 4),
        (f'{H2A}/pourcup/trial2.mp4', 0, 13, FULL_H2A, 2),          # Human2Any: RBY-1 pours into the bowl
        (f'{H2A}/pourinbowl/trial1.mp4', 0, 8.4, FULL_H2A, 1.5),    # Franka pours
        (f'{H2A}/hangmugtree/trial3.mp4', 0, 9, FULL_H2A, 1.5),     # Franka hangs the mug
    ],
}

def local(src):
    if src[:2] in ('D/', 'R/', 'N/', 'S/'):
        return f'{ {"D": DEX, "R": REAL, "N": NFD, "S": SITE}[src[0]]}/{src[2:]}'
    if src.startswith('E/'):   # rendered here in Blender from the Ethogram trajectories
        path = f'{DL}/{src[2:]}'
        if not os.path.exists(path):
            subprocess.run([sys.executable, '-I', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ethogram_scene', 'tour.py'),
                            ETHOGRAM, os.environ['ETHOGRAM_ASSETS'], f'{DL}/ethogram_scene', path], check=True)
        return path
    if src.startswith('Z/'):   # made here by spray_zoom.py from a single take
        path = f'{DL}/{src[2:]}'
        if not os.path.exists(path):
            subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'spray_zoom.py'), f'{REAL}/C0455.MP4', path], check=True)
        return path
    if src.startswith('I/'):   # made here by invar_zoom.py from the site's INVAR teaser
        path = f'{DL}/{src[2:]}'
        if not os.path.exists(path):
            subprocess.run([sys.executable, '-I', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'invar_zoom.py'),
                            f'{SITE}/assets/teasers/invar.mp4', path], check=True)
        return path
    if src.startswith('O/'):   # made here by ot_align.py from the paper's project page videos, downloaded first
        path, d = f'{DL}/{src[2:]}', f'{DL}/ot_sim2real'
        if not os.path.exists(path):
            os.makedirs(d, exist_ok=True)
            vids = ['sim2real/demo_dist.mp4', 'sim2sim_img/viewpoint/ID/ours.mp4', 'sim2real/ours/stack_reset_ours.mp4']
            files = []
            for v in vids:
                f = f'{d}/{v.replace("/", "_")}'
                if not os.path.exists(f):
                    urllib.request.urlretrieve(f'https://ot-sim2real.github.io/static/videos/{v}', f)
                files.append(f)
            subprocess.run([sys.executable, '-I', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ot_align.py'),
                            *files, path], check=True)
        return path
    if src.startswith('G/'):   # made here from EgoEngine's synthesized robot videos, downloaded first
        path, blend = f'{DL}/{src[2:]}', f'{DL}/egoengine_blending'
        if not os.path.exists(path):
            os.makedirs(f'{blend}/inp', exist_ok=True)
            files = {'B.mp4': f'{BLEND}/B.mp4'}
            for task in ('mustard', 'drawer', 'hammer', 'flower'):
                for n in range(1, 5):
                    files[f'inp/{task}_{n}.mp4'] = f'{BLEND[:-6]}/{task}/{n}/inpainted_video.mp4'
            for f, url in files.items():
                if not os.path.exists(f'{blend}/{f}'):
                    urllib.request.urlretrieve(url, f'{blend}/{f}')
            subprocess.run([sys.executable, '-I', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'egoengine_mosaic.py'),
                            blend, path], check=True)
        return path
    if src.startswith('K/'):   # made here: EgoEngine's robot replay of a cut, the human's own video inset, in step
        path = f'{DL}/{src[2:]}'
        if not os.path.exists(path):
            # the replay runs at a third of the human's speed: at 3x from 1.3 s the knives go down and come up together
            subprocess.run([FFMPEG, '-loglevel', 'error', '-y', '-ss', '1.3', '-i', local(f'{EGO}/replay_knife.mp4'),
                            '-i', local(f'{EGO}/human.mp4'), '-filter_complex',
                            '[0:v]setpts=(PTS-STARTPTS)/3,fps=30,crop=1040:585:240:135,scale=1280:720:flags=lanczos,setsar=1[r];'
                            '[1:v]setpts=PTS-STARTPTS,fps=30,crop=1000:860:410:0,scale=452:388:flags=lanczos,setsar=1,'
                            'pad=460:396:4:4:white[h];[r][h]overlay=W-w-16:H-h-16:shortest=1',
                            '-t', '6.2', '-an', '-c:v', 'libx264', '-crf', '14', '-pix_fmt', 'yuv420p', path], check=True)
        return path
    if src.startswith('F/'):   # made here from the NFD project video
        path = f'{DL}/{src[2:]}'
        if not os.path.exists(path):
            subprocess.run([sys.executable, '-I', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'field_latent.py'),
                            f'{NFD}/2_cp.mp4', path], check=True)
        return path
    path = f'{DL}/{re.sub(r"[^A-Za-z0-9.-]", "_", src.split("://", 1)[1])}'
    if not os.path.exists(path):
        urllib.request.urlretrieve(src, path)
    return path

def segment(src, s, e, crop, speed, out):
    if isinstance(crop, list):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from focus import focus
        tmp = f'{DL}/focus_{os.path.basename(out)}'
        focus(local(src), s, e, [(t, x / W, y / H, w / W) for t, x, y, w in crop], speed, tmp, ffmpeg=FFMPEG)
        subprocess.run([FFMPEG, '-loglevel', 'error', '-y', '-i', tmp, '-vf', f'scale={W}:{H}:flags=lanczos,setsar=1', '-an',
                        '-c:v', 'libx264', '-crf', '24', '-preset', 'slow', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out], check=True)
        return
    if isinstance(crop, str):
        pre = crop + ','
    else:
        x, y, w, h = crop
        pre = f'crop={w}:{h}:{x}:{y},'
    vf = f'{pre}scale={W}:{H}:flags=lanczos,setsar=1,setpts=(PTS-STARTPTS)/{speed},fps=30'
    subprocess.run([FFMPEG, '-loglevel', 'error', '-y', '-ss', str(s), '-t', str(e - s), '-i', local(src),
                    '-filter_complex' if isinstance(crop, str) else '-vf', vf, '-an', '-c:v', 'libx264', '-crf', '27', '-preset', 'slow',
                    '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out], check=True)

os.makedirs(DL, exist_ok=True)
os.makedirs(f'{SITE}/assets/directions', exist_ok=True)
for card in ONLY or CARDS:
    for old in glob.glob(f'{SITE}/assets/directions/{card}-*.mp4'):
        os.remove(old)
for card, clips in CARDS.items():
    if ONLY and card not in ONLY:
        continue
    for i, (src, *rest) in enumerate(clips, 1):
        if isinstance(src, tuple):
            for side, one in zip(('human', 'robot'), src):
                segment(one, *rest, f'{SITE}/assets/directions/{card}-{i}-{side}.mp4')
        else:
            segment(src, *rest, f'{SITE}/assets/directions/{card}-{i}.mp4')
    print(card, len(clips), 'clips')
