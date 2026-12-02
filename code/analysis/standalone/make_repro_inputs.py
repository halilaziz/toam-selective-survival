"""Inputs for the equivalence checks of qc_records/SPM_STANDALONE.md (compiled SPM12 r7771 against outputs that
MATLAB R2026a + SPM12 r7771 already wrote). Reads the references and their inputs; writes only under
$TOAM/tmp/sa_validation.
Selection rule (Amendment 1): a reference is the direct, unmodified output of the module under test, shown by its
header descrip, written after all its inputs.
  warp_t1/  a byte copy of sub-60743's session-1 skull-stripped T1; reference wskullStripped (Normalise: Write of
            smallFOV_preprocessing_2.m, descrip "Warped"). The first check, on wrfc1, used an image the authors'
            next step binarises in place; it stays on record in warp/ and in reported.tsv (report only).
  smooth/   the first N frames of sub-60100's ses-1 forgetexp MNI BOLD, decompressed byte for byte from fMRIPrep's
            .nii.gz (only dim[4] of the header changes); reference its s6 file (descrip: input's + SPM's suffix).
  l1/       sub-60100's SPM-route first-level spec with only "outdir" moved to l1/sub-60100. The spec must describe
            the fitted model (1st_level.mat, SPM.mat); compared are the images toam_first_level.m writes: every beta,
            ResMS, RPV, mask, and the con/spmT of the contrasts in its contrasts.tsv.
  manifest.tsv  the gated pairs (label, reference, reproduction, frames) for compare_repro.py;
  reported.tsv  the report-only pair for report_binarised.py.
usage: python make_repro_inputs.py <TOAM> [N frames, default 20]"""
import glob
import gzip
import json
import os
import re
import shutil
import struct
import sys

import nibabel as nib
import numpy as np

WARP_SUB, SMOOTH_SUB, L1_SUB = "sub-60743", "sub-60100", "sub-60100"
SPACE = "space-MNI152NLin2009cAsym"


def inside(path, root):
    return os.path.realpath(path).startswith(os.path.realpath(root) + os.sep)


def descrip(path):
    return nib.load(path).header["descrip"].tobytes().split(b"\x00")[0].decode("latin-1")


def newer(ref, *inputs):
    return all(os.path.getmtime(ref) > os.path.getmtime(p) for p in inputs)


def head_frames(src_gz, dst, n):
    """Copy the header and the first n frames of a gzipped 4-D NIfTI-1 to an uncompressed file, byte for byte; only
    dim[4] (int16 at byte 48) becomes n."""
    with gzip.open(src_gz, "rb") as f:
        hdr = nib.Nifti1Header.from_fileobj(f)
    assert hdr["sizeof_hdr"] == 348 and hdr["dim"][0] == 4, (src_gz, hdr["sizeof_hdr"], hdr["dim"][0])
    total = int(hdr["dim"][4])
    assert 0 < n <= total, (n, total)
    off = int(hdr["vox_offset"])
    vol = int(hdr["dim"][1]) * int(hdr["dim"][2]) * int(hdr["dim"][3]) * hdr.get_data_dtype().itemsize
    end = "<" if hdr.endianness == "<" else ">"
    with gzip.open(src_gz, "rb") as f:
        head = bytearray(f.read(off))
        assert struct.unpack(end + "h", head[48:50])[0] == total
        head[48:50] = struct.pack(end + "h", n)
        tmp = dst + ".part"
        with open(tmp, "wb") as o:
            o.write(head)
            left = n * vol
            while left:
                b = f.read(min(left, 64 << 20))
                assert b, "source ended early"
                o.write(b)
                left -= len(b)
    os.replace(tmp, dst)
    return total


def as_list(x):
    return x if isinstance(x, list) else [x]


def l1_images(refdir):
    """The images toam_first_level.m writes into refdir: betas, ResMS, RPV, mask and the con/spmT images of the
    contrasts it listed in contrasts.tsv (a contrast added later by another job is not its output)."""
    rows = [r.split("\t") for r in open(os.path.join(refdir, "contrasts.tsv")).read().splitlines()[1:] if r.strip()]
    cons = [c for _, c in rows]
    stat = [c.replace("con_", "spmT_") for c in cons]
    betas = sorted(f for f in os.listdir(refdir) if re.match(r"^beta_\d{4}\.nii$", f))
    return betas + ["ResMS.nii", "RPV.nii", "mask.nii"] + cons + stat


