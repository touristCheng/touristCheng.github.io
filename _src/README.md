# Source for the website

Folders starting with `_` are not published by GitHub Pages, so nothing here is served.

## Page (`site/`)

`index.html` is generated; edit the inputs, not the HTML.

| File | What it holds |
|---|---|
| `pubs.json` | All publications (title, authors, venue, awards, links, and for the selected ones a one-sentence `tldr`) and the list of selected ones |
| `build_site.py` | Bio, research directions, experience, education, service, socials, and the page template |
| `parse_pubs.py` | One-time helper that produced `pubs.json` from the CV's `publications.tex` (`pubs_main.tex`, `pubs_sel.tex`). `pubs.json` has been edited by hand since, so do not rerun it over the top |
| `google-site-notice.html` | The "no longer updated" notice embedded on the old Google Site |

Rebuild, from the repo root:

```sh
python3 _src/site/build_site.py . _src/site/pubs.json
```

Styling lives in `style.css` at the repo root.

## Teasers (`teasers/`)

A teaser is looked up as `assets/teasers/<id>.mp4`, then `.svg`, then `.jpg`.
Static teasers are an HTML card rendered with headless Chrome at 2x, then resized:

```sh
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
"$CHROME" --headless=new --hide-scrollbars --force-device-scale-factor=2 \
  --window-size=1120,700 --screenshot=out.png "file://$PWD/teaser.html"
ffmpeg -i out.png -vf scale=1600:-1 -q:v 3 ../../../assets/teasers/<id>.jpg
```

Each `teaser.html` is laid out at 1120×700 (16:10).

