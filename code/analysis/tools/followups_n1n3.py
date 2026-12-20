#!/usr/bin/env python3
"""Unregistered follow-ups N1-N3 (qc_records/FOLLOWUPS_N1_N3_PLAN.md). Not part of OSF 58q3c.

N2: D = H2r - H2a in the same participants (S14). N1: the brackets of the identity
    H2r - H2a = (cg24_all - cg24_SG) - (cg30_all - cg30_SG) = ENT - LEAV,
    built from the registered first-level betas with the registered all-items weights (glm_spec), plus the unweighted
    leaving contrast cg30_other - cg30_SG where both parts have >= 4 trials (description only).
N3: the registered H2r, H2a and H2b contrast images averaged over a white-matter control ROI.
Registered first-level files are only read; new contrasts are computed here from the betas, never written to SPM.mat.

usage:
  followups_n1n3.py wmmask  <specs dir> <TPM.nii> <out dir>
  followups_n1n3.py extract <specs dir> <anat_roi dir> <fov csv> <head csv> <wm dir> <out dir>
  followups_n1n3.py group   <fov csv> <head csv> <followups dir> <out json>
"""
from __future__ import annotations

import glob
import hashlib
import json
import os
import platform
import re
import sys

import nibabel as nib
import numpy as np
import pandas as pd
from nibabel.affines import voxel_sizes
from nibabel.processing import resample_from_to
from scipy import ndimage
from scipy import stats as sst

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
from toam_analysis import glm_spec, h2h3, roi, stats  # noqa: E402
import roi_anat  # noqa: E402  (functions only; its main() is guarded)

# white-matter control ROI (plan, "ROIs")
WM_MIN, GM_EDGE, GM_DIST_MM, X_MIN_MM, FOV_INSET_MM, MIN_WM_VOXELS = 0.9, 0.5, 6.0, 20.0, 6.0, 1000
# gates (plan, "Gates")
TOL_CON, TOL_ROI, TOL_ID = 1e-4, 1e-5, 1e-8
REGISTERED = ("H2r", "H2a", "H2b")
CG = glm_spec.CG
WM_NAME = "{sub}_wmctrl.nii.gz"


# ---------------------------------------------------------------- weights
def _wlist(d: dict) -> list:
    """{(session, condition): weight} -> sorted [(session, condition, weight)], zero weights kept."""
    return [(s, c, float(w)) for (s, c), w in sorted(d.items())]


def bracket_terms(spec: dict) -> dict:
    """ENT, LEAV, the unweighted leaving contrast L30u and H2r with unrounded weights (for gate G3), with the
    registered >= 4 trials rule.
    Returns {name: {"eligible": bool, "weights": [(session, condition, weight)], "counts": {...}}}."""
    a24, a30 = glm_spec._all_items(spec, "24h", CG, "guess"), glm_spec._all_items(spec, "30min", CG, "guess")
    sg24, sg30 = glm_spec._single(spec, "24h", f"{CG}_SG"), glm_spec._single(spec, "30min", f"{CG}_SG")
    l30 = glm_spec._single(spec, "30min", f"{CG}_other")
    out = {}
    for name, terms, needed in (
            ("H2r_exact", [(+1, a24), (-1, a30)], {"cg24_all": a24[1], "cg30_all": a30[1]}),
            ("ENT", [(+1, a24), (-1, sg24)], {"cg24_all": a24[1], "cg24_SG": sg24[1]}),
            ("LEAV", [(+1, a30), (-1, sg30)], {"cg30_all": a30[1], "cg30_SG": sg30[1]}),
            ("L30u", [(+1, l30), (-1, sg30)], {"cg30_other": l30[1], "cg30_SG": sg30[1]})):
        ok = all(n >= glm_spec.MIN_TRIALS for n in needed.values())
        out[name] = {"eligible": ok, "weights": _wlist(glm_spec._combine(*terms)) if ok else [], "counts": needed}
    return out


def registered_terms(spec: dict) -> dict:
    """The registered H2r, H2a, H2b weights exactly as stored in the spec (the weights SPM used)."""
    return {c["name"]: {"eligible": bool(c["eligible"]),
                        "weights": [(w["session"], w["condition"], float(w["weight"])) for w in c["weights"]]}
            for c in spec["contrasts"] if c["name"] in REGISTERED}