def check_l1_design(spec, refdir):
    """The spec must describe the fitted reference model: sessions, scans, frames, conditions, onsets, motion files,
    high-pass, timing, AR(1), the explicit mask (found once, as fitted) and the eligible contrasts' weights."""
    import scipy.io as sio
    b = sio.loadmat(os.path.join(refdir, "1st_level.mat"), squeeze_me=True, struct_as_record=False)["matlabbatch"]
    fs = (b if hasattr(b, "spm") else b[0]).spm.stats.fmri_spec
    sess, fsess = as_list(spec["sessions"]), np.atleast_1d(fs.sess)
    assert len(sess) == len(fsess), "number of sessions"
    inputs = []
    for S, F in zip(sess, fsess):
        scans = [f for f in os.listdir(S["func_dir"]) if re.match(S["scan_regex"], f)]
        rp = [f for f in os.listdir(S["func_dir"]) if re.match(S["rp_regex"], f)]
        assert len(scans) == 1 and len(rp) == 1, (scans, rp)
        fitted = np.atleast_1d(F.scans)
        assert {str(x).split(",")[0] for x in fitted} == {os.path.join(S["func_dir"], scans[0])}, "scan file"
        assert len(fitted) == nib.load(os.path.join(S["func_dir"], scans[0])).shape[3], "frames"
        conds, fc = as_list(S["conditions"]), np.atleast_1d(F.cond)
        assert [c["name"] for c in conds] == [str(c.name) for c in fc], "conditions"
        for c, d in zip(conds, fc):
            assert np.allclose(np.atleast_1d(np.asarray(c["onsets"], float)), np.atleast_1d(np.asarray(d.onset, float)))
        assert str(F.multi_reg) == os.path.join(S["func_dir"], rp[0]) and float(F.hpf) == 128.0
        inputs += [os.path.join(S["func_dir"], scans[0]), os.path.join(S["func_dir"], rp[0])]
    assert float(fs.timing.RT) == float(spec["TR"]) and float(fs.timing.fmri_t) == float(spec["nslices"])
    assert float(fs.timing.fmri_t0) == float(spec["nslices"]) / 2 and str(fs.cvi) == "AR(1)"
    masks = [os.path.join(r, f) for r, _, fl in os.walk(spec["preproc_dir"]) for f in fl
             if re.match("^crossSessionWhiteandGreyMatterMask", f)]
    assert len(masks) == 1 and masks[0] == str(fs.mask), (masks, str(fs.mask))
    inputs.append(masks[0])
    assert newer(os.path.join(refdir, "mask.nii"), *inputs), "the fit is older than an input"
    spm = sio.loadmat(os.path.join(refdir, "SPM.mat"), squeeze_me=True, struct_as_record=False,
                      variable_names=["SPM"])["SPM"]
    names = [str(n) for n in np.atleast_1d(spm.xX.name)]
    xcon = {str(x.name): np.ravel(x.c) for x in np.atleast_1d(spm.xCon)}
    listed = [r.split("\t")[0] for r in open(os.path.join(refdir, "contrasts.tsv")).read().splitlines()[1:] if r.strip()]
    eligible = [c for c in as_list(spec["contrasts"]) if c["eligible"]]
    assert [c["name"] for c in eligible] == listed, (listed, [c["name"] for c in eligible])
    for c in eligible:
        v = np.zeros(len(names))
        for w in as_list(c["weights"]):
            v[names.index(f"Sn({w['session']}) {w['condition']}*bf(1)")] = w["weight"]
        assert np.allclose(xcon[c["name"]], v), c["name"]


