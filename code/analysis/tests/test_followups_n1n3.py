"""Unregistered follow-ups N1-N3 (tools/followups_n1n3.py) on synthetic data: the bracket identity, the zero-weight
case, the gates, the white-matter control mask and the group summary."""
import importlib.util
import json
import os

import nibabel as nib
import numpy as np
import pandas as pd
import pytest
from scipy import stats as sst

from toam_analysis import glm_spec

_P = os.path.join(os.path.dirname(__file__), "..", "tools", "followups_n1n3.py")
_spec = importlib.util.spec_from_file_location("followups_n1n3", _P)
fu = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fu)

CG = glm_spec.CG
SHAPE = (48, 32, 32)
AFF = np.diag([2.0, 2.0, 2.0, 1.0])
AFF[:3, 3] = (-48, -40, -32)
COUNTS = {  # participant: {test: {part: trials}}
    "sub-1": {"30min": {"SG": 12, "other": 3, "excl": 1}, "24h": {"SG": 8, "FO": 23, "excl": 3}},
    "sub-2": {"30min": {"SG": 31, "excl": 1}, "24h": {"SG": 28, "FO": 10}},          # no leaving items
    "sub-3": {"30min": {"SG": 7, "other": 8}, "24h": {"SG": 5, "FO": 8}},            # unweighted contrast eligible
    "sub-4": {"30min": {"SG": 3, "other": 10, "excl": 2}, "24h": {"SG": 3, "FO": 2, "excl": 2}},  # not in S14
}


def make_spec(sub, root, counts):
    sessions = [{"kind": "learning", "task": "forgetexp", "func_dir": os.path.join(root, sub, "ses-1", "func"),
                 "conditions": []}]
    for kind, task, ses, suffix in (("30min", "retrieval", "ses-1", ""), ("24h", "forgetexp", "ses-2", " 2")):
        conds = [{"base": f"{CG}_{p}", "name": f"{CG}_{p}{suffix}", "n": n} for p, n in counts[kind].items() if n]
        sessions.append({"kind": kind, "task": task, "func_dir": os.path.join(root, sub, ses, "func"),
                         "conditions": conds})
    spec = {"sub": sub, "arm": "hipp", "consolidation_modelled": False, "outdir": os.path.join(root, sub, "l1"),
            "sessions": sessions}
    spec["contrasts"] = glm_spec.contrasts(spec)
    return spec


def _ijk():
    return np.indices(SHAPE)


def analysis_mask():
    i, j, k = _ijk()
    return (i >= 2) & (i <= 45) & (j >= 2) & (j <= 29) & (k >= 2) & (k <= 29)


def fov(kind):
    k = _ijk()[2]
    return k <= 26 if kind == "30min" else k >= 3


def write_dataset(root, tamper=False):
    rng = np.random.default_rng(7)
    am = analysis_mask()
    specs = os.path.join(root, "specs")
    anat = os.path.join(root, "anat")
    wmd = os.path.join(root, "wm")
    for d in (specs, anat, wmd):
        os.makedirs(d, exist_ok=True)
    i, j, k = _ijk()
    head = (i >= 9) & (i <= 12) & (j >= 11) & (j <= 13) & (k >= 8) & (k <= 10)
    wm = (i >= 20) & (i <= 30) & (j >= 5) & (j <= 24) & (k >= 10) & (k <= 19)
    fov_rows, head_rows = [], []
    for sub, counts in COUNTS.items():
        sp = make_spec(sub, root, counts)
        os.makedirs(sp["outdir"])
        json.dump(sp, open(os.path.join(specs, f"spec_{sub}.json"), "w"))
        for S in sp["sessions"][1:]:
            os.makedirs(S["func_dir"], exist_ok=True)
            vol = np.where(fov(S["kind"]), 1000, 0).astype(np.int16)
            nib.save(nib.Nifti1Image(np.stack([vol, vol], -1), AFF),
                     os.path.join(S["func_dir"], f"wra{sub}_task-{S['task']}_run-1_bold.nii"))
        betas, n = {}, 0
        for s_idx, S in enumerate(sp["sessions"][1:], start=2):
            for c in S["conditions"]:
                n += 1
                data = rng.normal(0.5, 2.0, SHAPE).astype(np.float32)
                data[~am] = np.nan
                img = nib.Nifti1Image(data, AFF)
                img.header["descrip"] = f"spm_spm:beta ({n:04d}) - Sn({s_idx}) {c['name']}*bf(1)".encode()
                nib.save(img, os.path.join(sp["outdir"], f"beta_{n:04d}.nii"))
                betas[(s_idx, c["name"])] = data.astype(np.float64)
        nib.save(nib.Nifti1Image(am.astype(np.uint8), AFF), os.path.join(sp["outdir"], "mask.nii"))
        tsv = []
        for idx, c in enumerate(sp["contrasts"], start=1):
            if not c["eligible"]:
                continue
            con = sum(w["weight"] * betas[(w["session"], w["condition"])] for w in c["weights"])
            if tamper and sub == "sub-1" and c["name"] == "H2a":
                con = con + 0.01
            fn = f"con_{idx:04d}.nii"
            nib.save(nib.Nifti1Image(con.astype(np.float32), AFF), os.path.join(sp["outdir"], fn))
            tsv.append({"contrast": c["name"], "file": fn})
        pd.DataFrame(tsv).to_csv(os.path.join(sp["outdir"], "contrasts.tsv"), sep="\t", index=False)
        os.makedirs(os.path.join(anat, sub))
        nib.save(nib.Nifti1Image(head.astype(np.uint8), AFF), os.path.join(anat, sub, "bwHPhead_T1.nii"))
        nib.save(nib.Nifti1Image(wm.astype(np.uint8), AFF), os.path.join(wmd, fu.WM_NAME.format(sub=sub)))
        # registered values, computed as roi_fov.py and roi_anat.py do: from the stored contrast images
        both = fov("30min") & fov("24h")
        ref = nib.Nifti1Image(np.zeros(SHAPE, np.float32), AFF)
        fr, hr = {"sub": sub, "arm": "hipp"}, {"sub": sub, "arm": "hipp"}
        cons = {r["contrast"]: r["file"] for r in tsv}
        for name in fu.REGISTERED:
            if name not in cons:
                fr[name] = hr[name] = np.nan
                continue
            d = np.asarray(nib.load(os.path.join(sp["outdir"], cons[name])).dataobj, dtype=float)
            fr[name], _ = fu.fov_roi(fu.spheres(ref), d, both)
            hr[name] = fu.head_roi(head, fov("30min"), fov("24h"), d)
        fov_rows.append(fr)
        head_rows.append(hr)
    pd.DataFrame(fov_rows).to_csv(os.path.join(root, "fov.csv"), index=False)
    pd.DataFrame(head_rows).to_csv(os.path.join(root, "head.csv"), index=False)
    return specs, anat, wmd


