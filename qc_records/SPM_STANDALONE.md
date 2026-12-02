# Compiled SPM12 r7771 instead of MATLAB R2026a for the remaining SPM steps (fixed before any compiled-SPM output)

- **Written** 2026-12-02, 08:05 EST. No compiled-SPM job has run yet; the compiled SPM has only been downloaded and unpacked.
- **Why.** Since 2026-11-28, every lab MATLAB licence server refuses port 27000: mrilab05 (the R2026a licence TOAM uses), adrian, crick, euler and 10.6.1.153. On 2026-12-02 a probe job on adrian (150798) found no licence daemon running there at all.
- **What is blocked.** Every remaining step needs SPM:
  - RQ2 secondary ROI: warping the 16 native hippocampal-head masks ([SECONDARY_ROI_PLAN.md](SECONDARY_ROI_PLAN.md) step 4, checked by [SECONDARY_ROI_WARP_CHECK.md](SECONDARY_ROI_WARP_CHECK.md));
  - RQ3 fMRIPrep route: the 6-mm smoothing of 13 participants (batch 2: 12, batch 3: 1) and the 20 first levels.
- **Octave is not an option.** Octave 11 on the servers has no mkoctfile, so SPM's MEX files cannot be built for it.
- **Decision.** Halil chose, on 2026-12-02: "Derlenmiş SPM (Önerilen)", i.e. the compiled SPM for every remaining SPM step. He was told the file, its source and size, that it needs no licence, and that the SPM revision stays the same.

