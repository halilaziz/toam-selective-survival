"""Report only, not a gate (qc_records/SPM_STANDALONE.md, Amendment 1). The first warp check compared the compiled
SPM's continuous wrfc1 with the authors' wrfc1, which their next step had binarised in place (imcalc 'i1 > 0.2').
This binarises the reproduction the way imcalc reads an image (stored value x scale factor + intercept, in double
precision, then '> threshold') and counts the voxels that disagree with the binary reference.
usage: python report_binarised.py <reported.tsv> <out.tsv>   (columns: label, reference, reproduction, threshold)"""
import sys

import nibabel as nib
import numpy as np
import pandas as pd


def scaled(img):
    """Values as SPM's spm_read_vols computes them: double(stored) * slope + intercept."""
    raw = np.asarray(img.dataobj.get_unscaled(), dtype=np.float64)
    s, i = getattr(img.dataobj, "slope", 1.0), getattr(img.dataobj, "inter", 0.0)
    s = 1.0 if s is None or not np.isfinite(s) or s == 0 else float(s)
    i = 0.0 if i is None or not np.isfinite(i) else float(i)
    return raw * s + i


def disagreement(ref_path, rep_path, threshold):
    r, p = nib.load(ref_path), nib.load(rep_path)
    assert r.shape == p.shape and np.allclose(r.affine, p.affine, atol=1e-6), "grids differ"
    a, b = scaled(r) > 0.5, scaled(p) > threshold
    union, both = int((a | b).sum()), int((a & b).sum())
    n = int((a != b).sum())
    return {"n_ref": int(a.sum()), "n_rep": int(b.sum()), "n_disagree": n,
            "share_of_union": n / union if union else 0.0,
            "dice": 2 * both / (int(a.sum()) + int(b.sum())) if a.any() or b.any() else 1.0}


def main(reported, out):
    m = pd.read_csv(reported, sep="\t", dtype=str)
    rows = [{"label": x["label"], **disagreement(x["reference"], x["reproduction"], float(x["threshold"]))}
            for _, x in m.iterrows()]
    pd.DataFrame(rows).to_csv(out, sep="\t", index=False)
    for r in rows:
        print(r)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
