"""A zoom-out onto a mosaic, shared by the research cards' mosaic clips (ethogram_mosaic.py for Robot Data Engines,
egoengine_mosaic.py for Learning from Human Data): one video full frame, then the camera pulls back until it is one
tile of a dense mosaic of videos, all playing. 16:9 tiles, no text."""
import math, subprocess
import cv2
import numpy as np


class Clip:
    """a looping video read one frame per output frame (sources are at the output's frame rate), cut to 16:9 by crop"""
    def __init__(self, path, start=0, crop=lambda f: f, fps=20):
        self.path, self.crop = path, crop
        self.cap = cv2.VideoCapture(path)
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, round(start * fps))
        self.frame = None

    def step(self):
        ok, f = self.cap.read()
        if not ok:
            self.cap.release()
            self.cap = cv2.VideoCapture(self.path)
            ok, f = self.cap.read()
        if ok:
            self.frame = self.crop(f)


def render(clips, rows, cols, hero_at, out, W=1280, H=720, fps=20, hold0=3.0, zoom=3.0, hold1=3.5, gap=0.035,
           bg=(250, 250, 250)):
    """clips: {(row, col): Clip}. hold0 s on the clip at hero_at alone, zoom s pulling back, hold1 s on the whole
    mosaic. gap is between tiles, in tile widths. Returns the number of frames written."""
    TH = 9 / 16                                            # tile height in tile widths
    pitch_x, pitch_y = 1 + gap, TH + gap
    mos_w, mos_h = cols * pitch_x - gap, rows * pitch_y - gap
    v_end = min(mos_w, mos_h * W / H)                      # the final view covers the frame with no border
    hero_c = (hero_at[1] * pitch_x + 0.5, hero_at[0] * pitch_y + TH / 2)
    mos_c = (mos_w / 2, mos_h / 2)
    ease = lambda u: u * u * (3 - 2 * u)

    def view(t):
        """view width (in tile widths) and centre at time t: a log-scale pull-back, the centre drifting with it"""
        u = ease(min(max((t - hold0) / zoom, 0), 1))
        v = math.exp(u * math.log(v_end))
        a = (v - 1) / (v_end - 1)
        return v, (hero_c[0] + a * (mos_c[0] - hero_c[0]), hero_c[1] + a * (mos_c[1] - hero_c[1]))

    enc = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}',
                            '-r', str(fps), '-i', '-', '-c:v', 'libx264', '-crf', '17', '-pix_fmt', 'yuv420p', out],
                           stdin=subprocess.PIPE)
    n = round((hold0 + zoom + hold1) * fps)
    for i in range(n):
        v, (cx, cy) = view(i / fps)
        s = W / v                                          # pixels per tile width
        x0, y0 = cx - W / 2 / s, cy - H / 2 / s            # view's top left, in tile widths
        frame = np.full((H, W, 3), bg, np.uint8)
        for (r, c), clip in clips.items():
            clip.step()
            px, py, pw, ph = (c * pitch_x - x0) * s, (r * pitch_y - y0) * s, s, TH * s
            if px > W or py > H or px + pw < 0 or py + ph < 0 or clip.frame is None:
                continue
            f = clip.frame
            if pw < f.shape[1] / 2:                          # shrink most of the way first, then place to the subpixel
                f = cv2.resize(f, (max(2, round(pw * 2)), max(2, round(ph * 2))), interpolation=cv2.INTER_AREA)
            bx0, by0 = max(0, math.floor(px)), max(0, math.floor(py))
            bx1, by1 = min(W, math.ceil(px + pw)), min(H, math.ceil(py + ph))
            if bx1 <= bx0 or by1 <= by0:
                continue
            M = np.float32([[pw / f.shape[1], 0, px - bx0], [0, ph / f.shape[0], py - by0]])
            roi = (bx1 - bx0, by1 - by0)
            tile = cv2.warpAffine(f, M, roi, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
            mask = cv2.warpAffine(np.ones(f.shape[:2], np.float32), M, roi, flags=cv2.INTER_LINEAR)[..., None]
            reg = frame[by0:by1, bx0:bx1].astype(np.float32)
            frame[by0:by1, bx0:bx1] = (tile * mask + reg * (1 - mask)).astype(np.uint8)
        enc.stdin.write(frame.tobytes())
    enc.stdin.close()
    enc.wait()
    return n
