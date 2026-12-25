"""The Robot Data Engines card's plant spray: the reach and grasp sped up, then the view closes in on the nozzle and the
plant and the half second of mist plays in slow motion. A steeper tone curve in the shadows there makes the mist read
against the dark curtain; nothing is drawn in. 1280x720, 30 fps, no sound.

usage: python3 spray_zoom.py <C0455.MP4 (3840x2160)> <out.mp4>
"""
import subprocess, sys
import numpy as np

SRC, OUT = sys.argv[1:3]
W, H, FPS = 1280, 720, 30
# (source time s, speed): the speed runs linearly in source time between these; the mist is out from 42.9 to 43.4 s
SPEED = [(31.6, 3.6), (41.9, 3.6), (42.75, 0.25), (43.4, 0.25), (43.9, 1.0), (45.0, 1.0)]
# (source time s, x, y, width) of the view in source pixels, 16:9, eased between these; and how much of the tone curve is on
VIEW = [(40.0, 0, 300, 2880, 0), (42.6, 960, 1000, 1130, 1), (43.5, 960, 1000, 1130, 1), (44.4, 880, 960, 1480, 1)]
TONE = ([0, .03, .06, .10, .20, .55, 1], [0, .04, .19, .32, .44, .66, 1])      # the curtain is at .035, the mist at .05-.1


def main():
    import cv2
    ts, t = [], SPEED[0][0]
    while t < SPEED[-1][0]:                              # source time of every output frame
        ts.append(t)
        t += np.interp(t, *zip(*SPEED)) / FPS
    t0 = SPEED[0][0]
    dec = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-ss', str(t0), '-t', str(SPEED[-1][0] - t0 + 0.2), '-i', SRC, '-an',
                            '-pix_fmt', 'bgr24', '-f', 'rawvideo', '-'], stdout=subprocess.PIPE)
    enc = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS),
                            '-i', '-', '-c:v', 'libx264', '-crf', '14', '-pix_fmt', 'yuv420p', OUT], stdin=subprocess.PIPE)
    fps, size, frames, k = 30000 / 1001, 3840 * 2160 * 3, {}, 0
    n = np.arange(len(ts))
    keys = np.interp([v[0] for v in VIEW], ts, n)        # ease the view in output time, so the speed change does not show in it
    lut = np.interp(np.arange(256) / 255, *TONE).astype(np.float32) * 255
    for t, v in zip(ts, n):
        f = (t - t0) * fps
        i = int(f)
        while k <= i + 1:
            frames[k] = np.frombuffer(dec.stdout.read(size), np.uint8).reshape(2160, 3840, 3)
            frames.pop(k - 2, None)
            k += 1
        j = int(np.clip(np.searchsorted(keys, v, 'right') - 1, 0, len(VIEW) - 2))
        u = np.clip((v - keys[j]) / (keys[j + 1] - keys[j]), 0, 1)
        u = u * u * (3 - 2 * u)
        A, B = VIEW[j], VIEW[j + 1]
        w = A[3] * (B[3] / A[3]) ** u
        q = (w - A[3]) / (B[3] - A[3]) if B[3] != A[3] else u
        x, y = (A[c] + (B[c] - A[c]) * q for c in (1, 2))
        tone = A[4] + (B[4] - A[4]) * u
        s = w / W
        M = np.float32([[s, 0, x + s / 2 - 0.5], [0, s, y + s / 2 - 0.5]])
        view = lambda n: cv2.warpAffine(cv2.GaussianBlur(frames[n], (0, 0), 0.35 * s), M, (W, H), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP).astype(np.float32)
        im = view(i) * (1 - (f - i)) + view(i + 1) * (f - i)
        im = im * (1 - tone) + np.interp(im, np.arange(256), lut) * tone
        enc.stdin.write(im.clip(0, 255).astype(np.uint8).tobytes())
    enc.stdin.close()
    enc.wait()
    dec.kill()
    print(OUT, len(ts), 'frames', round(len(ts) / FPS, 2), 's')


main()