def main(toam, n):
    out = os.path.join(toam, "tmp", "sa_validation")
    assert inside(out, toam)
    rows = []
    # warp: Normalise: Write (smallFOV_preprocessing_2.m, 0.6 mm); reference wskullStripped
    anat = f"{toam}/derivatives/spmMB/{WARP_SUB}/preproc/ses-1/anat"
    t1 = glob.glob(f"{anat}/skullStripped{WARP_SUB}_ses-1_*T1w.nii")
    y = glob.glob(f"{anat}/y_{WARP_SUB}_ses-1_*T1w.nii")
    assert len(t1) == 1 and len(y) == 1, (t1, y)
    ref = os.path.join(anat, "w" + os.path.basename(t1[0]))
    assert descrip(ref) == "Warped" and newer(ref, t1[0], y[0]), ref
    d = os.path.join(out, "warp_t1")
    os.makedirs(d, exist_ok=True)
    cp = os.path.join(d, os.path.basename(t1[0]))
    shutil.copyfile(t1[0], cp)
    open(os.path.join(d, "input.txt"), "w").write(cp + "\n")
    open(os.path.join(d, "deformation.txt"), "w").write(y[0] + "\n")
    rows.append(("warp_wskullStripped", ref, os.path.join(d, "w" + os.path.basename(t1[0])), ""))
    # report only: the first warp check (wrfc1, binarised in place by the authors' next step)
    rfc1 = glob.glob(f"{anat}/rfc1{WARP_SUB}_ses-1_*T1w.nii")
    assert len(rfc1) == 1, rfc1
    w = "w" + os.path.basename(rfc1[0])
    with open(os.path.join(out, "reported.tsv"), "w") as m:
        m.write("label\treference\treproduction\tthreshold\n")
        m.write(f"warp_wrfc1_binarised\t{os.path.join(anat, w)}\t{os.path.join(out, 'warp', w)}\t0.2\n")
    # smoothing: frames 1..n of one fMRIPrep-route run (smooth_s6.m)
    src = glob.glob(f"{toam}/derivatives/fmriprep-25.2.7/{SMOOTH_SUB}/ses-1/func/"
                    f"{SMOOTH_SUB}_ses-1_task-forgetexp_*{SPACE}_desc-preproc_bold.nii.gz")
    assert len(src) == 1, src
    name = os.path.basename(src[0])[:-3]
    ref = f"{toam}/derivatives/fmriprep_spm/{SMOOTH_SUB}/ses-1/func/s6{name}"
    ds, dr = descrip(src[0]), descrip(ref)
    assert newer(ref, src[0]) and dr.startswith(ds) and len(dr) > len(ds), (ref, ds, dr)
    d = os.path.join(out, "smooth")
    os.makedirs(d, exist_ok=True)
    total = head_frames(src[0], os.path.join(d, name), n)
    assert nib.load(ref).shape[3] == total, (ref, total)
    open(os.path.join(d, "input.txt"), "w").write(os.path.join(d, name) + "\n")
    rows.append(("smooth_s6", ref, os.path.join(d, "s6" + name), str(n)))
    # first level: the SPM-route model of one whole-brain participant (toam_first_level.m)
    spec = json.load(open(f"{toam}/results/roi_inputs/wb/spec_{L1_SUB}.json"))
    refdir = spec["outdir"]
    check_l1_design(spec, refdir)
    d = os.path.join(out, "l1")
    os.makedirs(d, exist_ok=True)
    spec["outdir"] = os.path.join(d, L1_SUB)
    sp = os.path.join(d, f"spec_{L1_SUB}_repro.json")
    json.dump(spec, open(sp, "w"), indent=1)
    open(os.path.join(d, "spec.txt"), "w").write(sp + "\n")
    imgs = l1_images(refdir)
    assert all(os.path.exists(os.path.join(refdir, f)) for f in imgs), refdir
    rows += [(f"l1_{f[:-4]}", os.path.join(refdir, f), os.path.join(spec["outdir"], f), "") for f in imgs]
    with open(os.path.join(out, "manifest.tsv"), "w") as m:
        m.write("label\treference\treproduction\tframes\n")
        m.writelines("\t".join(r) + "\n" for r in rows)
    print(f"{len(rows)} gated pairs; warp input {cp}; smoothing frames 1-{n} of {total}; l1 spec {sp} "
          f"({len(imgs)} images)")


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 20)