def class_weights(spec: dict) -> dict:
    """w_FO = n_FO24 / n_cg24_all and v_L = n_L30 / n_cg30_all (registered all-items counts)."""
    c24, c30 = glm_spec._counts(spec, "24h"), glm_spec._counts(spec, "30min")
    n24 = sum(c24.get(f"{CG}_{p}", 0) for p in glm_spec.INCLUDED["guess"])
    n30 = sum(c30.get(f"{CG}_{p}", 0) for p in glm_spec.INCLUDED["guess"])
    return {"w_FO": c24.get(f"{CG}_FO", 0) / n24 if n24 else np.nan,
            "v_L": c30.get(f"{CG}_other", 0) / n30 if n30 else np.nan,
            "n_other24": c24.get(f"{CG}_other", 0), "n_L30": c30.get(f"{CG}_other", 0),
            "n_SG30": c30.get(f"{CG}_SG", 0), "n_SG24": c24.get(f"{CG}_SG", 0), "n_FO24": c24.get(f"{CG}_FO", 0)}


# ---------------------------------------------------------------- images
def beta_labels(outdir: str) -> dict:
    """{'Sn(k) <condition>*bf(1)': beta path} from the beta headers (descrip field written by spm_spm)."""
    out = {}
    for f in sorted(glob.glob(os.path.join(outdir, "beta_*.nii"))):
        d = nib.load(f).header["descrip"].tobytes().decode(errors="replace").strip("\x00").strip()
        lab = re.sub(r"^spm_spm:beta \(\d+\) - ", "", d)
        assert lab not in out, (outdir, "duplicate beta label", lab)
        out[lab] = f
    return out


class Betas:
    """Loads each needed beta once (float32) and builds sum_k w_k * beta_k in float64."""

    def __init__(self, outdir: str):
        self.labels = beta_labels(outdir)
        self.cache = {}
        self.img = None

    def get(self, session: int, condition: str) -> np.ndarray:
        key = f"Sn({session}) {condition}*bf(1)"
        assert key in self.labels, ("no beta labelled", key)
        if key not in self.cache:
            b = nib.load(self.labels[key])
            self.img = b if self.img is None else self.img
            self.cache[key] = np.asarray(b.dataobj, dtype=np.float32)
        return self.cache[key]

    def build(self, weights: list) -> np.ndarray:
        assert weights, "empty weight list"
        acc = None
        for s, c, w in weights:
            d = self.get(s, c).astype(np.float64)
            acc = w * d if acc is None else acc + w * d
        return acc


def fov_masks(spec: dict):
    """(reference image, 30-min field of view, 24-h field of view) as in roi_fov.py / roi_anat.py."""
    fov, ref = {}, None
    for S in spec["sessions"]:
        if S["kind"] not in ("30min", "24h"):
            continue
        w = sorted(glob.glob(os.path.join(S["func_dir"], f"wra*task-{S['task']}_*bold.nii")))
        assert len(w) == 1, (spec["sub"], S["kind"], w)
        img, fov[S["kind"]] = roi_anat.fov_volume1(w[0])
        ref = img if ref is None else ref
        assert roi_anat.same_grid(ref, img), (spec["sub"], "run grids differ")
    return ref, fov["30min"], fov["24h"]


def world_x(img) -> np.ndarray:
    a = img.affine
    i, j, k = (np.arange(n).reshape(s) for n, s in zip(img.shape[:3], ((-1, 1, 1), (1, -1, 1), (1, 1, -1))))
    return a[0, 0] * i + a[0, 1] * j + a[0, 2] * k + a[0, 3]


def template_wm(tpm_path: str, ref) -> np.ndarray:
    """Plan, white-matter ROI steps 1-4 on the grid of ref: template WM >= 0.9, >= 6 mm from template GM >= 0.5,
    |x| >= 20 mm."""
    tpm = nib.load(tpm_path)
    grid = (ref.shape[:3], ref.affine)

    def tissue(k):
        vol = nib.Nifti1Image(np.asarray(tpm.dataobj[..., k], dtype=np.float32), tpm.affine)
        return np.asarray(resample_from_to(vol, grid, order=1).dataobj, dtype=float)

    gm, wm = tissue(0), tissue(1)
    assert (gm >= GM_EDGE).any(), "no template grey matter on this grid"
    dist = ndimage.distance_transform_edt(gm < GM_EDGE, sampling=voxel_sizes(ref.affine))
    return (wm >= WM_MIN) & (dist >= GM_DIST_MM) & (np.abs(world_x(ref)) >= X_MIN_MM)


