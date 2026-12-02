#!/usr/bin/env python3
"""RQ2 secondary ROI: check of plan step 4 (the SPM12 warp of the hippocampal-head mask to MNI) for the
one-participant test and then for every participant.

Written 2026-11-29, before any warped mask (bwHPhead_T1.nii) exists. The gates and thresholds below are fixed in
qc_records/SECONDARY_ROI_WARP_CHECK.md. This is a pipeline check, not an inclusion rule: a failed gate stops the batch
for inspection, and no participant is excluded here. Inclusion stays with the registered 50% field-of-view rule
(tools/roi_anat.py).

Gates (all must hold, per participant; hemispheres are world x < 0 and x > 0):
  G1 grid      bwHPhead_T1.nii has the shape and affine of the participant's first-level contrast images. Only the
               contrast header is read, never its data.
  G2 binary    the values are 0 and 1 only (within 1e-6, for SPM's float32 scale factor), and each hemisphere holds at least one voxel.
  G3 midline   no mask voxel lies within 5 mm of x = 0.
  G4 anatomy   per hemisphere, at least 50% of the mask voxels lie inside the same-side hippocampus of SPM12's
               Neuromorphometrics atlas (label numbers read from its XML), dilated by 2 mm. The label is put on the
               mask grid by nearest neighbour; "dilated" means voxel centres within 2 mm of a label voxel centre.
  G5 anterior  per hemisphere, the mask's y-centroid lies in the anterior half of that label's y-extent (the 2nd to
               98th percentile of the label's voxel y-coordinates on the mask grid).
  G6 volume    per hemisphere, MNI volume / native volume (lh/rh.HPhead_T1.nii) lies between 0.25 and 4. This
               catches gross failures only: the i1 > 0.2 threshold and the MNI scaling make the ratio differ from 1.
Reported, not gated: share inside the undilated label, centroids, the y position along the label (0 = posterior end,
1 = anterior end), volumes, overlap with the primary ROI's 6-mm spheres (toam_analysis.roi.RQ2_PEAKS), and the range
of the continuous warped image wHPhead_T1.nii.

The gates catch gross errors: a wrong header or deformation pairing that displaces the mask by about 2 cm or more,
a crossed midline, an empty hemisphere, non-binary values. Shifts of about 1 cm or less can pass them (the self-test
documents this). For those, one PNG per participant shows the mask contour (yellow) and the atlas hippocampus (cyan)
over the participant's normalised session-1 grey matter (wrfc1*), with the primary-ROI spheres (magenta). Look at
every PNG. A hemisphere with less than 70% inside the dilated label, or a y position below 0.6, is flagged in the
column `attention` for a closer look; the flag is not a gate.

usage: python check_head_roi_mni.py <TOAM> <out_dir> [sub ...]   (default: results/anat_roi/participants.txt)
       python check_head_roi_mni.py --atlas-selftest <TOAM> <out_dir>
The self-test builds pseudo-masks from the atlas on a real contrast grid (header only) and checks that the gates
pass and fail as designed. It also reports where each primary-ROI sphere sits relative to the atlas hippocampus.
Exit code 0 means everything passed; 1 means at least one gate failed (or a self-test expectation was not met).
Writes only inside <out_dir>, plus matplotlib's config folder ($MPLCONFIGDIR, default <TOAM>/tmp/mplconfig).
"""
import json
import math
import os
import sys
import warnings
import xml.etree.ElementTree as ET

import nibabel as nib
import numpy as np
from scipy.ndimage import distance_transform_edt

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from toam_analysis import roi  # noqa: E402

MASK, WARPED = "bwHPhead_T1.nii", "wHPhead_T1.nii"
NATIVE = {"L": "lh.HPhead_T1.nii", "R": "rh.HPhead_T1.nii"}
ATLAS = os.path.join("tools", "spm12", "tpm", "labels_Neuromorphometrics")
ATLAS_NAMES = {"L": "Left Hippocampus", "R": "Right Hippocampus"}
MIDLINE_MM = 5.0
DILATE_MM = 2.0
MIN_INSIDE = 0.5
ANTERIOR_MIN = 0.5
VOL_RATIO = (0.25, 4.0)
ATTENTION = (0.7, 0.6)          # flag (not a gate): inside the dilated label below 0.7, or y position below 0.6
Y_PCT = (2, 98)
GATES = ("G1_grid", "G2_binary", "G3_midline", "G4_anatomy", "G5_anterior", "G6_volume")
BINARY_ATOL = 1e-6   # G2 tolerance (2026-12-02): the float32 scale factor of SPM's uint8 masks, nothing more


