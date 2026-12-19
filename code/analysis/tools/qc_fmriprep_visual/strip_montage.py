"""usage: strip_montage.py SVG_ROOT OUT.png ITEM [ITEM ...]  where ITEM = sub:ses:task[:shift2|shift5|swap=<donor>] ;
SVG_ROOT is the folder of fMRIPrep report SVG copies that fpqc_build.py reads (SVG_ROOT/<sub>/figures/...).
4 items max, 2x2 grid of the coreg zoom strips (axial cut 5 | sagittal cut 3 / coronal cut 5) at ~2.2 px/mm.
2026-12-19: the SVG root was a hard-coded session-scratchpad path, and fpqc_build was imported from that
path ahead of this folder; both removed (the drawing code is unchanged)."""
import os, sys, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # fpqc_build.py sits next to this script
import fpqc_build as B
from PIL import Image, ImageDraw
R = sys.argv[1]
def svgp(s, ses, task): return glob.glob('%s/%s/figures/%s_%s_task-%s_*desc-coreg_bold.svg' % (R, s, s, ses, task))[0]
tiles = []
for it in sys.argv[3:]:
    p = it.split(':'); s, ses, task = p[:3]; se = open(svgp(s, ses, task)).read(); sc = se; lab = '%s %s %s' % (s, ses, task)
    if len(p) > 3:
        if p[3].startswith('swap='): sc = open(svgp(p[3][5:], ses, task)).read(); lab += ' [contours of %s]' % p[3][5:]
        else:
            d = float(p[3][5:]) / 2 ** 0.5; sx, sz = (float(p[4]), float(p[5])) if len(p) > 5 else (1, 1)
            sc = B.shift_contours(se, (sx * d, sz * d)); lab += ' [shift %s mm]' % p[3][5:]
    epi = B.render(se, B.CSS_NOC, B.W2); hi = Image.alpha_composite(epi, B.render(sc, B.CSS_CONT, B.W2))
    tiles.append((lab, B.strip(hi, epi, 2.2 / (0.963 * B.W2 / 1560)).convert('RGB')))
tw = max(t.width for _, t in tiles); th = max(t.height for _, t in tiles)
n = len(tiles); cols = 2 if n > 1 else 1; rows = (n + 1) // 2
m = Image.new('RGB', (cols * (tw + 10), rows * (th + 26))); d = ImageDraw.Draw(m)
for i, (lab, t) in enumerate(tiles):
    x = (i % 2) * (tw + 10); y = (i // 2) * (th + 26); d.text((x + 4, y + 3), lab, fill=(255, 255, 0), font=B.FONT); m.paste(t, (x, y + 24))
m.save(sys.argv[2]); print(m.size)