def inset(mask: np.ndarray, affine, mm: float = FOV_INSET_MM) -> np.ndarray:
    """Voxels at least `mm` inside `mask`; the array border counts as outside."""
    p = np.pad(mask, 1, constant_values=False)
    d = ndimage.distance_transform_edt(p, sampling=voxel_sizes(affine))[1:-1, 1:-1, 1:-1]
    return d >= mm


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------- ROI values
def spheres(img) -> list:
    return [roi.sphere_mask(img, centre) for centre in roi.RQ2_PEAKS]


def fov_roi(sms: list, data: np.ndarray, both: np.ndarray):
    """roi_fov.py: spheres at the published peaks, voxels inside both fields of view and finite, spheres averaged;
    missing if a sphere keeps no voxel. Returns (value, min coverage)."""
    means, covs = [], []
    for sm in sms:
        keep = sm & both & np.isfinite(data)
        covs.append(float(keep.sum() / sm.sum()))
        means.append(float(data[keep].mean()) if keep.any() else np.nan)
    return (float(np.mean(means)) if all(np.isfinite(means)) else np.nan), min(covs)


def head_roi(mask, fov30, fov24, data):
    """roi_anat.py: mean over head-mask voxels inside both fields of view; missing unless the 50% rule holds."""
    _, _, inc = roi_anat.coverage(mask, fov30, fov24)
    val, _ = roi_anat.masked_mean(mask, fov30, fov24, data)
    return val if inc else np.nan


def wm_roi(mask, data):
    keep = mask & np.isfinite(data)
    n = int(keep.sum())
    return (float(data[keep].mean()) if n >= MIN_WM_VOXELS else np.nan), n


# ---------------------------------------------------------------- subcommands
def cmd_wmmask(specs: str, tpm: str, out: str) -> pd.DataFrame:
    os.makedirs(out, exist_ok=True)
    rows, base, ref0 = [], None, None
    for f in sorted(glob.glob(os.path.join(specs, "spec_sub-*.json"))):
        sp = json.load(open(f))
        assert sp["arm"] == "hipp", "RQ2 only"
        ref, fov30, fov24 = fov_masks(sp)
        if base is None:
            base, ref0 = template_wm(tpm, ref), ref
        assert roi_anat.same_grid(ref0, ref), (sp["sub"], "grid differs from the first participant")
        amask = nib.load(os.path.join(sp["outdir"], "mask.nii"))
        assert roi_anat.same_grid(amask, ref), (sp["sub"], "mask.nii grid")
        m = base & inset(fov30 & fov24, ref.affine) & (np.asarray(amask.dataobj) > 0)
        path = os.path.join(out, WM_NAME.format(sub=sp["sub"]))
        assert not os.path.exists(path), ("masks are written once", path)
        nib.save(nib.Nifti1Image(m.astype(np.uint8), ref.affine), path)
        x = world_x(ref)
        rows.append({"sub": sp["sub"], "n_voxels": int(m.sum()), "n_left": int((m & (x < 0)).sum()),
                     "n_right": int((m & (x > 0)).sum()), "file": os.path.basename(path), "sha256": sha256(path)})
    t = pd.DataFrame(rows)
    t.to_csv(os.path.join(out, "counts.csv"), index=False)
    with open(os.path.join(out, "SHA256SUMS"), "w") as fh:
        fh.writelines(f"{r.sha256}  {r.file}\n" for r in t.itertuples())
    print("wrote", len(t), "masks; voxels min", t["n_voxels"].min(), "median", int(t["n_voxels"].median()),
          "max", t["n_voxels"].max())
    return t


