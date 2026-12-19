"""Research Experience card videos: real-robot clips from the papers of each card (the page plays them in turn).

usage: FFMPEG=<ffmpeg> python3 make.py <site repo root> <dir with the DexScale project page videos (real/, vla/)>
writes <site>/assets/directions/<card>-<n>.mp4, one file per clip
"""
import glob, os, subprocess, sys

SITE, DEX = (os.path.abspath(a) for a in sys.argv[1:3])
FFMPEG = os.environ.get('FFMPEG', 'ffmpeg')
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
W, H = 640, 400

# card: [(source, start s, end s, crop x,y,w,h in source pixels, speed-up, paper, corner of the paper label)]
# the label goes where the clip has no caption of its own: bottom left ('bl') or top right ('tr')
# T/ = the site's own teasers (assets/teasers), D/ = the DexScale project page videos
CARDS = {
    'data': [
        ('D/real/spray.mp4', 6, 18, (120, 40, 960, 600), 3, 'DexScale-Agent', 'bl'),
        ('D/real/pour.mp4', 12, 26, (200, 0, 960, 600), 3.5, 'DexScale-Agent', 'bl'),
        ('D/real/hammer.mp4', 6, 18, (100, 60, 960, 600), 3, 'DexScale-Agent', 'bl'),
        ('D/vla/potato_bowl.mp4', 2, 14, (64, 0, 1152, 720), 3, 'DexScale-Agent', 'bl'),
    ],
    'dexterity': [
        ('T/ethogram.mp4', 0, 5, (664, 104, 412, 257), 1, 'Ethogram', 'bl'),
        ('D/real/cut.mp4', 12, 28, (160, 40, 960, 600), 4, 'DexScale-Agent', 'bl'),
        ('T/ethogram.mp4', 5, 10, (664, 384, 412, 257), 1, 'Ethogram', 'bl'),
        ('D/real/donut.mp4', 20, 38, (120, 0, 960, 600), 4.5, 'DexScale-Agent', 'bl'),
    ],
    'human': [
        ('T/egomimic.mp4', 0, 6, (27, 0, 506, 316), 1, 'EgoMimic', 'bl'),
        ('T/human2any.mp4', 0, 6, (496, 96, 580, 362), 1, 'Human2Any', 'bl'),
    ],
    'composition': [
        ('T/nod.mp4', 0, 8, (0, 0, 800, 500), 1, 'NOD-TAMP', 'tr'),
    ],
}

def label(text, x, y):
    return (f"drawtext=fontfile={FONT}:text='{text}':fontsize=15:fontcolor=white:box=1:boxcolor=black@0.55:"
            f"boxborderw=6:x={x}:y={y}")

def segment(src, s, e, crop, speed, paper, corner, out):
    root, rel = src.split('/', 1)
    path = f'{SITE}/assets/teasers/{rel}' if root == 'T' else f'{DEX}/{rel}'
    x, y, w, h = crop
    vf = [f'crop={w}:{h}:{x}:{y}', f'scale={W}:{H}:flags=lanczos', 'setsar=1', f'setpts=(PTS-STARTPTS)/{speed}',
          'fps=30', label(paper, *{'bl': (12, 'h-th-12'), 'tr': ('w-tw-12', 12)}[corner])]
    if speed != 1:
        vf.append(label(f'{speed:g}x', 'w-tw-12', 'h-th-12'))
    subprocess.run([FFMPEG, '-loglevel', 'error', '-y', '-ss', str(s), '-t', str(e - s), '-i', path,
                    '-vf', ','.join(vf), '-an', '-c:v', 'libx264', '-crf', '27', '-preset', 'slow',
                    '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out], check=True)

os.makedirs(f'{SITE}/assets/directions', exist_ok=True)
for old in glob.glob(f'{SITE}/assets/directions/*.mp4'):
    os.remove(old)
for card, clips in CARDS.items():
    for i, c in enumerate(clips, 1):
        segment(*c, f'{SITE}/assets/directions/{card}-{i}.mp4')
    print(card, len(clips), 'clips')
