"""Check of the warped hippocampal-head mask (anat_roi/check_head_roi_mni.py) on a synthetic atlas: two ellipsoid
'hippocampi' on a 1.5-mm grid like SPM's TPM, checked on a 1.6-mm target grid. A head-like mask passes; displaced,
midline-crossing, one-sided or non-binary masks fail; the sphere counts agree with roi.sphere_mask."""
import ast
import importlib.util
import os

import nibabel as nib
import numpy as np
import pytest

from toam_analysis import roi

_P = os.path.join(os.path.dirname(__file__), "..", "anat_roi", "check_head_roi_mni.py")
_spec = importlib.util.spec_from_file_location("check_head_roi_mni", _P)
ck = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ck)

A_SHAPE = (121, 145, 121)
A_AFF = np.diag([-1.5, 1.5, 1.5, 1.0])
A_AFF[:3, 3] = (90, -126, -72)
T_SHAPE = (113, 136, 113)
T_AFF = np.diag([-1.6, 1.6, 1.6, 1.0])
T_AFF[:3, 3] = (90, -126, -72)
IDX = {"L": 48, "R": 47}


def _atlas():
    xyz = ck.xyz_of(A_AFF, np.indices(A_SHAPE).reshape(3, -1))
    data = np.zeros(xyz.shape[1], np.uint8)
    for h, cx in (("L", -28.0), ("R", 28.0)):
        inside = ((xyz[0] - cx) / 7) ** 2 + ((xyz[1] + 24) / 18) ** 2 + ((xyz[2] + 14) / 7) ** 2 <= 1
        data[inside] = IDX[h]
    return data.reshape(A_SHAPE)


@pytest.fixture(scope="module")
def refs():
    a = _atlas()
    return {h: ck.label_reference(a, A_AFF, IDX[h], T_SHAPE, T_AFF) for h in "LR"}


@pytest.fixture(scope="module")
def head(refs):
    return ck.pseudo_head(refs, T_SHAPE, T_AFF)


def test_xml_indices(tmp_path):
    x = tmp_path / "labels.xml"
    x.write_text("<atlas><data><label><index>47</index><name>Right Hippocampus</name></label>"
                 "<label><index>48</index><name> Left Hippocampus </name></label></data></atlas>")
    assert ck.atlas_indices(str(x)) == {"L": 48, "R": 47}
    with pytest.raises(KeyError):
        ck.atlas_indices(str(x), {"L": "Left Amygdala"})


def test_label_reference_geometry(refs):
    for h in "LR":
        lab, dil, (ylo, yhi) = refs[h]
        assert lab.any() and (dil | ~lab).all() and dil.sum() > lab.sum()   # dilation contains the label
        assert -42.5 < ylo < -36 and -12 < yhi < -5.5                         # ellipsoid spans y -42 to -6
        # every dilated-only voxel lies within 2 mm of a label voxel centre
        li = ck.xyz_of(T_AFF, np.argwhere(lab).T)
        extra = ck.xyz_of(T_AFF, np.argwhere(dil & ~lab).T)
        d = np.sqrt(((extra[:, :, None] - li[:, None, :]) ** 2).sum(0)).min(1)
        assert d.max() <= 2.0 + 1e-6
    assert (ck.xyz_of(T_AFF, np.argwhere(refs["L"][0]).T)[0] < 0).all()


def test_head_like_mask_passes(refs, head):
    r = ck.evaluate(head, T_AFF, refs, None, (T_SHAPE, T_AFF))
    assert r["passed"] and r["failed_gates"] == "" and r["attention"] == ""
    for h in "LR":
        assert r[f"{h}_inside_dil"] == 1.0 and r[f"{h}_inside_label"] == 1.0
        assert r[f"{h}_y_rel"] > 0.75
    assert r["L_cx"] < 0 < r["R_cx"]


@pytest.mark.parametrize("d_mm,axis,lateral,gate", [(-25, 1, False, "G5_anterior"),
                                                    (20, 0, True, "G4_anatomy"),
                                                    (20, 2, False, "G4_anatomy")])
