"""Inputs for the equivalence checks of qc_records/SPM_STANDALONE.md (compiled SPM12 r7771 against outputs that
MATLAB R2026a + SPM12 r7771 already wrote). Reads the references and their inputs; writes only under
$TOAM/tmp/sa_validation:
  warp/   a byte copy of sub-60743's session-1 rfc1 image (its deformation y_ is read in place);
  smooth/ the first N frames of sub-60100's ses-1 forgetexp MNI BOLD, decompressed byte for byte from fMRIPrep's
          .nii.gz; only dim[4] of the header changes;
  l1/     sub-60100's SPM-route first-level spec with only "outdir" moved to l1/sub-60100;
  manifest.tsv  label, reference, reproduction, frames: the pairs that compare_repro.py checks.
Each reference must be newer than its inputs (checked here), so that it was made from them.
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

WARP_SUB, SMOOTH_SUB, L1_SUB = "sub-60743", "sub-60100", "sub-60100"
SPACE = "space-MNI152NLin2009cAsym"
L1_IMAGES = re.compile(r"^((beta|con|spmT)_\d{4}|ResMS|RPV|mask)\.nii$")


def inside(path, root):
    return os.path.realpath(path).startswith(os.path.realpath(root) + os.sep)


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


def newer(ref, *inputs):
    return all(os.path.getmtime(ref) > os.path.getmtime(p) for p in inputs)


def main(toam, n):
    out = os.path.join(toam, "tmp", "sa_validation")
    assert inside(out, toam)
    rows = []
    # warp: Normalise: Write of rfc1 (smallFOV_preprocessing_2.m, 0.6 mm)
    anat = f"{toam}/derivatives/spmMB/{WARP_SUB}/preproc/ses-1/anat"
    rfc1 = glob.glob(f"{anat}/rfc1{WARP_SUB}_ses-1_*T1w.nii")
    y = glob.glob(f"{anat}/y_{WARP_SUB}_ses-1_*T1w.nii")
    assert len(rfc1) == 1 and len(y) == 1, (rfc1, y)
    ref = os.path.join(anat, "w" + os.path.basename(rfc1[0]))
    assert os.path.exists(ref) and newer(ref, rfc1[0], y[0]), ref
    d = os.path.join(out, "warp")
    os.makedirs(d, exist_ok=True)
    cp = os.path.join(d, os.path.basename(rfc1[0]))
    shutil.copyfile(rfc1[0], cp)
    open(os.path.join(d, "input.txt"), "w").write(cp + "\n")
    open(os.path.join(d, "deformation.txt"), "w").write(y[0] + "\n")
    rows.append(("warp_wrfc1", ref, os.path.join(d, "w" + os.path.basename(rfc1[0])), ""))
    # smoothing: frames 1..n of one fMRIPrep-route run (smooth_s6.m)
    src = glob.glob(f"{toam}/derivatives/fmriprep-25.2.7/{SMOOTH_SUB}/ses-1/func/"
                    f"{SMOOTH_SUB}_ses-1_task-forgetexp_*{SPACE}_desc-preproc_bold.nii.gz")
    assert len(src) == 1, src
    name = os.path.basename(src[0])[:-3]
    ref = f"{toam}/derivatives/fmriprep_spm/{SMOOTH_SUB}/ses-1/func/s6{name}"
    assert os.path.exists(ref) and newer(ref, src[0]), ref
    d = os.path.join(out, "smooth")
    os.makedirs(d, exist_ok=True)
    total = head_frames(src[0], os.path.join(d, name), n)
    assert nib.load(ref).shape[3] == total, (ref, total)
    open(os.path.join(d, "input.txt"), "w").write(os.path.join(d, name) + "\n")
    rows.append(("smooth_s6", ref, os.path.join(d, "s6" + name), str(n)))
    # first level: the SPM-route model of one whole-brain participant (toam_first_level.m)
    spec = json.load(open(f"{toam}/results/roi_inputs/wb/spec_{L1_SUB}.json"))
    refdir = spec["outdir"]
    d = os.path.join(out, "l1")
    os.makedirs(d, exist_ok=True)
    spec["outdir"] = os.path.join(d, L1_SUB)
    sp = os.path.join(d, f"spec_{L1_SUB}_repro.json")
    json.dump(spec, open(sp, "w"), indent=1)
    open(os.path.join(d, "spec.txt"), "w").write(sp + "\n")
    imgs = sorted(f for f in os.listdir(refdir) if L1_IMAGES.match(f))
    assert any(f.startswith("con_") for f in imgs), refdir
    rows += [(f"l1_{f[:-4]}", os.path.join(refdir, f), os.path.join(spec["outdir"], f), "") for f in imgs]
    with open(os.path.join(out, "manifest.tsv"), "w") as m:
        m.write("label\treference\treproduction\tframes\n")
        m.writelines("\t".join(r) + "\n" for r in rows)
    print(f"{len(rows)} pairs; warp input {cp}; smoothing frames 1-{n} of {total}; l1 spec {sp}")


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 20)
