#!/usr/bin/env python3
"""Registered QC overlay (preregistration Part 5) applied post hoc to the fMRIPrep route of RQ3. Protocol, fixed
before any image was made: qc_records/FMRIPREP_OVERLAY_QC.md. The rule: "each participant's normalised mean EPI is
overlaid on the MNI template and on the participant's normalised T1 image; participants whose hippocampal region is
visibly misaligned are excluded, and the images and decisions are archived".

Sibling of tools/qc_overlays.py (SPM route): the same cuts, zoom, peaks and contour levels. It uses nibabel, scipy and
matplotlib only, so it runs in the fMRIPrep container and in the Mac test environment. One sheet per participant, one
row per modelled run (learning = ses-1 forgetexp, 30-min test = ses-1 retrieval, 24-h test = ses-2 forgetexp):
  - background: mean of the first 20 volumes of the unsmoothed MNI152NLin2009cAsym desc-preproc BOLD, scaled to its
    2nd-98th percentile inside the field of view (only those 20 volumes are read);
  - red contour: the template's grey matter (TemplateFlow MNI152NLin2009cAsym res-01 GM probseg, p = 0.5);
  - cyan contour: the participant's grey matter from fMRIPrep's anatomical outputs in the same space (p = 0.5);
  - yellow markers: the published peaks, filled when the peak lies in the cut, open when projected onto it.
Numbers per run, as in the SPM route: share of the EPI coverage inside the template (grey matter > 0.05) and Dice of
participant vs template grey matter inside the coverage (a normalisation check, not evidence of coregistration).
Reads no events, responses or contrast images. Writes only inside <TOAM>, into a new or empty folder.

usage: python qc_overlays_fmriprep.py <TOAM> <out_dir> [--check] [--template-gm FILE] [sub ...]
  --check  pre-flight only: lists the inputs and their sizes, reads no voxel data, exits 1 if anything is missing.
"""
import argparse
import glob
import hashlib
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import nibabel as nib  # noqa: E402
import numpy as np  # noqa: E402
from scipy.ndimage import map_coordinates  # noqa: E402

FMRIPREP = "derivatives/fmriprep-25.2.7"
SPACE = "space-MNI152NLin2009cAsym"
TEMPLATE_GM = "tmp/templateflow/tpl-MNI152NLin2009cAsym/tpl-MNI152NLin2009cAsym_res-01_label-GM_probseg.nii.gz"
RUNS = (("learning", "ses-1", "forgetexp"), ("30min", "ses-1", "retrieval"), ("24h", "ses-2", "forgetexp"))
NVOL = 20
PEAKS = {"L": (-27.0, -16.0, -14.0), "R": (39.0, -22.0, -12.0)}
VIEWS = (("x", -27.0, "sagittal x=-27 (L peak)"), ("x", 39.0, "sagittal x=39 (R peak)"),
         ("y", -19.0, "coronal y=-19"))
# zoom as in tools/qc_overlays.py: (horizontal mm range, vertical mm range); sagittal: y (posterior left) by z,
# coronal: x (left on the left) by z
LIMS = {"x": ((-62.0, 22.0), (-48.0, 22.0)), "y": ((-58.0, 58.0), (-48.0, 22.0))}
STEP = 0.5  # mm, sampling of the 2-D cuts


def find_inputs(toam, sub):
    """The three modelled runs' MNI BOLD and the participant's MNI grey-matter map (lists, normally of length 1)."""
    fp = os.path.join(toam, FMRIPREP, sub)
    runs = {name: sorted(glob.glob(f"{fp}/{ses}/func/{sub}_{ses}_task-{task}_*{SPACE}_desc-preproc_bold.nii.gz"))
            for name, ses, task in RUNS}
    gm = sorted(glob.glob(f"{fp}/anat/{sub}_*{SPACE}_label-GM_probseg.nii.gz"))
    return runs, gm


def subjects(toam):
    return sorted(os.path.basename(p) for p in glob.glob(os.path.join(toam, FMRIPREP, "sub-*")) if os.path.isdir(p))


def _nonempty(p):
    return os.path.isfile(p) and os.path.getsize(p) > 0


def preflight(toam, subs, template_gm):
    """Problems that stop the run (empty list = go). Reads file names and sizes only."""
    problems = []
    if not _nonempty(template_gm):
        problems.append(f"template grey matter missing or empty (fetching it would be a download): {template_gm}")
    if not subs:
        problems.append("no participant found")
    for s in subs:
        runs, gm = find_inputs(toam, s)
        for name, files in runs.items():
            if len(files) != 1:
                problems.append(f"{s} {name}: {len(files)} MNI BOLD files")
            elif not _nonempty(files[0]):
                problems.append(f"{s} {name}: empty file {files[0]}")
        if len(gm) != 1:
            problems.append(f"{s}: {len(gm)} MNI grey-matter maps")
        elif not _nonempty(gm[0]):
            problems.append(f"{s}: empty file {gm[0]}")
    return problems