def test_identity_holds_in_weight_space():
    rng = np.random.default_rng(1)
    for counts in COUNTS.values():
        sp = make_spec("sub-x", "/nonexistent", counts)
        reg = fu.registered_terms(sp)
        br = fu.bracket_terms(sp)
        if not (reg["H2a"]["eligible"] and br["ENT"]["eligible"] and br["LEAV"]["eligible"]):
            continue
        beta = {}
        val = lambda ws: sum(w * beta.setdefault((s, c), rng.normal()) for s, c, w in ws)  # noqa: E731
        d_exact = val(br["H2r_exact"]["weights"]) - val(reg["H2a"]["weights"])
        assert d_exact == pytest.approx(val(br["ENT"]["weights"]) - val(br["LEAV"]["weights"]), abs=1e-12)
        assert val(reg["H2r"]["weights"]) == pytest.approx(val(br["H2r_exact"]["weights"]), abs=1e-9)


def test_no_leaving_items_gives_an_exact_zero_bracket():
    br = fu.bracket_terms(make_spec("sub-2", "/nonexistent", COUNTS["sub-2"]))
    assert br["LEAV"]["eligible"]
    assert [w for _, _, w in br["LEAV"]["weights"]] == [0.0]
    assert not br["L30u"]["eligible"]


def test_unweighted_leaving_contrast_needs_four_trials_in_both_parts():
    assert not fu.bracket_terms(make_spec("a", "/x", COUNTS["sub-1"]))["L30u"]["eligible"]   # 3 leaving items
    assert fu.bracket_terms(make_spec("b", "/x", COUNTS["sub-3"]))["L30u"]["eligible"]       # 8 and 7
    br4 = fu.bracket_terms(make_spec("c", "/x", COUNTS["sub-4"]))
    assert not br4["LEAV"]["eligible"] and not br4["ENT"]["eligible"]                       # 3 SG items


def test_class_weights():
    cw = fu.class_weights(make_spec("a", "/x", COUNTS["sub-1"]))
    assert cw["w_FO"] == pytest.approx(23 / 31) and cw["v_L"] == pytest.approx(3 / 15) and cw["n_other24"] == 0


def test_inset_counts_the_array_border_as_outside():
    aff = np.eye(4)
    m = np.ones((20, 20, 20), bool)
    got = fu.inset(m, aff, 6.0)
    i = np.arange(20)
    ok = (i >= 5) & (i <= 14)
    assert np.array_equal(got, ok[:, None, None] & ok[None, :, None] & ok[None, None, :])