# ---------------------------------------------------------------------------------------------------- geometry
def xyz_of(affine, ijk):
    """World coordinates (3, N) of voxel indices ijk (3, N)."""
    return affine[:3, :3] @ np.asarray(ijk, dtype=float) + affine[:3, 3:4]


def ijk_of(affine, xyz):
    """Continuous voxel indices (3, N) of world points xyz (3, N)."""
    inv = np.linalg.inv(affine)
    return inv[:3, :3] @ np.asarray(xyz, dtype=float) + inv[:3, 3:4]


def same_grid(shape_a, aff_a, shape_b, aff_b, atol=1e-4):
    return tuple(shape_a[:3]) == tuple(shape_b[:3]) and bool(np.allclose(aff_a, aff_b, atol=atol))


def lookup_nn(data, affine, xyz):
    """Nearest-neighbour values of a 3-D array at world points xyz (3, N); points outside the array give 0."""
    ijk = np.rint(ijk_of(affine, xyz)).astype(int)
    ok = np.all((ijk >= 0) & (ijk < np.array(data.shape[:3])[:, None]), axis=0)
    out = np.zeros(ijk.shape[1], dtype=data.dtype)
    out[ok] = data[ijk[0, ok], ijk[1, ok], ijk[2, ok]]
    return out


def atlas_indices(xml_path, names=None):
    """Label numbers of the requested names, read from an SPM atlas XML (<label><index>..</index><name>..</name>)."""
    names = names or ATLAS_NAMES
    found = {}                  # input: the atlas XML shipped with SPM12 in $TOAM/tools (not untrusted content)
    for lab in ET.parse(xml_path).getroot().iter("label"):
        idx, name = lab.findtext("index"), lab.findtext("name")
        if idx is not None and name is not None:
            found[name.strip()] = int(idx)
    return {k: found[v] for k, v in names.items()}  # KeyError if a name is missing


def label_reference(atlas_data, atlas_aff, index, shape, affine, dilate_mm=DILATE_MM, margin_mm=12.0):
    """One atlas label on the target grid (nearest neighbour), its dilation by dilate_mm (voxel centres within
    dilate_mm of a label voxel centre) and the label's y-extent (Y_PCT percentiles of its voxel y-coordinates).
    Returns (label, dilated, (y_lo, y_hi)), the first two as boolean arrays of the target shape."""
    rot = affine[:3, :3]
    assert np.allclose(rot, np.diag(np.diag(rot))), "the target grid must be axis-aligned"
    vox = np.argwhere(np.rint(atlas_data) == index).T
    assert vox.size, f"atlas label {index} is empty"
    lxyz = xyz_of(atlas_aff, vox)
    lo, hi = lxyz.min(1) - margin_mm, lxyz.max(1) + margin_mm
    corners = np.array(np.meshgrid(*zip(lo, hi), indexing="ij")).reshape(3, -1)
    cijk = ijk_of(affine, corners)
    i0 = np.maximum(np.floor(cijk.min(1)).astype(int), 0)
    i1 = np.minimum(np.ceil(cijk.max(1)).astype(int) + 1, np.array(shape[:3]))
    sub = tuple(int(b - a) for a, b in zip(i0, i1))
    ijk = np.indices(sub).reshape(3, -1) + i0[:, None]
    lab_sub = (np.rint(lookup_nn(atlas_data, atlas_aff, xyz_of(affine, ijk))) == index).reshape(sub)
    dil_sub = distance_transform_edt(~lab_sub, sampling=np.abs(np.diag(rot))) <= dilate_mm + 1e-6
    sl = tuple(slice(int(a), int(b)) for a, b in zip(i0, i1))
    lab = np.zeros(shape[:3], bool)
    dil = np.zeros(shape[:3], bool)
    lab[sl], dil[sl] = lab_sub, dil_sub
    ys = xyz_of(affine, np.argwhere(lab).T)[1]
    assert ys.size, f"atlas label {index} does not reach the target grid"
    return lab, dil, tuple(float(v) for v in np.percentile(ys, Y_PCT))


