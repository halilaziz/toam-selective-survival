#!/usr/bin/env python3
"""Static review sheets from fMRIPrep 25.2.7 report SVGs (reads copies only).

usage: fpqc_build.py SVG_ROOT OUT_NAMED OUT_READERS SEED

- coreg: fMRIPrep's background ("fixed") layer = EPI reference in its own grid, with
  fMRIPrep's red contour (T1w white-matter segmentation mapped into the EPI grid).
  Rendered as EPI-without-contours + contours-only, then composited (verified to
  reproduce the plain render), so calibration controls are built the same way.
- norm: participant layer (background) + white-matter boundary traced from the
  template layer (foreground) of the same figure (same cuts, same pixel grid).
- dseg: rendered as is.
Each sheet: overview of all 21 cuts + strip (axial cut 5, sagittal cut 3, coronal
cut 5) at ~2.2 px/mm (coreg; norm strip at the same render scale).
"""
import io, os, re, sys, glob, csv, random, subprocess
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W1, W2 = 1300, 4680          # overview render width; strip render width (~native)
VB_W = 1108.0                # viewBox width of every reportlet
FOV_LR = FOV_AP = 232.0      # EPI grid 210 x 1.105 mm
FOV_SI = 105.6               # 96 x 1.1 mm
U_PER_MM = {0: (158.64 / FOV_LR, 158.64 / FOV_AP),   # axial row: (horizontal LR, vertical AP)
            1: (186.96 / FOV_AP, 84.96 / FOV_SI),    # sagittal row, local units (row scale 0.8458)
            2: (158.64 / FOV_LR, 71.76 / FOV_SI)}    # coronal row: (LR, SI)
STRIP_PANELS = (4, 2, 4)     # axial cut 5, sagittal cut 3, coronal cut 5 (0-based)
FONT = ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial.ttf', 17)
CSS_BG = '.foreground-svg{display:none}'
CSS_FG = '.background-svg{display:none}'
CSS_NOC = CSS_BG + ' [id^="QuadContourSet"]{display:none}'
CSS_CONT = CSS_BG + ' image{display:none} [id^="patch"]{display:none} [id^="text"]{display:none}'


def fix_missing_width(svg):
    """Some reportlets carry an <image> with height but no width (5 dseg files here).
    Browsers (SVG 2) size it from the raster's aspect ratio; librsvg draws nothing.
    Add width = height * raster_w / raster_h, i.e. what a browser shows."""
    import base64, struct
    def fix(m):
        attrs = m.group(2)
        if 'width=' in attrs or 'height=' not in attrs:
            return m.group(0)
        w, h = struct.unpack('>II', base64.b64decode(m.group(1)[:32])[16:24])
        H = float(re.search(r'height="([0-9.]+)"', attrs).group(1))
        return m.group(0).replace(' height="', ' width="%.4f" height="' % (H * w / h), 1)
    return re.sub(r'<image xlink:href="data:image/png;base64,([A-Za-z0-9+/=]+)"([^>]*)>', fix, svg)


def render(svg, css, W):
    svg = fix_missing_width(svg)
    m = re.search(r'<svg[^>]*>', svg)
    s = svg[:m.end()] + '<style type="text/css">%s</style>' % css + svg[m.end():]
    p = subprocess.run(['rsvg-convert', '-w', str(W)], input=s.encode('utf-8'),
                       capture_output=True, check=True)
    return Image.open(io.BytesIO(p.stdout)).convert('RGBA')


def shift_contours(svg, d_mm):
    """Translate the background layer's contour sets by d_mm = (dx LR, dz SI) mm.
    axial: horizontal dx; sagittal: vertical dz; coronal: horizontal dx + vertical dz."""
    bg0 = svg.find('class="background-svg"'); fg0 = svg.find('class="foreground-svg"')
    rows = [m.start() for m in re.finditer(r'<g transform="translate\(0, [^"]*\) scale\([^"]*\) "><metadata>', svg)
            if bg0 < m.start() < fg0]
    assert len(rows) == 3, rows
    dx, dz = d_mm
    out, last = [], 0
    for m in re.finditer(r'<g id="QuadContourSet_\d+">', svg):
        if not (bg0 < m.start() < fg0):
            continue
        r = 0 if m.start() < rows[1] else (1 if m.start() < rows[2] else 2)
        uh, uv = U_PER_MM[r]
        tx = {0: dx * uh, 1: 0.0, 2: dx * uh}[r]
        ty = {0: 0.0, 1: -dz * uv, 2: -dz * uv}[r]      # SVG y points down; +dz = superior = up
        out.append(svg[last:m.end() - 1] + ' transform="translate(%.4f %.4f)">' % (tx, ty))
        last = m.end()
    out.append(svg[last:])
    return ''.join(out)


