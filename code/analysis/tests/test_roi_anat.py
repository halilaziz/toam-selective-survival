"""Secondary RQ2 ROI (tools/roi_anat.py) on synthetic images: the registered 50% rule uses the slab's field of view in
each session, not finiteness of the contrast image, and the value averages only voxels inside both fields of view."""
import importlib.util
import json
import os

import nibabel as nib
import numpy as np
import pandas as pd
import pytest

_P = os.path.join(os.path.dirname(__file__), "..", "tools", "roi_anat.py")
_spec = importlib.util.spec_from_file_location("roi_anat", _P)
ra = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ra)

SHAPE = (10, 10, 10)
AFF = np.diag([-0.8, 0.8, 0.8, 1.0])
AFF[:3, 3] = (90, -126, -72)


def _mask(n):
    m = np.zeros(SHAPE, bool)
    m.reshape(-1)[:n] = True
    return m


def test_coverage_rule_is_per_session_and_inclusive():
    mask = _mask(100)
    f30, f24 = np.zeros(SHAPE, bool), np.zeros(SHAPE, bool)
    f30.reshape(-1)[:60] = True
    f24.reshape(-1)[:40] = True
    c30, c24, inc = ra.coverage(mask, f30, f24)
    assert (c30, c24, inc) == (pytest.approx(0.6), pytest.approx(0.4), False)
    f24.reshape(-1)[:50] = True                      # exactly 50% counts as included
    assert ra.coverage(mask, f30, f24)[2] is True
    assert ra.coverage(np.zeros(SHAPE, bool), f30, f24) == (0.0, 0.0, False)


def test_mean_uses_only_voxels_in_both_fields_of_view():
    mask = _mask(100)
    f30, f24 = np.zeros(SHAPE, bool), np.zeros(SHAPE, bool)
    f30.reshape(-1)[:80] = True
    f24.reshape(-1)[20:100] = True                   # overlap = voxels 20..79
    data = np.zeros(SHAPE)
    data.reshape(-1)[:100] = np.arange(100)
    data.reshape(-1)[25] = np.nan                    # non-finite voxels are skipped
    val, n = ra.masked_mean(mask, f30, f24, data)
    keep = [i for i in range(20, 80) if i != 25]
    assert n == len(keep) and val == pytest.approx(np.mean(keep))


def test_finite_zeros_outside_the_slab_do_not_count_as_covered():
    """The trap of roi.anatomical_roi_mean: the contrast is finite everywhere (union mask), the 24-h slab misses
    70% of the head, so the participant must be excluded."""
    mask = _mask(100)
    f30 = np.ones(SHAPE, bool)
    f24 = np.zeros(SHAPE, bool)
    f24.reshape(-1)[:30] = True
    data = np.ones(SHAPE)                            # finite everywhere
    assert ra.coverage(mask, f30, f24)[2] is False
    from toam_analysis import roi                    # the superseded rule would call this head fully covered
    _, cov_old = roi.anatomical_roi_mean(nib.Nifti1Image(data, AFF), nib.Nifti1Image(mask.astype(float), AFF))
    assert cov_old == 1.0


def _write(path, data):
    nib.save(nib.Nifti1Image(np.asarray(data, np.float32), AFF), path)


def test_main_end_to_end(tmp_path):
    specs, anat = tmp_path / "specs", tmp_path / "anat"
    specs.mkdir()
    rows = {}
    for sub, (n30, n24) in {"sub-1": (100, 100), "sub-2": (100, 40)}.items():
        fd = tmp_path / sub / "func"
        fd.mkdir(parents=True)
        for task, n in (("retrieval", n30), ("forgetexp", n24)):
            v = np.zeros(SHAPE + (2,))
            v.reshape(-1, 2)[:n] = 7.0                   # field of view = first n voxels
            _write(str(fd / f"wra{sub}_task-{task}_bold.nii"), v)
        od = tmp_path / sub / "glm"
        od.mkdir()
        con = np.zeros(SHAPE)
        con.reshape(-1)[:100] = 2.0
        for i in (1, 2, 3):
            _write(str(od / f"con_{i:04d}.nii"), con * i)
        pd.DataFrame({"name": ["H2r", "H2a", "H2b"], "file": [f"con_{i:04d}.nii" for i in (1, 2, 3)]}).to_csv(
            od / "contrasts.tsv", sep="\t", index=False)
        (anat / sub).mkdir(parents=True)
        _write(str(anat / sub / ra.MASK_NAME), _mask(100).astype(float))
        sp = {"sub": sub, "arm": "hipp", "outdir": str(od), "contrasts": [{"name": c} for c in ("H2r", "H2a", "H2b")],
              "sessions": [{"kind": "learning", "task": "forgetexp", "func_dir": str(fd)},
                           {"kind": "30min", "task": "retrieval", "func_dir": str(fd)},
                           {"kind": "24h", "task": "forgetexp", "func_dir": str(fd)}]}
        json.dump(sp, open(specs / f"spec_{sub}.json", "w"))
        rows[sub] = sp
    t = ra.main(str(specs), str(anat), str(tmp_path / "out.csv")).set_index("sub")
    assert t.loc["sub-1", "included"] and t.loc["sub-1", "H2a"] == pytest.approx(4.0)
    assert not t.loc["sub-2", "included"] and np.isnan(t.loc["sub-2", "H2r"])
    assert t.loc["sub-2", "coverage_24h"] == pytest.approx(0.4)
    back = pd.read_csv(tmp_path / "out.csv")
    assert {"sub", "arm", "H2r", "H2a", "H2b"} <= set(back.columns)
