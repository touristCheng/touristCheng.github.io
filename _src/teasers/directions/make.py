"""Research Experience card videos: single-camera real-robot clips, no text, one file per clip (the page plays a card's
clips in turn).

usage: FFMPEG=<ffmpeg> python3 make.py <site repo root> <dir with the DexScale project page videos (real/, vla/)>
       <dir with the curated real-world videos (adaptation/)> <download dir>
writes <site>/assets/directions/<card>-<n>.mp4, or <card>-<n>-human.mp4 and -robot.mp4 for a pair the page slides
between; clips from other project pages are downloaded into <download dir> first
"""
import glob, os, re, subprocess, sys, urllib.request

SITE, DEX, REAL, DL = (os.path.abspath(a) for a in sys.argv[1:5])
FFMPEG = os.environ.get('FFMPEG', 'ffmpeg')
W, H = 640, 360

H2A = 'https://human2any.github.io/real_demos'
EGO = 'https://egoengine.github.io/videos/rollout/teaser'
LILO = 'https://yy-gx.github.io/LiLo-VLA/static/videos'
BLEND = 'https://egoengine.github.io/videos/blending/human'   # 6x3 mosaics of 640x640 tiles: human, robot
NOD = 'https://raw.githubusercontent.com/touristCheng/nod_tamp_web/main/demos/real_videos'
# card: [(source, start s, end s, crop x,y,w,h in source pixels, speed-up)]; a (human, robot) source pair is cut alike
# D/ = the DexScale project page videos, R/ = the curated real-world camera videos. Crops are the whole frame unless
# the source has captions on it.
FULL_720, FULL_1080, FULL_H2A = (0, 0, 1280, 720), (0, 0, 1920, 1080), (0, 0, 720, 405)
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
        ('D/real/hammer.mp4', 6, 18, FULL_720, 3),
        ('D/real/cut.mp4', 12, 28, FULL_720, 4),
        ('D/real/donut.mp4', 20, 38, FULL_720, 4.5),
        ('D/real/spray.mp4', 6, 18, FULL_720, 3),
        ('D/real/pour.mp4', 12, 26, FULL_720, 3.5),
        ('D/vla/potato_bowl.mp4', 2, 14, FULL_720, 3),
        ('D/vla/mustard_plate.mp4', 4, 16, FULL_720, 3),
        ('https://hychen-naza.github.io/vwm/assets/hero.mp4', 2, 18, FULL_1080, 3),   # DreamRehearse
    ],
    'human': [
        ((f'{BLEND}/A.mp4', f'{BLEND}/B.mp4'), 0, 7, (0, 230, 640, 360), 1),   # a 16:9 band of one tile each
        ((f'{BLEND}/A.mp4', f'{BLEND}/B.mp4'), 0, 7, (1920, 1480, 640, 360), 1),
        ((f'{BLEND}/A.mp4', f'{BLEND}/B.mp4'), 0, 7, (1280, 910, 640, 360), 1),
        ((f'{BLEND}/A.mp4', f'{BLEND}/B.mp4'), 0, 7, (3200, 230, 640, 360), 1),
        ((f'{BLEND}/A.mp4', f'{BLEND}/B.mp4'), 0, 7, (2560, 1500, 640, 360), 1),
        (f'{EGO}/human.mp4', 0, 6.3, FULL_1080, 1),
        (f'{EGO}/replay_knife.mp4', 4, 16, FULL_720, 2),   # a human cut replayed on the robot
        ('https://egomimic.github.io/static/videos/groceries.mp4', 1, 8, (187, 0, 1733, 975), 1),   # caption bottom left
        (f'{H2A}/pourcup/trial1.mp4', 0, 9, FULL_H2A, 1.5),
    ],
    'composition': [   # LiLo-VLA: 16:9 out of the frame between the task name above and the setting below
        (f'{NOD}/b2.mp4', 0, 8.1, FULL_720, 1),
        (f'{LILO}/a1.mp4', 5, 29, (4, 185, 532, 299), 4),
        (f'{NOD}/a2.mp4', 0, 10.3, FULL_720, 1.5),
        (f'{LILO}/b1.mp4', 0, 21, (4, 185, 530, 298), 3.5),
        (f'{NOD}/d1.mp4', 0, 10.9, FULL_720, 1.5),
        (f'{LILO}/c1.mp4', 3, 27, (8, 185, 532, 299), 4),
    ],
}

def local(src):
    if src[:2] in ('D/', 'R/'):
        return f'{DEX if src[0] == "D" else REAL}/{src[2:]}'
    path = f'{DL}/{re.sub(r"[^A-Za-z0-9.-]", "_", src.split("://", 1)[1])}'
    if not os.path.exists(path):
        urllib.request.urlretrieve(src, path)
    return path

def segment(src, s, e, crop, speed, out):
    x, y, w, h = crop
    vf = f'crop={w}:{h}:{x}:{y},scale={W}:{H}:flags=lanczos,setsar=1,setpts=(PTS-STARTPTS)/{speed},fps=30'
    subprocess.run([FFMPEG, '-loglevel', 'error', '-y', '-ss', str(s), '-t', str(e - s), '-i', local(src),
                    '-vf', vf, '-an', '-c:v', 'libx264', '-crf', '27', '-preset', 'slow',
                    '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out], check=True)

os.makedirs(DL, exist_ok=True)
os.makedirs(f'{SITE}/assets/directions', exist_ok=True)
for old in glob.glob(f'{SITE}/assets/directions/*.mp4'):
    os.remove(old)
for card, clips in CARDS.items():
    for i, (src, *rest) in enumerate(clips, 1):
        if isinstance(src, tuple):
            for side, one in zip(('human', 'robot'), src):
                segment(one, *rest, f'{SITE}/assets/directions/{card}-{i}-{side}.mp4')
        else:
            segment(src, *rest, f'{SITE}/assets/directions/{card}-{i}.mp4')
    print(card, len(clips), 'clips')