def bands(img, n=3):
    g = np.asarray(img.convert('L'))
    on = g.max(1) > 30
    runs, s = [], None
    for i, v in enumerate(on):
        if v and s is None: s = i
        if not v and s is not None: runs.append((s, i)); s = None
    if s is not None: runs.append((s, len(on)))
    merged = []
    for a, b in runs:
        if merged and a - merged[-1][1] < 8: merged[-1] = (merged[-1][0], b)
        else: merged.append((a, b))
    merged = sorted(sorted(merged, key=lambda x: x[1] - x[0])[-n:])
    return merged


def overview(img):
    bs = bands(img)
    parts = [img.crop((0, a, img.width, b)) for a, b in bs]
    H = sum(p.height for p in parts) + 6 * (len(parts) - 1)
    o = Image.new('RGBA', (img.width, H), (0, 0, 0, 255)); y = 0
    for p in parts: o.paste(p, (0, y)); y += p.height + 6
    return o


def strip(img, ref_for_bbox, scale):
    """Crop the selected cut of each row, trim to the bright region of ref_for_bbox, rescale."""
    bs = bands(img); pw = img.width / 7.0; crops = []
    for r, (a, b) in enumerate(bs):
        i = STRIP_PANELS[r]; box = (int(i * pw), a, int((i + 1) * pw), b)
        ref = np.asarray(ref_for_bbox.crop(box).convert('L').filter(ImageFilter.MedianFilter(5)))
        ys, xs = np.where(ref > 45)
        m = 24
        bb = (max(0, xs.min() - m), max(0, ys.min() - m), min(ref.shape[1], xs.max() + m), min(ref.shape[0], ys.max() + m)) if len(xs) else (0, 0, ref.shape[1], ref.shape[0])
        c = img.crop(box).crop(bb)
        crops.append(c.resize((max(1, int(c.width * scale)), max(1, int(c.height * scale))), Image.LANCZOS))
    ax, sg, co = crops
    rw = max(sg.width, co.width); W = ax.width + 12 + rw; H = max(ax.height, sg.height + 12 + co.height)
    s = Image.new('RGBA', (W, H), (0, 0, 0, 255))
    s.paste(ax, (0, 0)); s.paste(sg, (ax.width + 12, 0)); s.paste(co, (ax.width + 12, sg.height + 12))
    return s


def sheet(title, ov, st, note):
    W = max(ov.width, st.width); H = 26 + ov.height + 30 + st.height
    c = Image.new('RGB', (W, H), (0, 0, 0)); d = ImageDraw.Draw(c)
    d.text((6, 4), title, fill=(255, 255, 255), font=FONT)
    c.paste(ov, (0, 26), ov)
    d.text((6, 26 + ov.height + 6), note, fill=(255, 255, 255), font=FONT)
    c.paste(st, (0, 26 + ov.height + 30), st)
    return c


def coreg_layers(svg_epi, svg_cont, W):
    return Image.alpha_composite(render(svg_epi, CSS_NOC, W), render(svg_cont, CSS_CONT, W))


COREG_TITLE = 'coregistration: EPI reference in its own grid; red = T1w white-matter boundary mapped into the EPI grid'
NOTE = 'zoom: axial cut 5 | sagittal cut 3 (top right) | coronal cut 5 (bottom right)'


def build_coreg(label, svg_epi, svg_cont):
    epi_hi = render(svg_epi, CSS_NOC, W2)
    hi = Image.alpha_composite(epi_hi, render(svg_cont, CSS_CONT, W2))
    lo = coreg_layers(svg_epi, svg_cont, W1)
    return sheet(label + ' | ' + COREG_TITLE, overview(lo), strip(hi, epi_hi, 2.2 / (0.963 * W2 / 1560)), NOTE)