def sphere_count(shape, affine, centre, radius_mm=roi.RADIUS_MM):
    """Number of grid voxels whose centre lies within radius_mm of centre (as roi.sphere_mask), from a local box."""
    c = np.asarray(centre, float)
    span = np.array(np.meshgrid(*[[v - radius_mm - 2, v + radius_mm + 2] for v in c], indexing="ij")).reshape(3, -1)
    k = ijk_of(affine, span)
    i0 = np.maximum(np.floor(k.min(1)).astype(int), 0)
    i1 = np.minimum(np.ceil(k.max(1)).astype(int) + 1, np.array(shape[:3]))
    ijk = np.indices(tuple(int(b - a) for a, b in zip(i0, i1))).reshape(3, -1) + i0[:, None]
    return int((((xyz_of(affine, ijk) - c[:, None]) ** 2).sum(0) <= radius_mm ** 2).sum())


def mm3(path):
    img = nib.load(path)
    return float((np.asarray(img.dataobj) > 0.5).sum() * abs(np.linalg.det(img.affine[:3, :3])))


# ---------------------------------------------------------------------------------------------------- the gates
def evaluate(mask_data, affine, refs, native_mm3=None, grid_ref=None, peaks=roi.RQ2_PEAKS):
    """Gates G1-G6 and the reported numbers for one MNI mask.
    refs: {'L': (label, dilated, (y_lo, y_hi)), 'R': ...} on the mask grid; native_mm3: {'L': v, 'R': v}, or None
    (G6 is then not applied); grid_ref: (shape, affine) of a contrast image, or None (G1 not applied)."""
    data = np.asarray(mask_data)
    r = {}
    r["G1_grid"] = True if grid_ref is None else same_grid(data.shape, affine, grid_ref[0], grid_ref[1])
    u = np.unique(data)   # SPM stores a 0/1 uint8 image as 0/255 with scale factor float32(1/255): 1 reads 1+5.9e-8
    binary = bool(np.all(np.isclose(u, 0, rtol=0, atol=BINARY_ATOL) | np.isclose(u, 1, rtol=0, atol=BINARY_ATOL)))
    m = data > 0.5
    ijk = np.argwhere(m).T
    xyz = xyz_of(affine, ijk) if ijk.size else np.zeros((3, 0))
    vvol = float(abs(np.linalg.det(affine[:3, :3])))
    sides = {"L": xyz[0] < 0, "R": xyz[0] > 0}
    r["n_mask"] = int(m.sum())
    r["n_midline"] = int((np.abs(xyz[0]) < MIDLINE_MM).sum())
    r["G2_binary"] = binary and all(bool(s.any()) for s in sides.values())
    r["G3_midline"] = r["n_midline"] == 0
    g4 = g5 = g6 = True
    for h, sel in sides.items():
        lab, dil, (ylo, yhi) = refs[h]
        n = int(sel.sum())
        r[f"{h}_n"], r[f"{h}_mm3"] = n, n * vvol
        r[f"{h}_label_y_lo"], r[f"{h}_label_y_hi"] = ylo, yhi
        if n:
            idx = tuple(ijk[:, sel])
            c = xyz[:, sel].mean(1)
            r[f"{h}_inside_dil"] = float(dil[idx].mean())
            r[f"{h}_inside_label"] = float(lab[idx].mean())
            r[f"{h}_cx"], r[f"{h}_cy"], r[f"{h}_cz"] = (float(v) for v in c)
            r[f"{h}_y_rel"] = float((c[1] - ylo) / (yhi - ylo))
        else:
            for k in ("inside_dil", "inside_label", "cx", "cy", "cz", "y_rel"):
                r[f"{h}_{k}"] = float("nan")
        g4 &= r[f"{h}_inside_dil"] >= MIN_INSIDE
        g5 &= r[f"{h}_y_rel"] > ANTERIOR_MIN
        if native_mm3 is not None:
            r[f"{h}_native_mm3"] = float(native_mm3[h])
            r[f"{h}_vol_ratio"] = r[f"{h}_mm3"] / native_mm3[h] if native_mm3[h] > 0 else float("nan")
            g6 &= VOL_RATIO[0] <= r[f"{h}_vol_ratio"] <= VOL_RATIO[1]
    r["G4_anatomy"], r["G5_anterior"], r["G6_volume"] = bool(g4), bool(g5), bool(g6)
    r["attention"] = ";".join(h for h in "LR" if not (r[f"{h}_inside_dil"] >= ATTENTION[0]
                                                      and r[f"{h}_y_rel"] >= ATTENTION[1]))
    for k, c in enumerate(peaks, 1):
        n_in = int((((xyz - np.asarray(c, float)[:, None]) ** 2).sum(0) <= roi.RADIUS_MM ** 2).sum())
        n_sp = sphere_count(data.shape, affine, c)
        r[f"peak{k}"] = str(tuple(c))
        r[f"peak{k}_n_mask"] = n_in
        r[f"peak{k}_share_of_sphere"] = n_in / n_sp if n_sp else float("nan")
    r["failed_gates"] = ";".join(g for g in GATES if not r[g])
    r["passed"] = r["failed_gates"] == ""
    return r