def test_extract_and_group_end_to_end(tmp_path):
    root = str(tmp_path)
    specs, anat, wmd = write_dataset(root)
    out = os.path.join(root, "followups")
    assert fu.cmd_extract(specs, anat, os.path.join(root, "fov.csv"), os.path.join(root, "head.csv"), wmd, out) == 0
    g = pd.read_csv(os.path.join(out, "gates.csv"))
    assert g["pass"].all() and set(g["gate"]) == {"G1", "G2", "G3", "G4"}
    b = pd.read_csv(os.path.join(out, "brackets_fov.csv")).set_index("sub")
    assert list(b.index[b["in_S14"]]) == ["sub-1", "sub-2", "sub-3"]
    assert b.loc["sub-2", "LEAV"] == 0.0
    s14 = b.loc[b["in_S14"]]
    assert np.allclose(s14["D"], s14["ENT"] - s14["LEAV"], atol=1e-9)
    assert np.isfinite(b.loc["sub-3", "L30u"]) and np.isnan(b.loc["sub-1", "L30u"])
    wm = pd.read_csv(os.path.join(out, "wm_values.csv")).set_index("sub")
    assert (wm["n_wm_mask"] == 11 * 20 * 10).all()
    assert np.isnan(wm.loc["sub-4", "H2a"]) and np.isfinite(wm.loc["sub-4", "H2r"])
    res = fu.cmd_group(os.path.join(root, "fov.csv"), os.path.join(root, "head.csv"), out,
                       os.path.join(out, "group.json"))
    assert res["fov"]["S14"] == ["sub-1", "sub-2", "sub-3"]
    assert res["fov"]["N1"]["LEAV_zero_weight"] == ["sub-2"]
    assert list(res["fov"]["N1"]["unweighted_L30u"]["values"]) == ["sub-3"]
    assert res["N3"]["H2r"]["white_matter"]["n"] == 4 and res["N3"]["H2b"]["white_matter"]["n"] == 3
    assert json.load(open(os.path.join(out, "group.json")))["label"].startswith("unregistered")


def test_a_contrast_image_that_does_not_match_the_betas_stops_everything(tmp_path):
    root = str(tmp_path)
    specs, anat, wmd = write_dataset(root, tamper=True)
    out = os.path.join(root, "followups")
    assert fu.cmd_extract(specs, anat, os.path.join(root, "fov.csv"), os.path.join(root, "head.csv"), wmd, out) == 1
    g = pd.read_csv(os.path.join(out, "gates.csv"))
    bad = g.loc[~g["pass"]]
    assert ((bad["gate"] == "G1") & (bad["what"] == "H2a") & (bad["sub"] == "sub-1")).any()
    assert not os.path.exists(os.path.join(out, "brackets_fov.csv"))


def test_white_matter_mask_rules(tmp_path):
    root = str(tmp_path)
    specs, _, _ = write_dataset(root)
    i, j, k = _ijk()
    tpm = np.zeros(SHAPE + (6,), np.float32)
    tpm[..., 0] = (i <= 3)                       # grey matter at x <= -42
    tpm[..., 1] = (i > 3)                        # white matter elsewhere
    tpath = os.path.join(root, "TPM.nii")
    nib.save(nib.Nifti1Image(tpm, AFF), tpath)
    out = os.path.join(root, "wmmasks")
    t = fu.cmd_wmmask(specs, tpath, out)
    x = AFF[0, 0] * i + AFF[0, 3]
    expected = ((i >= 6) & (np.abs(x) >= 20)            # >= 6 mm from grey matter, |x| >= 20 mm
                & (i >= 2) & (i <= 45) & (j >= 2) & (j <= 29)  # >= 6 mm inside the grid border
                & (k >= 5) & (k <= 24)                        # >= 6 mm inside both fields of view (3..26)
                & analysis_mask())
    for sub in COUNTS:
        got = np.asarray(nib.load(os.path.join(out, fu.WM_NAME.format(sub=sub))).dataobj) > 0
        assert np.array_equal(got, expected)
    assert (t["n_voxels"] == int(expected.sum())).all()
    sums = open(os.path.join(out, "SHA256SUMS")).read().split()
    assert sums[0] == fu.sha256(os.path.join(out, sums[1]))
    with pytest.raises(AssertionError):
        fu.cmd_wmmask(specs, tpath, out)             # masks are written once


def test_describe_matches_a_one_sample_t_test():
    x = np.array([1.0, 2.5, -0.5, 3.0, 1.2, 0.4])
    d = fu.describe(x)
    r = sst.ttest_1samp(x, 0.0)
    ci = r.confidence_interval(0.95)
    assert d["p_two_sided"] == pytest.approx(r.pvalue)
    assert (d["ci_low"], d["ci_high"]) == pytest.approx((ci.low, ci.high))
    assert d["dz"] == pytest.approx(x.mean() / x.std(ddof=1))
    assert d["dz_ci_low"] < d["dz"] < d["dz_ci_high"]


def test_readings_follow_the_plan():
    pos = {"mean": 1.0, "ci_low": 0.2, "ci_high": 1.8}
    null = {"mean": 0.1, "ci_low": -0.5, "ci_high": 0.7}
    assert fu.reading_n2(pos).startswith("composition detectable, positive")
    assert fu.reading_n2(null).startswith("composition not detectable")
    assert fu.reading_n1(null, pos, pos) == "composition present but cancelling"
    assert fu.reading_n1(null, null, null) == "neither bracket detectable"
    assert fu.reading_n3(pos, 1.3).startswith("(a)")
    assert fu.reading_n3({"mean": -1.0, "ci_low": -1.8, "ci_high": -0.2}, 1.3).startswith("(c)")
    assert fu.reading_n3(null, 1.3).startswith("(b)") and "0.54" in fu.reading_n3(null, 1.3)
