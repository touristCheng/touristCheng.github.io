"""The teaser's real-world tiles, closing in on the action: writes <out dir>/v_<name>.mp4, which make.py then composes.

usage: python3 tiles.py <C0455.MP4 (3840x2160)> <src dir> <out dir>
<src dir>: the whole-frame 640x360 clips, dexterity-1/2/3/5/6.mp4 as of commit 5cb6b55 (assets/directions/), and that commit's
assets/teasers/dexscaleagent.mp4 as old.mp4, whose tiles hold the grasps that pour and pancake open with (the same takes)
"""
import subprocess, sys

RAW, SRC, OUT = sys.argv[1:4]
W, H, FPS, L = 240, 178, 30, 10.0
# a cut: (source, [(output s, source s)], [(output s, x, y, width of the view in source pixels, tone curve 0..1)]); after its last
# time a clip holds its last frame. Plays from its first output time to the next cut's.
def twice(src, a, b, t0, t1):       # a 4 s clip and a 1 s hold, two times a loop
    return [(src, [(o, 0), (o + 4, 3.97)], [(o + t0, *a, 0), (o + t1, *b, 0)]) for o in (0, 5)]

TILES = {
    'spray': [(RAW, [(0, 31.7), (3.6, 42.0), (4.4, 42.8), (7.0, 43.45), (7.9, 44.1), (10, 46.2)],
               [(2.6, 330, 440, 1900, 0), (4.2, 900, 962, 900, 1), (7.1, 900, 962, 900, 1), (8.3, 940, 985, 1090, 1)])],
    'pour': [('old.mp4', [(0, 0), (4.6, 4.6)], [(0, 834, 104, 240, 0)]),
             ('dexterity-5.mp4', [(136 / 30, 0), (136 / 30 + 3.97, 3.97)], [(4.7, 80, 39.5, 333, 0), (6.3, 98, 106, 250, 0)])],
    'pancake': [('old.mp4', [(0, 0), (6.0, 6.0)], [(0, 586, 290, 240, 0)]),
                ('dexterity-3.mp4', [(178 / 30, 0.7), (178 / 30 + 3.27, 3.97)], [(6.0, 72, 19, 449, 0), (7.1, 252, 68, 262, 0)])],
    'hammer': twice('dexterity-1.mp4', (80, 67, 330), (150, 118, 250), 1.9, 2.8),
    'fruit': twice('dexterity-6.mp4', (61, 40, 357), (165, 118, 250), 1.2, 2.6),
    'scissors': twice('dexterity-2.mp4', (45, 35, 330), (165, 108, 240), 0.6, 1.8),
}
TONE = ([0, .03, .06, .10, .20, .55, 1], [0, .04, .19, .32, .44, .66, 1])      # as in ../directions/spray_zoom.py


def cut(tile, out):
    import cv2
    import numpy as np
    lut = np.interp(np.arange(256) / 255, *TONE) * 255
    enc = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS),
                            '-i', '-', '-c:v', 'libx264', '-crf', '14', '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
    for c, (src, times, views) in enumerate(tile):
        path = src if '/' in src else f'{SRC}/{src}'
        cap = cv2.VideoCapture(path)
        fps, fw, fh = cap.get(cv2.CAP_PROP_FPS), int(cap.get(3)), int(cap.get(4))
        cap.release()
        s0, end = times[0][1], tile[c + 1][1][0][0] if c + 1 < len(tile) else L
        dec = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-ss', str(s0), '-t', str(times[-1][1] - s0 + 0.3), '-i', path, '-an',
                                '-pix_fmt', 'bgr24', '-f', 'rawvideo', '-'], stdout=subprocess.PIPE)
        held, k = {}, 0
        for n in range(round(times[0][0] * FPS), round(end * FPS)):
            t = n / FPS
            f = (np.interp(t, *zip(*times)) - s0) * fps
            i, r = int(f + 1e-6), f - int(f + 1e-6)
            r = r if 'C0455' in src and np.interp(t, *zip(*times)) > times[1][1] else 0      # blend only the slow motion
            while k <= i + 1:
                buf = dec.stdout.read(fw * fh * 3)
                held[k] = np.frombuffer(buf, np.uint8).reshape(fh, fw, 3) if len(buf) == fw * fh * 3 else held[k - 1]
                held.pop(k - 2, None)
                k += 1
            j = max([q for q, v in enumerate(views) if v[0] <= t] or [0])
            a, b = views[j], views[min(j + 1, len(views) - 1)]
            u = min(max((t - a[0]) / (b[0] - a[0]), 0), 1) if b[0] > a[0] else 0
            u = u * u * (3 - 2 * u)
            x, y, w, tone = (a[q] + (b[q] - a[q]) * u for q in (1, 2, 3, 4))
            s = w / W
            M = np.float32([[s, 0, x + s / 2 - 0.5], [0, s, y + s / 2 - 0.5]])

            def view(im):
                if s > 1.05:
                    im = cv2.GaussianBlur(im, (0, 0), 0.4 * s)
                return cv2.warpAffine(im, M, (W, H), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
            im = view(held[i]) * (1 - r) + (view(held[i + 1]) * r if r else 0)
            if tone:
                im = im * (1 - tone) + np.interp(im, np.arange(256), lut) * tone
            enc.stdin.write(im.clip(0, 255).astype(np.uint8).tobytes())
        dec.kill()
    enc.stdin.close()
    enc.wait()


if __name__ == '__main__':
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(lambda n: cut(TILES[n], f'{OUT}/v_{n}.mp4'), TILES))
    print('wrote', len(TILES), 'tiles')