# ---------------------------------------------------------------------------------------------------- figure
def sample_plane(data, affine, axis, value, u_range, v_range, step=0.5):
    """Nearest-neighbour samples of a 3-D image on a world plane: axis 0 = sagittal (u = y, v = z), 1 = coronal
    (u = x, v = z), 2 = axial (u = x, v = y). Returns (array of shape (len(vs), len(us)), us, vs); NaN outside."""
    us = np.arange(u_range[0], u_range[1] + 1e-9, step)
    vs = np.arange(v_range[0], v_range[1] + 1e-9, step)
    U, V = np.meshgrid(us, vs, indexing="xy")
    pts = np.zeros((3, U.size))
    uax, vax = {0: (1, 2), 1: (0, 2), 2: (0, 1)}[axis]
    pts[axis], pts[uax], pts[vax] = value, U.ravel(), V.ravel()
    ijk = np.rint(ijk_of(affine, pts)).astype(int)
    ok = np.all((ijk >= 0) & (ijk < np.array(data.shape[:3])[:, None]), axis=0)
    out = np.full(U.size, np.nan)
    out[ok] = np.asarray(data[ijk[0, ok], ijk[1, ok], ijk[2, ok]], dtype=float)
    return out.reshape(U.shape), us, vs


def plot_check(png, title, mask_data, affine, refs, bg, row, peaks=roi.RQ2_PEAKS):
    """2 x 3 panels (left and right hemisphere; sagittal, coronal, axial through the hemisphere's centroid)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Circle

    bg_data, bg_aff = bg
    pos = bg_data[np.isfinite(bg_data) & (bg_data > 0)]
    vmax = float(np.percentile(pos, 99.5)) if pos.size else 1.0
    mask_u8 = (np.asarray(mask_data) > 0.5).astype(np.uint8)
    lab_u8 = (refs["L"][0] | refs["R"][0]).astype(np.uint8)
    fig, axes = plt.subplots(2, 3, figsize=(12, 7.6))
    for i, h in enumerate("LR"):
        c = (row[f"{h}_cx"], row[f"{h}_cy"], row[f"{h}_cz"])
        if not all(np.isfinite(c)):
            for ax in axes[i]:
                ax.text(0.5, 0.5, f"{h}: no mask voxels", ha="center", transform=ax.transAxes)
                ax.set_axis_off()
            continue
        views = [(0, c[0], (c[1] - 30, c[1] + 30), (c[2] - 22, c[2] + 22), "sagittal x", "y (mm)", "z (mm)"),
                 (1, c[1], (c[0] - 25, c[0] + 25), (c[2] - 22, c[2] + 22), "coronal y", "x (mm)", "z (mm)"),
                 (2, c[2], (c[0] - 25, c[0] + 25), (c[1] - 30, c[1] + 30), "axial z", "x (mm)", "y (mm)")]
        for j, (axis, val, ur, vr, name, ul, vl) in enumerate(views):
            ax = axes[i, j]
            B, us, vs = sample_plane(bg_data, bg_aff, axis, val, ur, vr)
            M = np.nan_to_num(sample_plane(mask_u8, affine, axis, val, ur, vr)[0])
            L = np.nan_to_num(sample_plane(lab_u8, affine, axis, val, ur, vr)[0])
            ax.imshow(B, origin="lower", extent=(us[0], us[-1], vs[0], vs[-1]), cmap="gray", vmin=0, vmax=vmax,
                      interpolation="nearest")
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                if L.any():
                    ax.contour(us, vs, L, levels=[0.5], colors="cyan", linewidths=1.0)
                if M.any():
                    ax.contour(us, vs, M, levels=[0.5], colors="yellow", linewidths=1.3)
            uax, vax = {0: (1, 2), 1: (0, 2), 2: (0, 1)}[axis]
            for p in peaks:
                d = abs(p[axis] - val)
                if d < roi.RADIUS_MM:
                    ax.add_patch(Circle((p[uax], p[vax]), math.sqrt(roi.RADIUS_MM ** 2 - d ** 2), fill=False,
                                        ec="magenta", ls="--", lw=1.0))
            ax.set_xlim(us[0], us[-1])
            ax.set_ylim(vs[0], vs[-1])
            ax.set_title(f"{h}: {name} = {val:.1f}", fontsize=9)
            ax.set_xlabel(ul, fontsize=8)
            ax.set_ylabel(vl, fontsize=8)
            ax.tick_params(labelsize=7)
    stats = "   ".join(f"{h}: inside label+2mm {row[f'{h}_inside_dil']:.2f}, y position {row[f'{h}_y_rel']:.2f}"
                       for h in "LR")
    verdict = "PASS" if row["passed"] else "FAIL: " + row["failed_gates"]
    fig.suptitle(f"{title}   [{verdict}]\nyellow: warped head mask; cyan: Neuromorphometrics hippocampus; "
                 f"magenta: primary-ROI 6-mm spheres\n{stats}", fontsize=9)
    fig.tight_layout()
    fig.savefig(png, dpi=110)
    plt.close(fig)


# ---------------------------------------------------------------------------------------------------- self-test
def shift_mm(mask, affine, d_mm, axis, lateral=False):
    """Shift a mask by d_mm along a world axis (zero fill, no wrap). lateral=True moves each hemisphere away from the
    midline (x < 0 to more negative x, x > 0 to more positive x)."""
    def _shift(a, ax, k):
        out = np.zeros_like(a)
        if k == 0:
            return a.copy()
        src, dst = [slice(None)] * 3, [slice(None)] * 3
        src[ax], dst[ax] = (slice(0, a.shape[ax] - k), slice(k, None)) if k > 0 else (slice(-k, None),
                                                                                       slice(0, a.shape[ax] + k))
        out[tuple(dst)] = a[tuple(src)]
        return out

    step = affine[axis, axis]
    if not lateral:
        return _shift(mask, axis, int(round(d_mm / step)))
    x = xyz_of(affine, np.vstack([np.arange(mask.shape[0]), np.zeros((2, mask.shape[0]))]))[0]
    left, right = mask.copy(), mask.copy()
    left[x >= 0] = 0
    right[x <= 0] = 0
    return _shift(left, 0, int(round(-d_mm / step))) | _shift(right, 0, int(round(d_mm / step)))


def pseudo_head(refs, shape, affine, front=0.35):
    """The anterior `front` share (along y) of each atlas hippocampus: a stand-in for a correct head mask."""
    m = np.zeros(shape[:3], np.uint8)
    for h in "LR":
        lab, _, (ylo, yhi) = refs[h]
        ijk = np.argwhere(lab).T
        keep = xyz_of(affine, ijk)[1] >= ylo + (1 - front) * (yhi - ylo)
        m[tuple(ijk[:, keep])] = 1
    return m


def selftest_cases(refs, shape, affine):
    """(name, mask, expectation) with expectation 'pass', 'fail' or 'report' (documents a known limit)."""
    good = pseudo_head(refs, shape, affine)
    mid = good.copy()
    k = np.rint(ijk_of(affine, np.array([[0.0], [-20.0], [-15.0]]))).astype(int)[:, 0]
    mid[k[0] - 1:k[0] + 2, k[1] - 1:k[1] + 2, k[2] - 1:k[2] + 2] = 1
    xs = xyz_of(affine, np.vstack([np.arange(shape[0]), np.zeros((2, shape[0]))]))[0]
    no_right = good.copy()
    no_right[xs > 0] = 0
    nonbin = good.copy()
    nonbin[tuple(np.argwhere(good)[0])] = 2
    return [("good: anterior 35% of the atlas hippocampus", good, "pass"),
            ("shifted 10 mm posterior", shift_mm(good, affine, -10, 1), "report"),
            ("shifted 10 mm lateral", shift_mm(good, affine, 10, 0, lateral=True), "report"),
            ("shifted 10 mm superior", shift_mm(good, affine, 10, 2), "report"),
            ("shifted 20 mm posterior", shift_mm(good, affine, -20, 1), "fail"),
            ("shifted 20 mm lateral", shift_mm(good, affine, 20, 0, lateral=True), "fail"),
            ("shifted 20 mm superior", shift_mm(good, affine, 20, 2), "fail"),
            ("3x3x3 voxels added at x = 0", mid, "fail"),
            ("right hemisphere empty", no_right, "fail"),
            ("one voxel with value 2", nonbin, "fail")]


def peak_positions(refs, shape, affine, good, peaks=roi.RQ2_PEAKS):
    """Where each primary-ROI sphere sits relative to the atlas hippocampus and to the pseudo head."""
    rows = []
    for c in peaks:
        h = "L" if c[0] < 0 else "R"
        lab, dil, (ylo, yhi) = refs[h]
        cc = np.asarray(c, float)
        span = np.array(np.meshgrid(*[[v - 8, v + 8] for v in cc], indexing="ij")).reshape(3, -1)
        kk = ijk_of(affine, span)
        i0 = np.maximum(np.floor(kk.min(1)).astype(int), 0)
        i1 = np.minimum(np.ceil(kk.max(1)).astype(int) + 1, np.array(shape[:3]))
        ijk = np.indices(tuple(int(b - a) for a, b in zip(i0, i1))).reshape(3, -1) + i0[:, None]
        ijk = ijk[:, ((xyz_of(affine, ijk) - cc[:, None]) ** 2).sum(0) <= roi.RADIUS_MM ** 2]
        idx = tuple(ijk)
        rows.append({"peak": str(tuple(c)), "side": h, "n_sphere": int(ijk.shape[1]),
                     "share_in_label": float(lab[idx].mean()), "share_in_label_dil2mm": float(dil[idx].mean()),
                     "share_in_pseudo_head": float((good[idx] > 0).mean()),
                     "centre_y_position": float((cc[1] - ylo) / (yhi - ylo)), "label_y_lo": ylo, "label_y_hi": yhi})
    return rows


# ---------------------------------------------------------------------------------------------------- runs
def load_atlas(toam):
    img = nib.load(os.path.join(toam, ATLAS + ".nii"))
    return np.asarray(img.dataobj), img.affine, atlas_indices(os.path.join(toam, ATLAS + ".xml"))


def contrast_header(toam, sub):
    """(shape, affine, path) of the participant's first contrast image; only the header is read. A participant with no
    eligible contrast (empty contrasts.tsv; 2026-12-02: sub-63158) has no contrast image, so the grid comes from the
    same first level's mask.nii, which SPM writes on the grid of its betas and contrasts."""
    import pandas as pd
    sp = json.load(open(os.path.join(toam, "results", "roi_inputs", "hipp", f"spec_{sub}.json")))
    cons = pd.read_csv(os.path.join(sp["outdir"], "contrasts.tsv"), sep="\t")
    path = os.path.join(sp["outdir"], str(cons.iloc[0, 1]) if len(cons) else "mask.nii")
    img = nib.load(path)
    return img.shape[:3], img.affine, path