def mean_first(path, n=NVOL):
    """Mean of the first n volumes; slicing the proxy reads only those volumes, never the whole 4-D array."""
    img = nib.load(path)
    if len(img.shape) != 4:
        raise ValueError(f"not 4-D: {path} {img.shape}")
    k = min(n, img.shape[3])
    data = np.asarray(img.dataobj[..., :k], dtype=np.float32)
    return data.mean(axis=3), img.affine, k


def to_grid(src, src_aff, shape, aff, order=1):
    """Resample a 3-D array onto another voxel grid through world (mm) coordinates; 0 outside the source."""
    ijk = np.indices(shape, dtype=np.float32).reshape(3, -1)
    xyz = aff[:3, :3] @ ijk + aff[:3, 3:4]
    v = np.linalg.inv(src_aff)[:3] @ np.vstack([xyz, np.ones((1, xyz.shape[1]))])
    return map_coordinates(np.asarray(src, dtype=np.float32), v, order=order, cval=0.0).reshape(shape)


def cut(data, aff, mode, c, order=1, outside=np.nan):
    """Sample a sagittal (mode 'x') or coronal (mode 'y') plane at c mm on a STEP-mm grid over the zoom window.
    Returns horizontal and vertical mm coordinates and the plane (rows = vertical, increasing upwards)."""
    (h0, h1), (v0, v1) = LIMS[mode]
    hs = np.arange(h0, h1 + STEP / 2, STEP)
    vs = np.arange(v0, v1 + STEP / 2, STEP)
    hh, vv = np.meshgrid(hs, vs)
    cc = np.full_like(hh, c)
    xyz = np.stack([cc, hh, vv]) if mode == "x" else np.stack([hh, cc, vv])
    v = np.linalg.inv(aff)[:3] @ np.vstack([xyz.reshape(3, -1), np.ones((1, hh.size))])
    out = map_coordinates(np.asarray(data, dtype=np.float32), v, order=order, cval=outside)
    return hs, vs, out.reshape(hh.shape)


def _contour(ax, hs, vs, plane, colour):
    p = np.nan_to_num(plane)
    if p.min() < 0.5 < p.max():
        ax.contour(hs, vs, p, levels=[0.5], colors=colour, linewidths=1.0)


def _panel(ax, epi, epi_aff, lo, hi, tpl, tpl_aff, gm, gm_aff, mode, c, title):
    hs, vs, e = cut(epi, epi_aff, mode, c)
    cmap = plt.get_cmap("gray").with_extremes(bad="black")
    ax.imshow(np.ma.masked_invalid(e), cmap=cmap, vmin=lo, vmax=hi, origin="lower", interpolation="nearest",
              extent=(hs[0] - STEP / 2, hs[-1] + STEP / 2, vs[0] - STEP / 2, vs[-1] + STEP / 2))
    _contour(ax, hs, vs, cut(tpl, tpl_aff, mode, c, outside=0.0)[2], "r")
    if gm is not None:
        _contour(ax, hs, vs, cut(gm, gm_aff, mode, c, outside=0.0)[2], "c")
    for x, y, z in PEAKS.values():
        h, d = (y, abs(x - c)) if mode == "x" else (x, abs(y - c))
        ax.plot(h, z, ls="none", marker="o", ms=7, mew=1.5, mec="yellow", mfc="yellow" if d < STEP else "none")
    (h0, h1), (v0, v1) = LIMS[mode]
    ax.set_xlim(h0, h1)
    ax.set_ylim(v0, v1)
    ax.set_aspect("equal")
    ax.set_xticks([])
    ax.set_yticks([])
    lab = ("P", "A") if mode == "x" else ("L", "R")
    ax.text(0.01, 0.02, lab[0], transform=ax.transAxes, color="w", fontsize=9)
    ax.text(0.97, 0.02, lab[1], transform=ax.transAxes, color="w", fontsize=9)
    ax.set_title(title, fontsize=10, color="w")


