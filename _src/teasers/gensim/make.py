"""Active GenSim teaser: the paper's Fig. 1 (arXiv 2610.19479, page 1) laid out for 16:10. This cuts the parts that
teaser.html reuses from the figure, rendered at 600 dpi: the method box (manual alignment vs. MetaGenSim) and the
real-data photo, into c/. teaser.html redraws the rest; render it as in _src/README.md.

    python3 make.py <paper.pdf>

Needs pdftoppm (poppler), numpy and Pillow."""
import os, subprocess, sys, tempfile
import numpy as np
from PIL import Image, ImageChops

PDF = sys.argv[1]
C = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'c')
REGION = (900, 3810, 3400, 1030)        # x, y, w, h at 600 dpi on page 1: the figure without its caption
REAL = (10, 81, 332, 403)               # the real-data photo, inside its border, in the trimmed figure
BORDER = (78, 149, 217)                 # the method box's blue outline

with tempfile.TemporaryDirectory() as tmp:
    x, y, w, h = REGION
    subprocess.run(['pdftoppm', '-f', '1', '-l', '1', '-r', '600', '-x', str(x), '-y', str(y), '-W', str(w), '-H', str(h),
                    '-png', '-singlefile', PDF, os.path.join(tmp, 'fig')], check=True, stderr=subprocess.DEVNULL)
    fig = Image.open(os.path.join(tmp, 'fig.png')).convert('RGB')
ink = ImageChops.difference(fig, Image.new('RGB', fig.size, 'white')).convert('L').point(lambda v: 255 if v > 12 else 0)
fig = fig.crop(ink.getbbox())

# the box: the columns and rows its outline runs along
near = np.abs(np.asarray(fig).astype(int) - BORDER).sum(2) < 60
cols, rows = np.where(near.sum(0) > 500)[0], np.where(near.sum(1) > 800)[0]
os.makedirs(C, exist_ok=True)
fig.crop((cols[0] - 2, max(rows[0] - 2, 0), cols[-1] + 3, min(rows[-1] + 3, fig.height))).save(f'{C}/box.png')
fig.crop(REAL).save(f'{C}/real.png')
print('box', cols[0], cols[-1], rows[0], rows[-1])