def cmd_extract(specs: str, anat_dir: str, fov_csv: str, head_csv: str, wm_dir: str, out: str) -> int:
    os.makedirs(out, exist_ok=True)
    reg = {"fov": pd.read_csv(fov_csv).set_index("sub"), "head": pd.read_csv(head_csv).set_index("sub")}
    gates, rows, wm_rows = [], {"fov": [], "head": []}, []

    def gate(sub, g, what, value, limit, ok):
        gates.append({"sub": sub, "gate": g, "what": what, "value": value, "limit": limit, "pass": bool(ok)})

    for f in sorted(glob.glob(os.path.join(specs, "spec_sub-*.json"))):
        sp = json.load(open(f))
        assert sp["arm"] == "hipp", "RQ2 only"
        sub = sp["sub"]
        ref, fov30, fov24 = fov_masks(sp)
        both = fov30 & fov24
        hm = nib.load(os.path.join(anat_dir, sub, roi_anat.MASK_NAME))
        assert roi_anat.same_grid(hm, ref), (sub, "head mask grid")
        head = np.asarray(hm.dataobj, dtype=float) > 0.5
        wmimg = nib.load(os.path.join(wm_dir, WM_NAME.format(sub=sub)))
        assert roi_anat.same_grid(wmimg, ref), (sub, "white-matter mask grid")
        wm = np.asarray(wmimg.dataobj) > 0
        gate(sub, "G4", "white-matter mask voxels", int(wm.sum()), MIN_WM_VOXELS, int(wm.sum()) >= MIN_WM_VOXELS)
        sms = spheres(ref)
        tsv = os.path.join(sp["outdir"], "contrasts.tsv")
        cons = dict(pd.read_csv(tsv, sep="\t").itertuples(index=False))
        B = Betas(sp["outdir"])
        cw = class_weights(sp)
        vals = {"fov": {}, "head": {}}
        # registered contrasts: G1 (rebuilt = stored contrast image), ROI values from the rebuilt image, N3 from con
        wmv = {"sub": sub, "n_wm_mask": int(wm.sum())}
        for name, t in registered_terms(sp).items():
            if not t["eligible"]:
                for k in vals:
                    vals[k][name] = np.nan
                wmv[name] = np.nan
                continue
            built = B.build(t["weights"])
            con_img = nib.load(os.path.join(sp["outdir"], cons[name]))
            assert roi_anat.same_grid(con_img, ref), (sub, name, "contrast grid")
            con = np.asarray(con_img.dataobj, dtype=float)
            same = bool(np.array_equal(np.isfinite(built), np.isfinite(con)))
            fin = np.isfinite(con)
            dmax = float(np.max(np.abs(built[fin] - con[fin]))) if fin.any() else np.nan
            lim = TOL_CON * max(1.0, float(np.max(np.abs(con[fin]))))
            gate(sub, "G1", name, dmax, lim, same and np.isfinite(dmax) and dmax <= lim)
            vals["fov"][name], _ = fov_roi(sms, built, both)
            vals["head"][name] = head_roi(head, fov30, fov24, built)
            wmv[name], wmv[f"n_wm_{name}"] = wm_roi(wm, con)
            gate(sub, "G4", f"white-matter voxels kept ({name})", wmv[f"n_wm_{name}"], MIN_WM_VOXELS,
                 wmv[f"n_wm_{name}"] >= MIN_WM_VOXELS)
        wm_rows.append(wmv)
        # brackets
        for name, t in bracket_terms(sp).items():
            if not t["eligible"]:
                for k in vals:
                    vals[k][name] = np.nan
                continue
            img = B.build(t["weights"])
            vals["fov"][name], _ = fov_roi(sms, img, both)
            vals["head"][name] = head_roi(head, fov30, fov24, img)
        for k in ("fov", "head"):
            v = vals[k]
            in_s14 = bool(np.isfinite(v["ENT"]) and np.isfinite(v["LEAV"]))
            D = v["H2r"] - v["H2a"]
            Dx = v.pop("H2r_exact") - v["H2a"]
            row = {"sub": sub, "in_S14": in_s14, **cw, **v, "D": D}
            rows[k].append(row)
            # G2: rebuilt ROI values equal the registered CSV values
            for name in REGISTERED:
                r = reg[k].loc[sub, name] if sub in reg[k].index else np.nan
                if np.isfinite(v[name]) or np.isfinite(r):
                    diff = abs(v[name] - r)
                    gate(sub, "G2", f"{k} {name}", diff, TOL_ROI, np.isfinite(diff) and diff <= TOL_ROI)
            if sub in reg[k].index and all(np.isfinite(reg[k].loc[sub, n]) for n in REGISTERED) and in_s14:
                leav_csv = cw["w_FO"] * reg[k].loc[sub, "H2b"] - (reg[k].loc[sub, "H2r"] - reg[k].loc[sub, "H2a"])
                diff = abs(v["LEAV"] - leav_csv)
                gate(sub, "G2", f"{k} LEAV vs CSV", diff, TOL_ROI, diff <= TOL_ROI)
            if in_s14:
                diff = abs(Dx - (v["ENT"] - v["LEAV"]))
                gate(sub, "G3", f"{k} D = ENT - LEAV", diff, TOL_ID, diff <= TOL_ID)
        print(sub, "done", flush=True)
    g = pd.DataFrame(gates)
    g.to_csv(os.path.join(out, "gates.csv"), index=False)
    failed = g.loc[~g["pass"]]
    if len(failed):
        print("GATE FAILURE: nothing written but gates.csv\n" + failed.to_string(index=False))
        return 1
    pd.DataFrame(rows["fov"]).to_csv(os.path.join(out, "brackets_fov.csv"), index=False)
    pd.DataFrame(rows["head"]).to_csv(os.path.join(out, "brackets_head.csv"), index=False)
    pd.DataFrame(wm_rows).to_csv(os.path.join(out, "wm_values.csv"), index=False)
    print("all", len(g), "gate checks passed; wrote brackets_fov.csv, brackets_head.csv, wm_values.csv")
    return 0