def test_large_displacements_fail(refs, head, d_mm, axis, lateral, gate):
    m = ck.shift_mm(head, T_AFF, d_mm, axis, lateral=lateral)
    assert m.sum() == head.sum()                                              # moved, not clipped
    r = ck.evaluate(m, T_AFF, refs, None, (T_SHAPE, T_AFF))
    assert not r["passed"] and gate in r["failed_gates"]


def test_lateral_shift_moves_each_side_outward(head):
    m = ck.shift_mm(head, T_AFF, 9.6, 0, lateral=True)
    for sign in (-1, 1):
        x0 = ck.xyz_of(T_AFF, np.argwhere(head).T)[0]
        x1 = ck.xyz_of(T_AFF, np.argwhere(m).T)[0]
        assert np.mean(x1[sign * x1 > 0]) == pytest.approx(np.mean(x0[sign * x0 > 0]) + sign * 9.6, abs=1e-6)


def test_structural_failures(refs, head):
    k = np.rint(ck.ijk_of(T_AFF, np.array([[0.0], [-20.0], [-15.0]]))).astype(int)[:, 0]
    mid = head.copy()
    mid[k[0], k[1], k[2]] = 1
    r = ck.evaluate(mid, T_AFF, refs, None, (T_SHAPE, T_AFF))
    assert r["n_midline"] == 1 and r["failed_gates"] == "G3_midline"
    one = head.copy()
    xs = ck.xyz_of(T_AFF, np.vstack([np.arange(T_SHAPE[0]), np.zeros((2, T_SHAPE[0]))]))[0]
    one[xs > 0] = 0
    assert "G2_binary" in ck.evaluate(one, T_AFF, refs, None, (T_SHAPE, T_AFF))["failed_gates"]
    two = head.copy()
    two[tuple(np.argwhere(head)[0])] = 2
    assert ck.evaluate(two, T_AFF, refs, None, (T_SHAPE, T_AFF))["failed_gates"] == "G2_binary"
    assert not ck.evaluate(np.zeros(T_SHAPE, np.uint8), T_AFF, refs, None, None)["passed"]


def test_grid_gate_uses_shape_and_affine(refs, head):
    off = T_AFF.copy()
    off[0, 3] += 0.8
    assert ck.evaluate(head, T_AFF, refs, None, (T_SHAPE, off))["failed_gates"] == "G1_grid"
    assert ck.evaluate(head, T_AFF, refs, None, ((113, 136, 112), T_AFF))["failed_gates"] == "G1_grid"


def test_volume_gate_only_for_gross_ratios(refs, head):
    r0 = ck.evaluate(head, T_AFF, refs, None, None)
    nat = {h: r0[f"{h}_mm3"] / 1.3 for h in "LR"}
    assert ck.evaluate(head, T_AFF, refs, nat, None)["G6_volume"]
    nat["R"] = r0["R_mm3"] / 5.0
    r = ck.evaluate(head, T_AFF, refs, nat, None)
    assert r["failed_gates"] == "G6_volume" and r["R_vol_ratio"] == pytest.approx(5.0)


def test_sphere_counts_match_roi_sphere_mask(refs):
    img = nib.Nifti1Image(np.zeros(T_SHAPE, np.float32), T_AFF)
    ball = roi.sphere_mask(img, roi.RQ2_PEAKS[0]).astype(np.uint8)
    assert ck.sphere_count(T_SHAPE, T_AFF, roi.RQ2_PEAKS[0]) == int(ball.sum())
    r = ck.evaluate(ball, T_AFF, refs, None, None)
    assert r["peak1_n_mask"] == int(ball.sum()) and r["peak1_share_of_sphere"] == 1.0
    assert r["peak2_n_mask"] == 0


def test_selftest_cases_meet_expectations(refs):
    cases = ck.selftest_cases(refs, T_SHAPE, T_AFF)
    assert [c[2] for c in cases].count("pass") == 1
    for name, m, expect in cases:
        r = ck.evaluate(m, T_AFF, refs, None, (T_SHAPE, T_AFF))
        if expect != "report":
            assert r["passed"] == (expect == "pass"), (name, r["failed_gates"])


