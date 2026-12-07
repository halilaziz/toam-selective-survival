"""fmriprep_route/qc_overlays_fmriprep.py (qc_records/FMRIPREP_OVERLAY_QC.md) on synthetic images: only the first
20 volumes enter the mean, the cuts sample the right world coordinates, Dice is 1 for identical grey matter and drops
for shifted grey matter, the pre-flight stops on missing or empty inputs, and nothing is written outside TOAM."""
import hashlib
import importlib.util
import os

import nibabel as nib
import numpy as np
import pytest

_P = os.path.join(os.path.dirname(__file__), "..", "fmriprep_route", "qc_overlays_fmriprep.py")
_spec = importlib.util.spec_from_file_location("qc_overlays_fmriprep", _P)
q = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(q)

T_AFF = np.array([[2.0, 0, 0, -90], [0, 2.0, 0, -126], [0, 0, 2.0, -72], [0, 0, 0, 1]])
T_SHAPE = (91, 109, 91)
B_AFF = np.array([[3.0, 0, 0, -80], [0, 3.0, 0, -110], [0, 0, 3.0, -60], [0, 0, 0, 1]])
B_SHAPE = (54, 64, 50)
SUB = "sub-01"


def _world(shape, aff):
    ijk = np.indices(shape).reshape(3, -1)
    return (aff[:3, :3] @ ijk + aff[:3, 3:4]).reshape((3,) + shape)


def _shell(shift=0.0):
    x, y, z = _world(T_SHAPE, T_AFF)
    r = np.sqrt((x - shift) ** 2 + (y + 18) ** 2 + z ** 2)
    return np.exp(-(((r - 50) / 6) ** 2)).astype(np.float32)


def _save(path, data, aff):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    nib.save(nib.Nifti1Image(np.asarray(data, dtype=np.float32), aff), str(path))
    return str(path)


def _tree(root, gm_shift=0.0, nvol=25):
    toam = root / "TOAM"
    _save(toam / q.TEMPLATE_GM, _shell(), T_AFF)
    fp = toam / q.FMRIPREP / SUB
    _save(fp / "anat" / f"{SUB}_acq-mp2rage_{q.SPACE}_label-GM_probseg.nii.gz", _shell(gm_shift), T_AFF)
    x, y, _ = _world(B_SHAPE, B_AFF)
    base = (100 + 50 * np.cos(x / 20) * np.cos(y / 25)).astype(np.float32)
    vols = np.repeat(base[..., None], nvol, axis=3)
    vols[..., q.NVOL:] = 1e4                                  # volumes after the 20th must not enter the mean
    for _, ses, task in q.RUNS:
        _save(fp / ses / "func" / f"{SUB}_{ses}_task-{task}_{q.SPACE}_desc-preproc_bold.nii.gz", vols, B_AFF)
    return str(toam), base


def test_mean_reads_first_20_volumes(tmp_path):
    toam, base = _tree(tmp_path)
    f = q.find_inputs(toam, SUB)[0]["30min"][0]
    m, aff, k = q.mean_first(f)
    assert k == 20 and np.allclose(m, base, rtol=1e-6) and np.allclose(aff, B_AFF)


@pytest.mark.parametrize("mode,axis", [("x", 1), ("y", 0)])
def test_cut_samples_world_coordinates(mode, axis):
    world = _world(T_SHAPE, T_AFF)
    hs, vs, plane = q.cut(world[axis], T_AFF, mode, -27.0)    # value = horizontal world coordinate
    hh, vv = np.meshgrid(hs, vs)
    ok = np.isfinite(plane)
    assert ok.mean() > 0.9 and np.allclose(plane[ok], hh[ok], atol=1e-3)
    _, _, up = q.cut(world[2], T_AFF, mode, -27.0)            # value = z: rows increase upwards
    assert np.allclose(up[ok], vv[ok], atol=1e-3)
    _, _, depth = q.cut(world[0 if mode == "x" else 1], T_AFF, mode, -27.0)
    assert np.allclose(depth[ok], -27.0, atol=1e-3)


def test_full_run_identical_grey_matter(tmp_path):
    toam, _ = _tree(tmp_path)
    out = os.path.join(toam, "results", "qc_overlays_fmriprep")
    assert q.main([toam, out, "--check"]) == 0 and not os.path.exists(out)
    assert q.main([toam, out]) == 0
    png = os.path.join(out, f"{SUB}_qc_fmriprep.png")
    assert os.path.getsize(png) > 20000
    rows = [line.rstrip("\n").split("\t") for line in open(os.path.join(out, "qc_summary_fmriprep.tsv"))]
    assert rows[0][-1] == "gm_dice_participant_vs_template" and [r[1] for r in rows[1:]] == ["learning", "30min", "24h"]
    for r in rows[1:]:
        assert r[3] == "20" and float(r[5]) == pytest.approx(1.0) and 0 < float(r[4]) < 1
    inp = [line.rstrip("\n").split("\t") for line in open(os.path.join(out, "inputs.tsv"))][1:]
    tpl = [r for r in inp if r[0] == "template_gm"][0]
    assert tpl[5] == hashlib.sha256(open(tpl[3], "rb").read()).hexdigest()
    assert sum(r[0] == "bold_mni" for r in inp) == 3
    with pytest.raises(SystemExit):                          # never into a non-empty folder
        q.main([toam, out])


def test_shifted_grey_matter_lowers_dice(tmp_path):
    toam, _ = _tree(tmp_path, gm_shift=10.0)
    out = os.path.join(toam, "results", "qc_shifted")
    assert q.main([toam, out]) == 0
    rows = [line.split("\t") for line in open(os.path.join(out, "qc_summary_fmriprep.tsv"))][1:]
    assert all(float(r[5]) < 0.9 for r in rows)


def test_preflight_stops_on_missing_or_empty_inputs(tmp_path):
    toam, _ = _tree(tmp_path)
    out = os.path.join(toam, "results", "qc_x")
    os.remove(q.find_inputs(toam, SUB)[0]["24h"][0])
    assert q.main([toam, out, "--check"]) == 1 and q.main([toam, out]) == 1 and not os.path.exists(out)
    toam2, _ = _tree(tmp_path / "b")
    open(os.path.join(toam2, q.TEMPLATE_GM), "wb").close()  # 0-byte TemplateFlow stub
    probs = q.preflight(toam2, [SUB], os.path.join(toam2, q.TEMPLATE_GM))
    assert len(probs) == 1 and "template" in probs[0]


def test_never_writes_outside_toam(tmp_path):
    toam, _ = _tree(tmp_path)
    for bad in (str(tmp_path / "elsewhere"), os.path.join(toam, "results", "qc_overlays_v2")):
        with pytest.raises(SystemExit):
            q.main([toam, bad])
    assert not os.path.exists(tmp_path / "elsewhere")