def participants(toam):
    with open(os.path.join(toam, "results", "anat_roi", "participants.txt")) as f:
        return [s.strip() for s in f if s.strip()]


def write_tsv(rows, path):
    import pandas as pd
    t = pd.DataFrame(rows)
    t.to_csv(path, sep="\t", index=False, float_format="%.4f")
    return t


def run(toam, out, subs):
    os.environ.setdefault("MPLCONFIGDIR", os.path.join(toam, "tmp", "mplconfig"))
    os.makedirs(os.path.join(out, "png"), exist_ok=True)
    atlas, atlas_aff, idx = load_atlas(toam)
    rows, cache = [], {}
    for sub in subs:
        d = os.path.join(toam, "derivatives", "anat_roi", sub)
        mimg = nib.load(os.path.join(d, MASK))
        key = (tuple(mimg.shape), tuple(np.round(mimg.affine, 6).ravel()))
        if key not in cache:
            cache[key] = {h: label_reference(atlas, atlas_aff, idx[h], mimg.shape, mimg.affine) for h in "LR"}
        refs = cache[key]
        shape, aff, con_path = contrast_header(toam, sub)
        native = {h: mm3(os.path.join(d, NATIVE[h])) for h in "LR"}
        data = np.asarray(mimg.dataobj)
        r = {"sub": sub}
        r.update(evaluate(data, mimg.affine, refs, native, (shape, aff)))
        w = np.asarray(nib.load(os.path.join(d, WARPED)).dataobj, dtype=float)
        r["w_min"], r["w_max"] = float(np.nanmin(w)), float(np.nanmax(w))
        r["contrast_header"] = con_path
        anat = os.path.join(toam, "derivatives", "spmMB", sub, "preproc", "ses-1", "anat")
        bg = sorted(f for f in os.listdir(anat) if f.startswith("wrfc1") and f.endswith(".nii"))
        assert len(bg) == 1, (sub, "expected one session-1 wrfc1 image", bg)
        bimg = nib.load(os.path.join(anat, bg[0]))
        plot_check(os.path.join(out, "png", f"{sub}_mni_check.png"), f"{sub} (background: {bg[0][:5]}, ses-1)",
                   data, mimg.affine, refs, (np.asarray(bimg.dataobj, dtype=float), bimg.affine), r)
        rows.append(r)
        print(f"{sub}: {'PASS' if r['passed'] else 'FAIL ' + r['failed_gates']}"
              f"{'  attention ' + r['attention'] if r['attention'] else ''}  "
              + "  ".join(f"{h} inside {r[f'{h}_inside_dil']:.2f} ypos {r[f'{h}_y_rel']:.2f} "
                          f"vol x{r.get(f'{h}_vol_ratio', float('nan')):.2f}" for h in "LR"), flush=True)
    t = write_tsv(rows, os.path.join(out, "mni_check.tsv"))
    print(f"{int(t['passed'].sum())}/{len(t)} passed; table {os.path.join(out, 'mni_check.tsv')}")
    return 0 if bool(t["passed"].all()) else 1