| Folder | Output | How |
|---|---|---|
| `cont/` | `cont.jpg` | `teaser.html` |
| `ot-sim2real/` | `ot-sim2real.jpg` | `python3 make2.py teaser2.html` writes the HTML, then render |
| `league/` | `league.jpg` | `python3 make.py teaser.html` writes the HTML, then render |
| `egoengine/` | `egoengine.jpg` | `teaser.html` (crops of the project page overview in `c/`) |
| `vidcap/` | `vidcap.jpg` | `teaser.html` |
| `invar/`, `nod/` | overlays used while cutting `invar.mp4` / `nod.mp4` | |
| `human2any/` | `human2any.mp4` | `python3 make.py <story.mp4> out` |
| `dexscaleagent/` | `dexscaleagent.mp4` | `python3 make.py <dir with C0*.MP4> img out` (the 7 raw deployment videos, 3 GB, are not in the repo; `img/` is from `fig_overview.pdf`; `tiles.py` first cuts the published tiles, which close in on the action, from `C0455.MP4` and clips in the git history) |
| `ethogram/` | `ethogram.mp4` | `python3 make.py <repo root>/assets/directions <Ethogram multiview_work dir (out1000/, out1000b/ renders)> <dir with Inter TTFs: inter_1..4.ttf = Medium, SemiBold, Bold, ExtraBold> out`; `tree_anim.py` draws the growing tree. The real-world tiles are cut from the Research Experience data-card clips (`data-5/7/9/11.mp4`, so run `directions/make.py` first); the 2x5 dataset grid plays one simulated trajectory per predicate (`<multiview_work>/<render set>/<variant>/auto.mp4`, picks and crops in `SIMCLIP`/`SIMCROP`; the renders are not in the repo) |
| `dreamrehearse/` | `dreamrehearse.mp4` | `python3 make.py <download dir> out`: skeleton + the real first frame -> world model -> dream, dreams in unseen scenes, and real-robot rollouts with success rates; clips are fetched from the project page (`https://hychen-naza.github.io/vwm/videos/...`) on first use, numbers are from the paper and the project page |
| `regrasp/` | `regrasp.mp4` | `python3 make.py <corl_real_world_video.mp4> <Learning2Regrasp dataset dir> <dir with Inter TTFs: inter_1..4.ttf> out`; `place_anim.py` renders the learning-to-place card from the dataset's test-split point clouds and simulator stable/unstable labels (pairs and poses in `PAIRS`; `--sheet` previews candidates). The right card plays the three real-robot experiments of the CoRL video (`EXPS`), lit in step with the left card. Neither the video nor the dataset is in the repo |
| `field/` | `field.mp4` | `python3 make.py <dir with the project-page videos> <paper.pdf (arXiv 2311.00802)> <dir with Inter TTFs: inter_1..4.ttf> out`: the videos are the Google Drive files embedded on `https://sites.google.com/view/nfd-corl23/home` (`3_oa.mp4`, `6_s.mp4`, ..., `rw_big_more.mp4`). `explain.py` draws the how-it-works tile: (1) a 3x3 kernel sliding over the object field s_t and pusher field a_t into the FCN and the next field s_t+1, all computed from the simulated clip's own frames (red particles blurred into a density, the cyan pusher bar softened); (2) on the real-robot panel of the paper's Fig. 10 (curves removed by inpainting), one trajectory moving through the optimization and settling on the optimized path: the figure's curves are binned by their pale-to-deep-blue iteration colour and one x(y) cubic is fitted per bin (`BINS`), with forward and gradient arrows and a schematic falling cost. Sim panels in `MAIN`/`ZERO`, real clips in `REAL`; numbers are from the paper (Tab. 2, 3) |
| `gensim/` | `gensim.jpg` | `python3 make.py <paper.pdf (arXiv 2610.19479)>` cuts the method box and the real-data photo from the paper's Fig. 1 into `c/`, then render `teaser.html`, which lays the figure out for 16:10 and redraws the sim data, the co-training network, the flows and the performance chart |
| `directions/` | `assets/directions/<card>-<n>.mp4` (or a `-human`/`-robot` pair, shown with a sliding cut) | `FFMPEG=<ffmpeg> python3 make.py <repo root> <DexScale project page assets/video> <curated real-world videos> <download dir>`: the Research Experience cards' single-camera real-robot clips, no text (the page plays a card's clips in turn, arrows step through them). The Real-World Deployment tiles reuse them (`WALL` in `build_site.py`) plus `yam-1.mp4` and `regrasp-<n>.mp4`; `clip_robot` there names the robot in each clip and `ROBOTS` the robots of each paper, so update both when clips or papers change. DexScale's `real/` and `vla/` videos and the curated `adaptation/` takes and `C0455.MP4` are not in the repo; the other clips are downloaded from the papers' project pages (NOD-TAMP's from `touristCheng/nod_tamp_web`). Representation Learning's INVAR clip is made by `invar_zoom.py` from `assets/teasers/invar.mp4` (INVAR's project page is gone): the sim/real wipe pulling back into the middle tile of the teaser's 3x3 grid; its second clip, `representation-2.mp4`, is made by `ot_align.py` (needs torch, numba, scipy): a small run of Sim-and-Real Co-Training's unbalanced-OT latent alignment beside plain co-training, drawn with t-SNE as it trains after the paper's Fig. 4(a), each demo a strand; Stack layouts are measured from the project page's `demo_dist.mp4`, the paths and observations are synthetic, and sim and real rollout frames from the page are called out on one matched pair (`make.py` downloads the videos); and its NFD latent clip is made by `field_latent.py` from the NFD project video `2_cp.mp4` (sim pushes beside their density fields); `NFD=<dir>` gives the NFD videos, `ONLY=<card>` remakes just that card. Robot Data Engines opens with `mosaic-1.mp4`, rendered in Blender by `ethogram_scene/tour.py` (`ETHOGRAM=<multiview_work>`, `ETHOGRAM_ASSETS=<unpacked release assets>`; trajectories and meshes are not in the repo): 144 simulated demonstrations replayed in one room, a table and a robot each, in one take: four close-ups along a row (`SHOTS`), then the camera pulling back over the floor. The stirring demonstration records one circle, which `prep.py` repeats (`LOOP`) so the ladle keeps going through the pull-back. `ethogram_mosaic.py` made the earlier version, a 12x12 mosaic of separate renders; Learning from Human Data plays `egoengine-1.mp4` second, the same pull-back by `egoengine_mosaic.py` over 34 of EgoEngine's synthesized robot videos (the hero mosaic's 18 tiles and 16 real-task inpainted videos, downloaded from its project page). Both mosaics use `zoom_mosaic.py`. That card's other `dexterity` clips close in on the hand and the objects (`focus.py`, a list of views in place of a crop in `CARDS`); its `data` clips are whole frames. `dexterity-9.mp4` is cut by `spray_zoom.py` from `C0455.MP4`: the grasp sped up, then a close, slow view of the half second of mist with the shadows' contrast raised. `human-6.mp4` is EgoEngine's robot replay of a cut with the human's own video inset bottom right, the two in step (`make.py` composes it). The card plays a chosen order of clips, some twice (the numbers after each group in `build_site.py`'s `DIRECTIONS`). Clip times, crops and speed-ups are in its `CARDS` table |

`human2any/make.py` cuts its tiles from the project's `story.mp4` (not in the repo, 30 MB);
clip times and crop regions are in its `CLIPS` table. It writes into `out/`, which must sit next to `pdf/`.
Then `cp out/A.mp4 ../../../assets/teasers/human2any.mp4`.