def _sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def sheet(toam, sub, out, tpl, tpl_aff):
    """One participant: the sheet PNG, summary rows and input rows."""
    runs, gm_files = find_inputs(toam, sub)
    gimg = nib.load(gm_files[0])
    gm, gm_aff = np.asarray(gimg.dataobj, dtype=np.float32), gimg.affine
    rows, inputs = [], [("anat_gm", sub, "", gm_files[0], os.path.getsize(gm_files[0]), _sha256(gm_files[0]))]
    fig, axes = plt.subplots(len(RUNS), len(VIEWS), figsize=(18, 4 * len(RUNS)), facecolor="black")
    grids = {}
    for i, (name, _, _) in enumerate(RUNS):
        f = runs[name][0]
        inputs.append(("bold_mni", sub, name, f, os.path.getsize(f), ""))
        m, aff, k = mean_first(f)
        cov = m > 0.05 * np.nanmax(m)
        lo, hi = np.percentile(m[cov], [2, 98])
        key = (m.shape, aff.round(4).tobytes())
        if key not in grids:  # template and participant maps on this run's grid (the three runs normally share it)
            grids[key] = (to_grid(tpl, tpl_aff, m.shape, aff, 1), to_grid(tpl, tpl_aff, m.shape, aff, 0),
                          to_grid(gm, gm_aff, m.shape, aff, 1))
        t_c, t_n, g_c = grids[key]
        inside = float((cov & (t_n > 0.05)).sum() / max(cov.sum(), 1))
        a, b = (g_c > 0.5) & cov, (t_c > 0.5) & cov
        dice = float(2 * (a & b).sum() / max(a.sum() + b.sum(), 1))
        rows.append((sub, name, os.path.basename(f), k, f"{inside:.4f}", f"{dice:.4f}"))
        for j, (mode, c, label) in enumerate(VIEWS):
            _panel(axes[i, j], m, aff, lo, hi, tpl, tpl_aff, gm, gm_aff, mode, c,
                   f"{sub} {name} {label} | GM Dice {dice:.2f}")
    fig.suptitle(f"{sub}: fMRIPrep route, MNI152NLin2009cAsym; red = template GM, cyan = participant GM (p = 0.5); "
                 "post hoc check, qc_records/FMRIPREP_OVERLAY_QC.md", color="w", fontsize=11)
    fig.savefig(os.path.join(out, f"{sub}_qc_fmriprep.png"), dpi=100, facecolor="black", bbox_inches="tight")
    plt.close(fig)
    return rows, inputs


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("toam")
    ap.add_argument("out")
    ap.add_argument("subs", nargs="*")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--template-gm")
    a = ap.parse_args(argv)
    toam, out = os.path.realpath(a.toam), os.path.realpath(a.out)
    if not out.startswith(toam + os.sep):
        raise SystemExit(f"refusing to write outside TOAM: {out}")
    if os.path.basename(out) == "qc_overlays_v2":
        raise SystemExit("refusing to write into the SPM-route folder qc_overlays_v2")
    tpl_file = a.template_gm or os.path.join(toam, TEMPLATE_GM)
    subs = a.subs or subjects(toam)
    problems = preflight(toam, subs, tpl_file)
    print(f"participants {len(subs)}; template {tpl_file} "
          f"({os.path.getsize(tpl_file) if os.path.isfile(tpl_file) else 'missing'} bytes)", flush=True)
    for s in subs:
        runs, gm = find_inputs(toam, s)
        sizes = " ".join(f"{n}={os.path.getsize(f[0]) if len(f) == 1 else len(f)}" for n, f in runs.items())
        print(f"  {s}: {sizes} gm={len(gm)}", flush=True)
    for p in problems:
        print("PROBLEM", p, flush=True)
    if problems:
        return 1
    if a.check:
        print("pre-flight passed", flush=True)
        return 0
    if os.path.isdir(out) and os.listdir(out):
        raise SystemExit(f"output folder is not empty: {out}")
    os.makedirs(out, exist_ok=True)
    timg = nib.load(tpl_file)
    tpl, tpl_aff = np.asarray(timg.dataobj, dtype=np.float32), timg.affine
    rows, inputs = [], [("template_gm", "", "", tpl_file, os.path.getsize(tpl_file), _sha256(tpl_file))]
    for s in subs:
        r, i = sheet(toam, s, out, tpl, tpl_aff)
        rows += r
        inputs += i
        print("ok", s, flush=True)
    with open(os.path.join(out, "qc_summary_fmriprep.tsv"), "w") as fh:
        fh.write("sub\trun\tfile\tn_volumes_averaged\tepi_coverage_inside_template\tgm_dice_participant_vs_template\n")
        fh.writelines("\t".join(str(x) for x in r) + "\n" for r in rows)
    with open(os.path.join(out, "inputs.tsv"), "w") as fh:
        fh.write("role\tsub\trun\tpath\tsize_bytes\tsha256\n")
        fh.writelines("\t".join(str(x) for x in r) + "\n" for r in inputs)
    return 0


if __name__ == "__main__":
    sys.exit(main())