## What changes: only the MATLAB engine
| | Before | Now |
|---|---|---|
| SPM | SPM12 r7771 (`tools/spm12`, github.com/spm/spm12 tag r7771), interpreted | The SPM developers' compiled SPM12 r7771 for Linux, built for the MATLAB Runtime R2018a |
| Engine | MATLAB R2026a in the matlab-deps container (`ml_exec`), licence from mrilab05 | MATLAB Runtime R2018a (`/misc/opt/mcr/v94`, 9.4.0.813654: the lab's installation, read only); no licence |
| Where | SGE | `short.q@adrian`, on the host, with `GLIBC_TUNABLES=glibc.rtld.execstack=2` on that command only (as for segmentHA) |

- **The file.**
  - `spm12_r7771_Linux_R2018a.zip`: 102,500,177 bytes, sha256 `ebf822e82a85784fc1ab2f68131517562ad9f6329bb0fc7cb4054da971bb4a36`.
  - Source: https://www.fil.ion.ucl.ac.uk/spm/download/restricted/utopia/previous/ (Last-Modified 2023-02-15). The README of that folder says "no MATLAB licence required".
  - Downloaded 2026-12-02 into `tools/spm12_r7771_standalone_R2018a/download/`. The zip test is clean.
  - Unpacked into `tools/spm12_r7771_standalone_R2018a/spm12/`: `run_spm12.sh`, `spm12`, `spm12.ctf`.
- **The code.** The compiled SPM evaluates script text and cannot call our functions, so each MATLAB driver has a function-free twin in `code/analysis/standalone/`.
  - The twins run through `spm_sa.sh`, in the compiled SPM's script mode, at nice 19 with ionice idle. The Runtime cache is `$TOAM/tmp/mcr_spm_sa`, and the working folder is a clean folder under `$TOAM/tmp/spm_sa`.

  | MATLAB R2026a driver | Compiled-SPM twin | Change |
  |---|---|---|
  | `anat_roi/warp_head_roi.m` | `sa_warp_head_roi.m` | function → script (the participant comes from `inputs`); no path changes |
  | `fmriprep_route/smooth_s6.m` | `sa_smooth_s6.m` | the same |
  | `matlab/run_first_level.m` + `toam_first_level.m` | `sa_first_level.m` | the same; the local function `as_cell` is written out at its four uses; `isfolder` becomes `exist(…, 'dir')` |

  - With comments removed, a diff of each twin against its original shows only these changes. Every batch setting, input, output name and folder is the same.
  - Job wrappers:
    - `sa_head_roi.sge`: the warp only. The native head masks written and checked on 2026-11-28 are used as they are.
    - `sa_prep_smooth.sge`: as `prep_smooth.sge`.
    - `sa_first_level.sge`: as `first_level.sge`.
  - Every job uses one slot, with at most 3 at once (`-tc 3`).
- **Unchanged:**
  - the registered analyses, the participants and the SPM settings;
  - every output MATLAB R2026a already wrote: the SPM-route preprocessing and first levels, the RQ2 primary result, and the fMRIPrep-route smoothing of batch 1 (sub-60100, 60989, 61350, 62015, 62038, 62150, 62426).
  - The paper will state which steps used which engine.

## Equivalence checks, before any production job
The compiled SPM makes again three outputs that MATLAB R2026a + SPM12 r7771 already wrote, from the same inputs.
- The reproductions go into `$TOAM/tmp/sa_validation` (inputs from `make_repro_inputs.py`).
- The references are only read, and each is checked to be newer than its inputs.

| Check | Reference (MATLAB R2026a) | Compiled SPM |
|---|---|---|
| Warp | `wrfc1sub-60743_ses-1_…_T1w.nii`: Normalise: Write of `rfc1…` with the session-1 `y_`, bounding box [−90 −126 −72; 90 90 108], 0.6 mm, 4th-degree B-spline (`smallFOV_preprocessing_2.m`); stored as uint8 with a scale factor | The same job on a byte copy of `rfc1…` (`sa_repro_warp.m`) |
| Smoothing | Frames 1–20 of `s6sub-60100_ses-1_task-forgetexp_…_bold.nii` (`smooth_s6.m`) | The same smoothing of a byte-for-byte copy of frames 1–20 of the fMRIPrep `.nii.gz` (`sa_repro_smooth.m`; only dim[4] of the header differs) |
| First level | Every beta, con, spmT, ResMS, RPV and mask image of sub-60100's SPM-route first level (`l1_toam_prereg_s6wr`) | `sa_first_level.m` on the same spec, with only `outdir` moved to scratch |

**Criteria, per image (`compare_repro.py`); all must hold:**
1. Same grid: shape and affine, within 1e-6.
2. The same voxels are finite.
3. Pearson r ≥ 0.99999, over the voxels that are finite in both images and non-zero in either.
4. The maximum |difference| is at most 1e-3 × the 99th percentile of |reference| over those voxels.
   - Exception for an image stored as integers with a scale factor: its voxels may instead differ by at most one storage step, in at most 0.01% of those voxels.

**Stop rule.** If any image fails, no production job runs. The failure is reported to Halil and recorded in this file.

- The smoothing check compares preprocessing images only.
- The first-level check re-fits an SPM-route model whose results are already reported.
- No fMRIPrep-route GLM is fitted or read before the checks pass.

**Order:**
1. The warp check runs alone first, because it unpacks the CTF into the Runtime cache.
2. Then the smoothing and first-level checks run together (2 jobs).

## After the checks pass
1. RQ2 secondary ROI ([SECONDARY_ROI_WARP_CHECK.md](SECONDARY_ROI_WARP_CHECK.md), unchanged):
   1. `sa_head_roi.sge` for sub-60743.
   2. `check_head_roi_mni.py`: it must exit 0, and the PNG is looked at.
   3. The other 15 participants (`-tc 3`).
   4. The check on all 16.
   5. `roi_anat.py`, then `run_toam.py group`.
2. RQ3 fMRIPrep route:
   1. `sa_prep_smooth.sge` on batch 2 (12) and batch 3 (1).
   2. `make_specs.py`.
   3. `sa_first_level.sge` on the 20 specs.
   4. `run_toam.py roi` and `group`.
   5. `agree.py`.

## Code and tests (sha256; the copies on milner are identical)
| File | sha256 |
|---|---|
| `standalone/spm_sa.sh` | `ff74a446…128081` |
| `standalone/sa_warp_head_roi.m` | `e91743ce…19fd9` |
| `standalone/sa_smooth_s6.m` | `578ba3ec…83e20` |
| `standalone/sa_first_level.m` | `0c4d67b1…c6ade` |
| `standalone/sa_repro_warp.m` | `f22cf0b3…e7e94` |
| `standalone/sa_repro_smooth.m` | `40a74f23…a305b` |
| `standalone/make_repro_inputs.py` | `286d6064…aee9` |
| `standalone/compare_repro.py` | `c3ccd7c2…9dbc` |
| `standalone/sa_validate.sge`, `sa_head_roi.sge`, `sa_prep_smooth.sge`, `sa_first_level.sge` | `7db6b311…c43bc9`, `d9f9ed75…0aee44`, `fa6023f6…1c2108`, `37780497…43ac90` |
| `tests/test_standalone_repro.py` | `00174aa8…df129` |

`tests/test_standalone_repro.py` has 11 synthetic tests:
- identical and numerically equal images pass;
- scaled, noisy, NaN-changed, regridded or missing images fail;
- rare one-step changes of an integer-stored image pass, while frequent ones or a two-step change fail;
- 4-D frame subsets are compared correctly;
- the frame copy is byte for byte.

The whole suite, 101 tests, passes on the Mac.