# ---------------------------------------------------------------- group statistics (Mac)
def describe(x) -> dict:
    """n, mean, SD, 95% t-interval, d_z with noncentral-t CI, two-sided p."""
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    n = len(x)
    out = {"n": n, "mean": float(np.mean(x)) if n else np.nan}
    if n < 2:
        return out
    m, sd = float(np.mean(x)), float(np.std(x, ddof=1))
    se, df = sd / np.sqrt(n), n - 1
    t = m / se
    q = sst.t.ppf(0.975, df)
    lo, hi = stats.dz_ci(t, n)
    out.update({"sd": sd, "ci_low": m - q * se, "ci_high": m + q * se, "t": float(t), "df": df,
                "p_two_sided": float(2 * sst.t.sf(abs(t), df)), "dz": m / sd, "dz_ci_low": lo, "dz_ci_high": hi})
    return out


def excludes_zero(d: dict) -> bool:
    return bool(d.get("ci_low", np.nan) > 0 or d.get("ci_high", np.nan) < 0)


def reading_n2(d: dict) -> str:
    if excludes_zero(d):
        return "composition detectable, " + ("positive" if d["mean"] > 0 else "negative")
    return "composition not detectable; compatible range [%.3f, %.3f]" % (d["ci_low"], d["ci_high"])


def reading_n1(D: dict, ent: dict, leav: dict) -> str:
    if not excludes_zero(D) and excludes_zero(ent) and excludes_zero(leav) and np.sign(ent["mean"]) == np.sign(
            leav["mean"]):
        return "composition present but cancelling"
    if not excludes_zero(ent) and not excludes_zero(leav):
        return "neither bracket detectable"
    return "other pattern (see values)"


def reading_n3(wm: dict, hipp_mean: float) -> str:
    if excludes_zero(wm):
        return "(a) not specific to grey matter" if np.sign(wm["mean"]) == np.sign(hipp_mean) else \
            "(c) opposite sign, reported without adjustment"
    return "(b) no additive non-neural component detected; upper bound %.3f = %.2f of the hippocampal mean" % (
        wm["ci_high"] if hipp_mean > 0 else wm["ci_low"],
        (wm["ci_high"] if hipp_mean > 0 else wm["ci_low"]) / hipp_mean)