def selftest(toam, out):
    os.environ.setdefault("MPLCONFIGDIR", os.path.join(toam, "tmp", "mplconfig"))
    os.makedirs(out, exist_ok=True)
    atlas, atlas_aff, idx = load_atlas(toam)
    sub = participants(toam)[0]
    shape, affine, con_path = contrast_header(toam, sub)
    print(f"grid from the header of {con_path}: {shape}, voxel {np.abs(np.diag(affine)[:3])}")
    print(f"atlas labels from XML: {idx}")
    refs = {h: label_reference(atlas, atlas_aff, idx[h], shape, affine) for h in "LR"}
    rows, ok = [], True
    for name, m, expect in selftest_cases(refs, shape, affine):
        r = {"case": name, "expect": expect}
        r.update(evaluate(m, affine, refs, None, (shape, affine)))
        got = "pass" if r["passed"] else "fail"
        r["met"] = expect == "report" or got == expect
        ok &= r["met"]
        rows.append(r)
        print(f"  {name:45s} expect {expect:6s} got {got:4s} {r['failed_gates']:22s} "
              + "  ".join(f"{h} inside {r[f'{h}_inside_dil']:.2f} ypos {r[f'{h}_y_rel']:.2f}" for h in "LR"))
    write_tsv(rows, os.path.join(out, "selftest_cases.tsv"))
    good = selftest_cases(refs, shape, affine)[0][1]
    peaks = peak_positions(refs, shape, affine, good)
    write_tsv(peaks, os.path.join(out, "selftest_peaks.tsv"))
    for p in peaks:
        print(f"  primary-ROI sphere {p['peak']} ({p['side']}): {p['share_in_label']:.2f} inside the atlas "
              f"hippocampus ({p['share_in_label_dil2mm']:.2f} with 2 mm), {p['share_in_pseudo_head']:.2f} inside "
              f"the pseudo head; centre at y position {p['centre_y_position']:.2f} of the label "
              f"(y {p['label_y_lo']:.1f} to {p['label_y_hi']:.1f})")
    tpm = nib.load(os.path.join(toam, "tools", "spm12", "tpm", "TPM.nii"))
    plot_check(os.path.join(out, "selftest_good.png"), "self-test: pseudo head (background: SPM TPM grey matter)",
               good, affine, refs, (np.asarray(tpm.dataobj[..., 0], dtype=float), tpm.affine), rows[0])
    print("self-test", "PASSED" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "--atlas-selftest":
        sys.exit(selftest(a[1], a[2]))
    sys.exit(run(a[0], a[1], a[2:] or participants(a[0])))