def otsu3(v):
    h = np.bincount(v, minlength=256).astype(float); p = h / h.sum(); i = np.arange(256)
    best, bt = -1, (85, 170)
    c0 = np.cumsum(p); c1 = np.cumsum(p * i); mu = c1[-1]
    for t1 in range(1, 254, 2):
        for t2 in range(t1 + 2, 255, 2):
            w0, w1, w2 = c0[t1], c0[t2] - c0[t1], 1 - c0[t2]
            if min(w0, w1, w2) <= 0: continue
            m0 = c1[t1] / w0; m1 = (c1[t2] - c1[t1]) / w1; m2 = (mu - c1[t2]) / w2
            s = w0 * (m0 - mu) ** 2 + w1 * (m1 - mu) ** 2 + w2 * (m2 - mu) ** 2
            if s > best: best, bt = s, (t1, t2)
    return bt


def wm_boundary(tmpl, thick):
    g = np.asarray(tmpl.convert('L'))
    brain = g > 12
    t1, t2 = otsu3(g[brain])
    wm = Image.fromarray(((g > t2) * 255).astype(np.uint8))
    wm = wm.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
    w = np.asarray(wm) > 0
    er = np.asarray(Image.fromarray((w * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3))) > 0
    b = w & ~er
    bi = Image.fromarray((b * 255).astype(np.uint8))
    for _ in range(thick): bi = bi.filter(ImageFilter.MaxFilter(3))
    return np.asarray(bi) > 0, (t1, t2)


def norm_layer(svg, W, thick):
    part = render(svg, CSS_BG, W)
    tmpl = render(svg, CSS_FG + ' [id^="text"]{display:none} [id^="patch"]{display:none}', W)
    b, th = wm_boundary(tmpl, thick)
    a = np.array(part); a[b] = (255, 30, 30, 255)
    return Image.fromarray(a), part, th


NORM_TITLE = 'normalisation: participant T1w in MNI152NLin2009cAsym; red = template white-matter boundary (same cuts)'


def build_norm(label, svg):
    lo, _, th = norm_layer(svg, W1, 0)
    hi, part_hi, _ = norm_layer(svg, W2, 1)
    return sheet(label + ' | ' + NORM_TITLE, overview(lo), strip(hi, part_hi, 0.5), NOTE), th


DSEG_TITLE = 'segmentation: T1w with fMRIPrep brain-mask and tissue contours'


def build_dseg(label, svg):
    im = render(svg, '', 1560)
    ov = overview(im)
    W = ov.width; c = Image.new('RGB', (W, 26 + ov.height), (0, 0, 0)); d = ImageDraw.Draw(c)
    d.text((6, 4), label + ' | ' + DSEG_TITLE, fill=(255, 255, 255), font=FONT); c.paste(ov, (0, 26), ov)
    return c


# ---------------------------------------------------------------- jobs
def job(spec):
    kind, label, out_paths, args = spec
    if kind == 'coreg':
        epi, cont, shift = args
        se = open(epi, encoding='utf-8').read()
        sc = open(cont, encoding='utf-8').read() if cont != epi else se
        if shift is not None: sc = shift_contours(sc, shift)
        im = build_coreg(label, se, sc); info = ''
    elif kind == 'norm':
        im, th = build_norm(label, open(args[0], encoding='utf-8').read()); info = 'otsu=%s' % (th,)
    else:
        im = build_dseg(label, open(args[0], encoding='utf-8').read()); info = ''
    for p, lab in out_paths:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        if lab != label:   # relabel copy for readers: redraw the title bar only
            im2 = im.copy(); d = ImageDraw.Draw(im2); d.rectangle((0, 0, im2.width, 25), fill=(0, 0, 0))
            title = {'coreg': COREG_TITLE, 'norm': NORM_TITLE, 'dseg': DSEG_TITLE}[kind]
            d.text((6, 4), lab + ' | ' + title, fill=(255, 255, 255), font=FONT); im2.save(p)
        else:
            im.save(p)
    return label, im.size, info


