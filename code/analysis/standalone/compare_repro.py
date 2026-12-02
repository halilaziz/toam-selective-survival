"""Equivalence check of qc_records/SPM_STANDALONE.md: images re-made by the compiled SPM12 r7771 (MATLAB Runtime
R2018a) against the same images MATLAB R2026a + SPM12 r7771 already wrote. Criteria, fixed before any compiled-SPM
output existed; every one must hold for every pair:
  1. same grid: shape and affine (tolerance 1e-6);
  2. the same voxels are finite (SPM writes NaN outside the analysis mask);
  3. over voxels finite in both and non-zero in either: Pearson r >= 0.99999;
  4. max |difference| <= 1e-3 x the 99th percentile of |reference| over those voxels. For an image stored as integers
     with a scale factor, voxels may instead differ by at most one storage step, in at most 0.01% of those voxels.
A 4-D pair is compared over its first N frames (column "frames" of the manifest).
usage: python compare_repro.py <manifest.tsv> <out.tsv>
  manifest columns: label, reference, reproduction, frames (empty for 3-D). Exit code 0 if every pair passes."""
import os
import sys

import nibabel as nib
import numpy as np
import pandas as pd

R_MIN, REL_TOL, STEP_SHARE = 0.99999, 1e-3, 1e-4


def storage_step(img):
    """One storage step in image units for integer on-disk types (|scl_slope|, or 1 without scaling); None for floats.
    nibabel moves the on-disk scale factor of a loaded image into its data proxy (dataobj.slope)."""
    if not np.issubdtype(img.get_data_dtype(), np.integer):
        return None
    s = getattr(img.dataobj, "slope", None)
    if s is None:
        s = img.header.get_slope_inter()[0]
    return abs(float(s)) if s is not None and np.isfinite(s) and s != 0 else 1.0


def load(path, frames):
    img = nib.load(path)
    data = img.dataobj[..., :frames] if frames else img.dataobj
    return img, np.asarray(data, dtype=np.float64)


def compare(ref_path, rep_path, frames=None):
    row = {"passed": False, "reason": ""}
    if not os.path.exists(rep_path):
        row["reason"] = "no reproduction"
        return row
    ri, r = load(ref_path, frames)
    pi, p = load(rep_path, frames)
    row["grid_ok"] = bool(r.shape == p.shape and np.allclose(ri.affine, pi.affine, atol=1e-6))
    if not row["grid_ok"]:
        row["reason"] = f"grid differs: {r.shape} vs {p.shape}"
        return row
    fr, fp = np.isfinite(r), np.isfinite(p)
    row["n_finite_mismatch"] = int((fr != fp).sum())
    use = fr & fp & ((r != 0) | (p != 0))
    n = int(use.sum())
    row["n_compared"] = n
    if n < 2:
        row["reason"] = "fewer than 2 voxels to compare"
        return row
    a, b = r[use], p[use]
    d = np.abs(b - a)
    p99 = float(np.percentile(np.abs(a), 99))
    tol = REL_TOL * p99
    step = [s for s in (storage_step(ri), storage_step(pi)) if s is not None]
    row.update(p99_ref=p99, max_abs_diff=float(d.max()), median_abs_diff=float(np.median(d)),
               rel_max=float(d.max() / p99) if p99 > 0 else float("inf"),
               n_over_tol=int((d > tol).sum()), share_over_tol=float((d > tol).mean()),
               step=max(step) if step else np.nan)
    sa, sb = a.std(), b.std()
    row["r"] = float(np.corrcoef(a, b)[0, 1]) if sa > 0 and sb > 0 else (1.0 if np.array_equal(a, b) else 0.0)
    float_ok = d.max() <= tol
    step_ok = bool(step) and d.max() <= max(step) * (1 + 1e-6) and row["share_over_tol"] <= STEP_SHARE
    reasons = []
    if row["n_finite_mismatch"]:
        reasons.append("finite voxels differ")
    if row["r"] < R_MIN:
        reasons.append(f"r {row['r']:.7f} < {R_MIN}")
    if not (float_ok or step_ok):
        reasons.append(f"max |diff| {d.max():.3g} > {tol:.3g}" + (" and > one storage step or too many" if step else ""))
    row["passed"] = not reasons
    row["reason"] = "; ".join(reasons)
    return row


def main(manifest, out):
    m = pd.read_csv(manifest, sep="\t", dtype=str, keep_default_na=False)
    rows = []
    for _, x in m.iterrows():
        fr = str(x["frames"]).strip()
        res = compare(str(x["reference"]), str(x["reproduction"]), int(fr) if fr else None)
        rows.append({"label": x["label"], **res, "reference": x["reference"], "reproduction": x["reproduction"]})
        print(f"{x['label']}: {'pass' if res['passed'] else 'FAIL'} {res.get('reason', '')}", flush=True)
    t = pd.DataFrame(rows)
    t.to_csv(out, sep="\t", index=False)
    n_pass = int(t["passed"].sum())
    print(f"{n_pass}/{len(t)} pairs pass")
    return 0 if n_pass == len(t) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
