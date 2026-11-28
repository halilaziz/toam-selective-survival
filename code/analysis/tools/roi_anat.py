#!/usr/bin/env python3
"""RQ2 secondary ROI, steps 5-6 of qc_records/SECONDARY_ROI_PLAN.md: each participant's anatomical hippocampal head
(FreeSurfer 7.2.0 HP_head, warped to MNI with the session-1 SPM12 deformation: bwHPhead_T1.nii from warp_head_roi.m)
restricted to the field of view of both retrieval runs.

Field of view as in the primary-ROI correction (ROI_FOV_CORRECTION_PLAN.md, tools/roi_fov.py): voxels non-zero and
finite in the first volume of each retrieval run's normalised images (wra*). A participant is included only if at
least 50% of the mask voxels lie inside the 30-min field of view AND at least 50% inside the 24-h field of view (the
registered rule). The ROI value is the mean contrast over the mask voxels inside both fields of view (and finite).
roi.anatomical_roi_mean is not used: it counts finite contrast voxels as covered, which the union analysis mask with
int16 zeros makes true almost everywhere, so the 50% rule would never apply.
Output has the columns of `run_toam.py roi` (plus coverage columns), so that `run_toam.py group` runs unchanged.
usage: python roi_anat.py <specs dir> <anat_roi dir> <out csv>"""
import glob
import json
import os
import sys

import nibabel as nib
import numpy as np
import pandas as pd

MIN_COVERAGE = 0.5
MASK_NAME = "bwHPhead_T1.nii"


def fov_volume1(path):
    """(image, field-of-view mask): voxels non-zero and finite in volume 1 of a normalised run."""
    img = nib.load(path)
    v = np.asarray(img.dataobj[..., 0] if img.ndim == 4 else img.dataobj, dtype=float)
    return img, np.isfinite(v) & (v != 0)


def coverage(mask, fov30, fov24, min_coverage=MIN_COVERAGE):
    """(share of mask voxels in the 30-min field of view, same for 24 h, included under the registered rule)."""
    n = int(mask.sum())
    if n == 0:
        return 0.0, 0.0, False
    c30, c24 = float(fov30[mask].mean()), float(fov24[mask].mean())
    return c30, c24, bool(c30 >= min_coverage and c24 >= min_coverage)


def masked_mean(mask, fov30, fov24, data):
    """(mean of data over mask voxels inside both fields of view and finite, number of such voxels)."""
    keep = mask & fov30 & fov24 & np.isfinite(data)
    return (float(data[keep].mean()) if keep.any() else float("nan")), int(keep.sum())


def same_grid(a, b):
    return a.shape[:3] == b.shape[:3] and np.allclose(a.affine, b.affine, atol=1e-4)


def main(specs, anat_dir, out):
    rows = []
    for f in sorted(glob.glob(os.path.join(specs, "spec_sub-*.json"))):
        sp = json.load(open(f))
        assert sp["arm"] == "hipp", "RQ2 only"
        fov, ref = {}, None
        for S in sp["sessions"]:
            if S["kind"] not in ("30min", "24h"):
                continue
            w = sorted(glob.glob(os.path.join(S["func_dir"], f"wra*task-{S['task']}_*bold.nii")))
            assert len(w) == 1, (sp["sub"], S["kind"], w)
            img, fov[S["kind"]] = fov_volume1(w[0])
            ref = img if ref is None else ref
            assert same_grid(ref, img), (sp["sub"], "run grids differ")
        mimg = nib.load(os.path.join(anat_dir, sp["sub"], MASK_NAME))
        assert same_grid(mimg, ref), (sp["sub"], "head mask is not on the grid of the runs (plan step 4 assertion)")
        mask = np.asarray(mimg.dataobj, dtype=float) > 0.5
        c30, c24, inc = coverage(mask, fov["30min"], fov["24h"])
        row = {"sub": sp["sub"], "arm": sp["arm"], "n_mask": int(mask.sum()), "coverage_30min": c30,
               "coverage_24h": c24, "included": inc}
        tsv = os.path.join(sp["outdir"], "contrasts.tsv")
        cons = dict(pd.read_csv(tsv, sep="\t").itertuples(index=False)) if os.path.exists(tsv) else {}
        for c in sp["contrasts"]:
            name = c["name"]
            if name not in cons:
                row[name] = np.nan
                continue
            con = nib.load(os.path.join(sp["outdir"], cons[name]))
            assert same_grid(con, ref), (sp["sub"], name, "grid mismatch")
            val, nk = masked_mean(mask, fov["30min"], fov["24h"], np.asarray(con.dataobj, dtype=float))
            row[name] = val if inc else np.nan
            row[name + "_n_kept"] = nk
        rows.append(row)
    t = pd.DataFrame(rows)
    t.to_csv(out, index=False)
    print("wrote", out, len(t), "participants;", int(t["included"].sum()), "meet the 50% rule in both sessions")
    return t


if __name__ == "__main__":
    main(*sys.argv[1:4])