def test_peak_positions(refs, head):
    rows = ck.peak_positions(refs, T_SHAPE, T_AFF, head)
    assert [p["side"] for p in rows] == ["L", "R"]
    for p in rows:
        assert 0.0 <= p["share_in_label"] <= p["share_in_label_dil2mm"] <= 1.0
        assert p["n_sphere"] == ck.sphere_count(T_SHAPE, T_AFF, ast.literal_eval(p["peak"]))


def test_sample_plane_reads_world_coordinates():
    xyz = ck.xyz_of(T_AFF, np.indices(T_SHAPE).reshape(3, -1))
    img = xyz[1].reshape(T_SHAPE)                                             # value = y coordinate
    P, us, vs = ck.sample_plane(img, T_AFF, 1, -20.0, (-30, 30), (-30, 10), step=1.0)
    assert P.shape == (len(vs), len(us)) and np.nanmax(np.abs(P + 20.0)) <= 0.8 + 1e-9
    P, us, vs = ck.sample_plane(img, T_AFF, 0, 10.0, (-40, 0), (-20, 0), step=1.0)
    assert np.nanmax(np.abs(P - us[None, :])) <= 0.8 + 1e-9                  # sagittal: u is y


def test_plot_writes_png(tmp_path, monkeypatch, refs, head):
    monkeypatch.setenv("MPLCONFIGDIR", str(tmp_path / "mpl"))
    r = ck.evaluate(head, T_AFF, refs, None, None)
    png = tmp_path / "x.png"
    ck.plot_check(str(png), "synthetic", head, T_AFF, refs, (_atlas().astype(float), A_AFF), r)
    assert png.stat().st_size > 5_000


def _write_tree(root, head, bad):
    """A synthetic $TOAM tree with the files run() reads, for sub-good (head-like mask) and sub-bad (displaced)."""
    import json
    tpm = root / "tools" / "spm12" / "tpm"
    tpm.mkdir(parents=True)
    nib.save(nib.Nifti1Image(_atlas(), A_AFF), str(tpm / "labels_Neuromorphometrics.nii"))
    (tpm / "labels_Neuromorphometrics.xml").write_text(
        "<atlas><data><label><index>47</index><name>Right Hippocampus</name></label>"
        "<label><index>48</index><name>Left Hippocampus</name></label></data></atlas>")
    (root / "results" / "anat_roi").mkdir(parents=True)
    (root / "results" / "anat_roi" / "participants.txt").write_text("sub-good\nsub-bad\n")
    (root / "results" / "roi_inputs" / "hipp").mkdir(parents=True)
    n_aff = np.diag([1.0, 1.0, 1.0, 1.0])
    for sub, m in (("sub-good", head), ("sub-bad", bad)):
        out = root / "l1" / sub
        out.mkdir(parents=True)
        nib.save(nib.Nifti1Image(np.zeros(T_SHAPE, np.float32), T_AFF), str(out / "con_0001.nii"))
        (out / "contrasts.tsv").write_text("name\tfile\nH2r\tcon_0001.nii\n")
        (root / "results" / "roi_inputs" / "hipp" / f"spec_{sub}.json").write_text(
            json.dumps({"sub": sub, "arm": "hipp", "outdir": str(out)}))
        d = root / "derivatives" / "anat_roi" / sub
        d.mkdir(parents=True)
        nib.save(nib.Nifti1Image(m.astype(np.uint8), T_AFF), str(d / "bwHPhead_T1.nii"))
        w = m.astype(np.float32) * 1.02
        w[0, 0, 0] = -0.01                                                    # B-spline under/overshoot
        nib.save(nib.Nifti1Image(w, T_AFF), str(d / "wHPhead_T1.nii"))
        for h, k in (("lh", 1400), ("rh", 1500)):                             # native 1-mm masks
            nat = np.zeros((40, 40, 40), np.uint8)
            nat.reshape(-1)[:k] = 1
            nib.save(nib.Nifti1Image(nat, n_aff), str(d / f"{h}.HPhead_T1.nii"))
        a = root / "derivatives" / "spmMB" / sub / "preproc" / "ses-1" / "anat"
        a.mkdir(parents=True)
        nib.save(nib.Nifti1Image((_atlas() > 0).astype(np.float32), A_AFF), str(a / f"wrfc1{sub}_ses-1_T1w.nii"))


