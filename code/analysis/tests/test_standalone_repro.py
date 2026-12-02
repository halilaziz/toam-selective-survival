"""Equivalence-check tools of qc_records/SPM_STANDALONE.md on synthetic images: compare_repro.py passes identical
and numerically equal images, fails changed ones, and treats one-step changes of integer-stored images as allowed only
when rare; make_repro_inputs.head_frames copies the first frames of a gzipped 4-D NIfTI byte for byte."""
import gzip
import importlib.util
import os
import shutil

import nibabel as nib
import numpy as np
import pytest

_D = os.path.join(os.path.dirname(__file__), "..", "standalone")


def _mod(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(_D, f"{name}.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


cr, mk = _mod("compare_repro"), _mod("make_repro_inputs")
AFF = np.diag([2.0, 2.0, 2.0, 1.0])
AFF[:3, 3] = (-40, -50, -30)
RNG = np.random.default_rng(0)


def _save(path, data, dtype=np.float32, aff=AFF, slope=None):
    img = nib.Nifti1Image(np.asarray(data), aff)
    img.set_data_dtype(dtype)
    if slope is not None:
        img.header.set_slope_inter(slope, 0)
    nib.save(img, str(path))
    return str(path)


def _ref(shape=(20, 24, 18)):
    x = RNG.normal(10, 3, shape)
    x[:3] = np.nan                                            # outside the analysis mask
    return x


def test_identical_and_tiny_differences_pass(tmp_path):
    x = _ref()
    a = _save(tmp_path / "a.nii", x)
    assert cr.compare(a, _save(tmp_path / "b.nii", x))["passed"]
    r = cr.compare(a, _save(tmp_path / "c.nii", x * (1 + 1e-6)))
    assert r["passed"] and r["rel_max"] < 1e-5 and r["n_finite_mismatch"] == 0


@pytest.mark.parametrize("change,reason", [("scale", "max |diff|"), ("nan", "finite voxels differ"),
                                           ("noise", "r ")])
def test_changed_images_fail(tmp_path, change, reason):
    x = _ref()
    y = x.copy()
    if change == "scale":
        y = x * 1.01
    elif change == "nan":
        y[5, 5, 5] = np.nan
    else:
        y = x + RNG.normal(0, 0.5, x.shape)
    r = cr.compare(_save(tmp_path / "a.nii", x), _save(tmp_path / "b.nii", y))
    assert not r["passed"] and reason in r["reason"]


def test_grid_and_missing_file_fail(tmp_path):
    x = _ref()
    a = _save(tmp_path / "a.nii", x)
    off = AFF.copy()
    off[0, 3] += 0.5
    assert "grid differs" in cr.compare(a, _save(tmp_path / "b.nii", x, aff=off))["reason"]
    assert "grid differs" in cr.compare(a, _save(tmp_path / "c.nii", x[:, :, :17]))["reason"]
    assert cr.compare(a, str(tmp_path / "none.nii"))["reason"] == "no reproduction"


def _save_u8(path, q, slope):
    """uint8 image with an on-disk scale factor, as SPM writes it (nibabel would choose its own scaling on save)."""
    nib.save(nib.Nifti1Image(np.asarray(q, np.uint8), AFF), str(path))
    raw = bytearray(open(path, "rb").read())
    raw[112:120] = np.array([slope, 0.0], "<f4").tobytes()   # scl_slope, scl_inter
    open(path, "wb").write(raw)
    return str(path)


def test_integer_storage_allows_rare_one_step_changes(tmp_path):
    slope = 0.004
    q = RNG.integers(1, 250, (40, 40, 40))
    a = _save_u8(tmp_path / "a.nii", q, slope)
    ra = nib.load(a)
    assert cr.storage_step(ra) == pytest.approx(slope)
    assert np.allclose(np.asanyarray(ra.dataobj), q * slope, atol=1e-6)
    few = q.copy()
    few.flat[[10, 500, 9000]] += 1                            # 3 of 64,000 voxels: < 0.01%
    r = cr.compare(a, _save_u8(tmp_path / "b.nii", few, slope))
    assert r["passed"] and r["n_over_tol"] == 3 and r["step"] == pytest.approx(slope)
    many = q.copy()
    many.flat[::500] += 1                                     # 0.2%
    assert not cr.compare(a, _save_u8(tmp_path / "c.nii", many, slope))["passed"]
    two = q.copy()
    two.flat[10] += 2                                         # one voxel off by two steps
    assert not cr.compare(a, _save_u8(tmp_path / "d.nii", two, slope))["passed"]


def test_float_storage_has_no_step_allowance(tmp_path):
    x = _ref()
    y = x.copy()
    y[10, 10, 10] += 0.05                                     # > 1e-3 x P99 (about 0.016)
    r = cr.compare(_save(tmp_path / "a.nii", x), _save(tmp_path / "b.nii", y))
    assert not r["passed"] and np.isnan(r["step"])


def test_frames_compare_only_the_first_n(tmp_path):
    x = RNG.normal(100, 10, (10, 12, 8, 6))
    a = _save(tmp_path / "a.nii", x)
    y = x[..., :4].copy()
    assert cr.compare(a, _save(tmp_path / "b.nii", y), frames=4)["passed"]
    y[..., 3] += 5
    assert not cr.compare(a, _save(tmp_path / "c.nii", y), frames=4)["passed"]


def test_main_writes_table_and_exit_code(tmp_path):
    x = _ref()
    a = _save(tmp_path / "a.nii", x)
    b = _save(tmp_path / "b.nii", x)
    c = _save(tmp_path / "c.nii", x * 1.01)
    man = tmp_path / "m.tsv"
    man.write_text(f"label\treference\treproduction\tframes\nok\t{a}\t{b}\t\nbad\t{a}\t{c}\t\n")
    assert cr.main(str(man), str(tmp_path / "out.tsv")) == 1
    t = (tmp_path / "out.tsv").read_text().splitlines()
    assert len(t) == 3 and t[0].startswith("label\tpassed")
    man.write_text(f"label\treference\treproduction\tframes\nok\t{a}\t{b}\t\n")
    assert cr.main(str(man), str(tmp_path / "out2.tsv")) == 0


@pytest.mark.parametrize("dtype,slope", [(np.int16, 0.5), (np.float32, None)])
def test_head_frames_copies_bytes(tmp_path, dtype, slope):
    x = RNG.normal(1000, 100, (9, 11, 7, 12))
    src = _save(tmp_path / "bold.nii", x, dtype, slope=slope)
    gz = str(tmp_path / "bold.nii.gz")
    with open(src, "rb") as fi, gzip.open(gz, "wb") as fo:
        shutil.copyfileobj(fi, fo)
    dst = str(tmp_path / "head.nii")
    assert mk.head_frames(gz, dst, 5) == 12
    a, b = nib.load(src), nib.load(dst)
    assert b.shape == (9, 11, 7, 5)
    assert np.array_equal(np.asanyarray(b.dataobj), np.asanyarray(a.dataobj)[..., :5])
    off = int(nib.Nifti1Header.from_fileobj(open(src, "rb"))["vox_offset"])
    assert off >= 352
    nbytes = 9 * 11 * 7 * 5 * np.dtype(dtype).itemsize
    raw_a, raw_b = open(src, "rb").read(), open(dst, "rb").read()
    assert raw_a[:48] == raw_b[:48] and raw_a[50:off] == raw_b[50:off]   # header: only dim[4] differs
    assert len(raw_b) == off + nbytes and raw_a[off:off + nbytes] == raw_b[off:]
    with pytest.raises(AssertionError):
        mk.head_frames(gz, str(tmp_path / "x.nii"), 13)


rb = _mod("report_binarised")


def test_l1_images_keep_only_the_modules_own_contrasts(tmp_path):
    for f in ["beta_0001.nii", "beta_0002.nii", "ResMS.nii", "RPV.nii", "mask.nii", "con_0001.nii", "spmT_0001.nii",
              "con_0002.nii", "spmT_0002.nii", "SPM.mat"]:
        (tmp_path / f).write_text("")
    (tmp_path / "contrasts.tsv").write_text("name\tcon\nH3r\tcon_0001.nii\n")
    assert mk.l1_images(str(tmp_path)) == ["beta_0001.nii", "beta_0002.nii", "ResMS.nii", "RPV.nii", "mask.nii",
                                           "con_0001.nii", "spmT_0001.nii"]


def test_descrip_reads_the_header_text(tmp_path):
    img = nib.Nifti1Image(np.zeros((3, 3, 3), np.float32), AFF)
    img.header["descrip"] = b"Warped"
    nib.save(img, str(tmp_path / "w.nii"))
    assert mk.descrip(str(tmp_path / "w.nii")) == "Warped"


def test_binarised_report_uses_spm_arithmetic(tmp_path):
    slope = np.float32(1 / 255)                               # SPM's uint8 scale factor for a 0-1 image
    q = np.zeros((10, 10, 10), np.uint8)
    q[0, 0, :] = [50, 51, 52, 255, 0, 10, 100, 200, 51, 51]
    rep = _save_u8(tmp_path / "rep.nii", q, float(slope))
    assert 51 * float(slope) > 0.2                            # stored 51 -> 0.20000001 > 0.2, as imcalc reads it
    b = rb.scaled(nib.load(rep)) > 0.2
    assert b[0, 0, :].tolist() == [False, True, True, True, False, False, True, True, True, True]
    ref = q.copy()
    ref[q > 0] = 0
    ref[0, 0, [1, 2, 3, 6, 7, 8]] = 255                       # binary reference; only the last voxel (51) disagrees
    r = rb.disagreement(_save_u8(tmp_path / "ref.nii", ref, float(slope)), rep, 0.2)
    assert (r["n_ref"], r["n_rep"], r["n_disagree"]) == (6, 7, 1)
    assert r["share_of_union"] == pytest.approx(1 / 7) and r["dice"] == pytest.approx(12 / 13)