def cmd_group(fov_csv: str, head_csv: str, fdir: str, out_json: str) -> dict:
    reg = {"fov": pd.read_csv(fov_csv).set_index("sub"), "head": pd.read_csv(head_csv).set_index("sub")}
    res = {"label": "unregistered follow-up (qc_records/FOLLOWUPS_N1_N3_PLAN.md); not part of OSF 58q3c",
           "inputs": {os.path.basename(p): sha256(p) for p in (fov_csv, head_csv, *sorted(glob.glob(os.path.join(fdir, "*.csv"))))},
           "code_sha256": sha256(os.path.abspath(__file__)),
           "software": {"python": platform.python_version(), "numpy": np.__version__, "pandas": pd.__version__,
                        "nibabel": nib.__version__}}
    for k in ("fov", "head"):
        b = pd.read_csv(os.path.join(fdir, f"brackets_{k}.csv")).set_index("sub")
        r = reg[k]
        s14 = sorted(b.index[b["in_S14"]])
        h2a_ok = sorted(r.index[np.isfinite(r["H2a"])])
        assert s14 == h2a_ok, (k, "S14 is not the H2a-eligible set", s14, h2a_ok)
        assert np.isfinite(r.loc[s14, "H2r"]).all(), (k, "H2r missing in S14")
        H2r, H2a = r.loc[s14, "H2r"].to_numpy(float), r.loc[s14, "H2a"].to_numpy(float)
        D = H2r - H2a
        ent, leav = b.loc[s14, "ENT"].to_numpy(float), b.loc[s14, "LEAV"].to_numpy(float)
        assert np.allclose(D, ent - leav, atol=2 * TOL_ROI), (k, "identity with the registered values")
        dD, dE, dL, dR = describe(D), describe(ent), describe(leav), describe(H2r)
        share = h2h3.composition_share(H2a, H2r)
        u = b.loc[b["L30u"].notna(), "L30u"]
        res[k] = {
            "S14": s14,
            "N2": {"H2r": dR, "H2a": describe(H2a), "D": dD,
                   "D_over_mean_H2r": {"mean": dD["mean"] / dR["mean"], "ci_low": dD["ci_low"] / dR["mean"],
                                       "ci_high": dD["ci_high"] / dR["mean"]},
                   "composition_share_S14": {"estimate": share[0], "ci_low": share[1], "ci_high": share[2]},
                   "reading": reading_n2(dD)},
            "N1": {"ENT": dE, "LEAV": dL, "reading": reading_n1(dD, dE, dL),
                   "LEAV_zero_weight": sorted(b.index[b["in_S14"] & (b["n_L30"] == 0)]),
                   "unweighted_L30u": {"values": {s: float(v) for s, v in u.items()}, "mean": float(u.mean())
                                       if len(u) else np.nan, "note": "description only, no test (plan)"}},
        }
    wm = pd.read_csv(os.path.join(fdir, "wm_values.csv")).set_index("sub")
    n3 = {"n_wm_mask_voxels": {"min": int(wm["n_wm_mask"].min()), "median": float(wm["n_wm_mask"].median()),
                               "max": int(wm["n_wm_mask"].max())}}
    for name in REGISTERED:
        subs = sorted(wm.index[np.isfinite(wm[name])])
        w = wm.loc[subs, name].to_numpy(float)
        h = reg["fov"].loc[subs, name].to_numpy(float)
        assert np.isfinite(h).all(), (name, "hippocampal value missing where the white-matter value exists")
        dw, dh = describe(w), describe(h)
        n3[name] = {"white_matter": dw, "hippocampus_same_participants": dh,
                    "hippocampus_minus_wm_descriptive": describe(h - w),
                    "wm_over_hipp_mean": {"mean": dw["mean"] / dh["mean"], "ci_low": dw["ci_low"] / dh["mean"],
                                          "ci_high": dw["ci_high"] / dh["mean"]},
                    "reading": reading_n3(dw, dh["mean"])}
    res["N3"] = n3
    with open(out_json, "w") as fh:
        json.dump(res, fh, indent=1, default=float)
    print("wrote", out_json)
    return res


if __name__ == "__main__":
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "wmmask":
        cmd_wmmask(*args)
    elif cmd == "extract":
        sys.exit(cmd_extract(*args))
    elif cmd == "group":
        cmd_group(*args)
    else:
        sys.exit(__doc__)