def test_run_end_to_end(tmp_path, monkeypatch, head):
    monkeypatch.setenv("MPLCONFIGDIR", str(tmp_path / "mpl"))
    import pandas as pd
    bad = ck.shift_mm(head, T_AFF, 20, 0, lateral=True)
    root = tmp_path / "toam"
    _write_tree(root, head, bad)
    out = tmp_path / "check"
    assert ck.run(str(root), str(out), ck.participants(str(root))) == 1    # one participant fails -> exit 1
    t = pd.read_csv(out / "mni_check.tsv", sep="\t")
    assert list(t["sub"]) == ["sub-good", "sub-bad"]
    g, b = t.iloc[0], t.iloc[1]
    assert bool(g["passed"]) and not bool(b["passed"]) and "G4_anatomy" in b["failed_gates"]
    assert g["L_native_mm3"] == 1400 and g["R_native_mm3"] == 1500
    assert g["L_vol_ratio"] == pytest.approx(g["L_mm3"] / 1400, rel=1e-3)
    assert g["w_min"] == pytest.approx(-0.01) and g["w_max"] == pytest.approx(1.02)
    assert g["contrast_header"].endswith("con_0001.nii")
    for s in ("sub-good", "sub-bad"):
        assert (out / "png" / f"{s}_mni_check.png").stat().st_size > 5_000
    assert ck.run(str(root), str(tmp_path / "check2"), ["sub-good"]) == 0   # all pass -> exit 0


def test_binary_gate_accepts_spm_uint8_storage(tmp_path, refs, head):
    """SPM's imcalc writes a 0/1 mask as uint8 0/255 with scale factor float32(1/255), so 1 reads back as
    1.0000000591; G2 accepts that (tolerance 1e-6) but still rejects a non-binary value (stored 128 = 0.502)."""
    def save_spm_u8(path, stored):
        nib.save(nib.Nifti1Image(np.asarray(stored, np.uint8), T_AFF), str(path))
        raw = bytearray(open(path, "rb").read())
        raw[112:120] = np.array([np.float32(1 / 255), 0.0], "<f4").tobytes()   # scl_slope, scl_inter
        open(path, "wb").write(raw)
        return np.asarray(nib.load(str(path)).dataobj)
    data = save_spm_u8(tmp_path / "bw.nii", head.astype(np.uint8) * 255)
    assert data.max() != 1.0 and abs(data.max() - 1.0) < 1e-6
    r = ck.evaluate(data, T_AFF, refs, None, (T_SHAPE, T_AFF))
    assert r["G2_binary"] and r["passed"]
    odd = head.astype(np.uint8) * 255
    odd[tuple(np.argwhere(head)[0])] = 128
    r = ck.evaluate(save_spm_u8(tmp_path / "odd.nii", odd), T_AFF, refs, None, (T_SHAPE, T_AFF))
    assert not r["G2_binary"] and "G2_binary" in r["failed_gates"]


def test_run_uses_the_first_level_mask_without_contrasts(tmp_path, monkeypatch, head):
    """A participant with no eligible contrast (empty contrasts.tsv) takes the G1 grid from the first level's mask.nii."""
    monkeypatch.setenv("MPLCONFIGDIR", str(tmp_path / "mpl"))
    import pandas as pd
    root = tmp_path / "toam"
    _write_tree(root, head, head)
    l1 = root / "l1" / "sub-bad"
    (l1 / "contrasts.tsv").write_text("name\tfile\n")                 # no eligible contrast
    (l1 / "con_0001.nii").unlink()
    nib.save(nib.Nifti1Image(np.zeros(T_SHAPE, np.uint8), T_AFF), str(l1 / "mask.nii"))
    assert ck.run(str(root), str(tmp_path / "out"), ["sub-bad"]) == 0
    t = pd.read_csv(tmp_path / "out" / "mni_check.tsv", sep="\t")
    assert t.iloc[0]["contrast_header"].endswith("mask.nii") and bool(t.iloc[0]["G1_grid"])