def main():
    root, out_named, out_read, seed = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
    rng = random.Random(seed)
    subs = sorted(os.path.basename(p) for p in glob.glob(os.path.join(root, 'sub-*')))
    assert len(subs) == 20, subs
    def coreg_svg(s, ses, task):
        g = glob.glob(os.path.join(root, s, 'figures', '%s_%s_task-%s_*desc-coreg_bold.svg' % (s, ses, task)))
        assert len(g) == 1, (s, ses, task, g); return g[0]
    RUNS = [('ses-1', 'consolidation'), ('ses-1', 'forgetexp'), ('ses-1', 'retrieval'), ('ses-2', 'forgetexp')]
    MODELLED = {('ses-1', 'forgetexp'), ('ses-1', 'retrieval'), ('ses-2', 'forgetexp')}
    order = subs[:]; rng.shuffle(order); groups = [order[5 * k:5 * k + 5] for k in range(4)]
    specs, key = [], []
    reader_items = {r: [] for r in range(4)}
    # real items (named sheets for everyone; reader copies assigned below)
    real = {}
    for s in subs:
        for ses, task in RUNS:
            real[('coreg', s, ses, task)] = ('coreg', coreg_svg(s, ses, task))
        real[('norm', s, '', '')] = ('norm', glob.glob(os.path.join(root, s, 'figures', '*space-MNI152NLin2009cAsym_T1w.svg'))[0])
        real[('dseg', s, '', '')] = ('dseg', glob.glob(os.path.join(root, s, 'figures', '*_dseg.svg'))[0])
    displaced = {}
    controls = {}
    for r in range(4):
        S = groups[r]; nxt = groups[(r + 1) % 4]
        sg = lambda: rng.choice((-1, 1))
        for idx, (ctype, mag) in enumerate((('shift2', 2.0), ('shift5', 5.0), ('swap', None))):
            s = S[idx]; epi = coreg_svg(s, 'ses-1', 'consolidation')
            if ctype == 'swap':
                donor = nxt[0]; cont = coreg_svg(donor, 'ses-1', 'consolidation'); shift = None; desc = 'contours of %s' % donor
            else:
                cont = epi; d = mag / 2 ** 0.5; shift = (sg() * d, sg() * d); desc = 'shift dx=%+.2f dz=%+.2f mm' % shift
            controls[(r, s)] = (ctype, epi, cont, shift, desc)
            displaced.setdefault((r + 1) % 4, []).append(('coreg', s, 'ses-1', 'consolidation'))
        for s in S:
            for ses, task in RUNS:
                if ses == 'ses-1' and task == 'consolidation' and (r, s) in controls:
                    reader_items[r].append(('control', s, ses, task))
                else:
                    reader_items[r].append(('coreg', s, ses, task))
            reader_items[r].append(('norm', s, '', '')); reader_items[r].append(('dseg', s, '', ''))
    for r in range(4):
        reader_items[r] += displaced[r]
        rng.shuffle(reader_items[r])
    # build job specs: each real item once (named) + reader copies; controls only as reader copies + named controls
    copies = {}
    for r in range(4):
        for n, it in enumerate(reader_items[r], 1):
            code = 'R%d-%02d' % (r + 1, n)
            copies.setdefault(it if it[0] != 'control' else ('control', r, it[1]), []).append(
                (os.path.join(out_read, 'R%d' % (r + 1), code + '.png'), 'item ' + code))
            if it[0] == 'control':
                ctype, epi, cont, shift, desc = controls[(r, it[1])]
                key.append((code, r + 1, 'coreg', it[1], 'ses-1', 'consolidation', ctype, desc, 'no'))
            else:
                k, s, ses, task = it
                inglm = 'yes' if (k != 'coreg' or (ses, task) in MODELLED) else 'no'
                key.append((code, r + 1, k, s, ses, task, 'none', '', inglm if k == 'coreg' else 'n/a'))
    for (k, s, ses, task), (kind, path) in real.items():
        name = s if k != 'coreg' else '%s_%s_%s' % (s, ses, task)
        label = name.replace('_', ' ')
        outs = [(os.path.join(out_named, k, name + '.png'), label)] + copies.get((k, s, ses, task), [])
        args = (path, path, None) if kind == 'coreg' else (path,)
        specs.append((kind, label, outs, args))
    for (r, s), (ctype, epi, cont, shift, desc) in controls.items():
        label = 'CONTROL %s on %s ses-1 consolidation (%s)' % (ctype, s, desc)
        outs = [(os.path.join(out_named, 'controls', 'R%d_%s_%s.png' % (r + 1, ctype, s)), label)] + copies[('control', r, s)]
        specs.append(('coreg', label, outs, (epi, cont, shift)))
    os.makedirs(out_read, exist_ok=True)
    with open(os.path.join(out_read, 'KEY_do_not_share.tsv'), 'w', newline='') as f:
        w = csv.writer(f, delimiter='\t'); w.writerow(('code', 'reader', 'kind', 'sub', 'ses', 'task', 'control', 'control_detail', 'in_glm'))
        w.writerows(key)
    with ProcessPoolExecutor(max_workers=8) as ex:
        for label, size, info in ex.map(job, specs):
            print(label, size, info, flush=True)


if __name__ == '__main__':
    main()
