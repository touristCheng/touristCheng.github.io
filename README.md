# Shuo Cheng — Personal Website

Live at **https://touristcheng.github.io**

A static site (`index.html`, `style.css`, `assets/`) served by GitHub Pages from the `main` branch.

`index.html` is generated, and the teaser images are made by scripts: both live in [`_src/`](_src/README.md),
which GitHub Pages does not publish. Edit the inputs there and rebuild:

```sh
python3 _src/site/build_site.py . _src/site/pubs.json _src/site/topics.tex
```

## CV

`assets/cv.pdf` is built from the LaTeX source in
[touristCheng/shuocheng_cv](https://github.com/touristCheng/shuocheng_cv), branch **`selected-pubs`**
(the selected-publications version; `main` there is the full CV).

To update it:

```sh
git clone -b selected-pubs git@github.com:touristCheng/shuocheng_cv.git
cd shuocheng_cv
tectonic -X compile resume.tex      # brew install tectonic
cp resume.pdf <path-to-this-repo>/assets/cv.pdf
```

Then commit and push this repo.
