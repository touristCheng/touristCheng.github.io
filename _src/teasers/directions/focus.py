"""Follow the action of a card clip: a view that eases between key crops of the source.

focus(src, start s, end s, keys, speed, out, size): keys are (time s in the finished clip, x, y, width), x, y and width as
fractions of the frame's width, y of its height, 16:9. Writes a near-lossless clip for make.py to compress.
"""
import subprocess

FPS = 30


def focus(src, s, e, keys, speed, out, size=(1280, 720), ffmpeg='ffmpeg'):
    import cv2
    import numpy as np
    cap = cv2.VideoCapture(src)
    fw, fh = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cap.release()
    W, H = size
    vf = f'setpts=(PTS-STARTPTS)/{speed},fps={FPS}'
    dec = subprocess.Popen([ffmpeg, '-loglevel', 'error', '-ss', str(s), '-t', str(e - s), '-i', src, '-an', '-vf', vf,
                            '-pix_fmt', 'bgr24', '-f', 'rawvideo', '-'], stdout=subprocess.PIPE)
    enc = subprocess.Popen([ffmpeg, '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS),
                            '-i', '-', '-c:v', 'libx264', '-crf', '14', '-pix_fmt', 'yuv420p', out], stdin=subprocess.PIPE)
    n = 0
    while True:
        buf = dec.stdout.read(fw * fh * 3)
        if len(buf) < fw * fh * 3:
            break
        t, n = n / FPS, n + 1
        j = max([i for i, k in enumerate(keys) if k[0] <= t] or [0])
        a, b = keys[j], keys[min(j + 1, len(keys) - 1)]
        u = min(max((t - a[0]) / (b[0] - a[0]), 0), 1) if b[0] > a[0] else 0
        u = u * u * (3 - 2 * u)
        x, y, w = (a[i] + (b[i] - a[i]) * u for i in (1, 2, 3))
        k = w * fw / W                                   # source pixels per output pixel
        im = np.frombuffer(buf, np.uint8).reshape(fh, fw, 3)
        if k > 1:
            im = cv2.GaussianBlur(im, (0, 0), 0.4 * k)
        M = np.float32([[k, 0, x * fw + k / 2 - 0.5], [0, k, y * fh + k / 2 - 0.5]])
        im = cv2.warpAffine(im, M, (W, H), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
        enc.stdin.write(im.tobytes())
    enc.stdin.close()
    enc.wait()
    dec.wait()
