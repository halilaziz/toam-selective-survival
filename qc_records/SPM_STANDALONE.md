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

## Amendment 1 (2026-12-02, 08:20 EST): the first warp check compared the wrong kind of image; checks re-specified before any further comparison
- **What happened.** The warp check (job 150799, adrian, 08:04–08:06 EST) failed criteria 3 and 4. Results are in `tmp/sa_validation/compare_warp.tsv`.
  - The compiled SPM itself ran cleanly: "SPM12, version 7771 (standalone)", MATLAB Runtime 9.4.0.813654 (R2018a), rc 0, 127 s.
  - Values: r 0.868; max |Δ| 0.800; median |Δ| 0.0196; 73% of 1,381,531 voxels beyond the tolerance. The grid and the finite voxels agreed.
  - Following the stop rule, nothing else was submitted.
- **Cause: the reference was not the output of the module under test.**
  - In the authors' `smallFOV_preprocessing_2.m` (lines 122–139), imcalc 'i1 > 0.2' (uint8) overwrites `wrfc1…` in place right after Normalise: Write.
  - The reference file has two stored values (0 and 255) and the header descrip "spm - algebra". The largest difference, 0.8, equals 1 − 0.2.
  - The check therefore set a continuous normalised image against a binary mask. It says nothing about the engine either way, so equivalence is still untested.
- **Selection rule (new; applies to all three checks).** A reference must be the direct, unmodified output of the module under test, as shown by its header descrip. It must be newer than all its inputs, and its inputs must be unchanged since.
- **New warp reference:** `wskullStripped…_T1w.nii`, from the same Normalise: Write job.
  - Its descrip is "Warped"; it is int16 with scale factor 0.10976 and has 27,466 stored values.
  - Its input `skullStripped…` was written at 07:00:15 and the output at 07:05:58 (2026-11-13).
  - It is the only image in that folder that meets the rule.
  - The compiled SPM repeats the job on a byte copy of `skullStripped…`, with `sa_repro_warp.m` unchanged.
- **The failed wrfc1 check stays on record:** its manifest row, `compare_warp.tsv` and the scratch `wrfc1`.
  - As a report only, not a gate: the scratch `wrfc1` is binarised at 0.2 the way imcalc reads an image (stored value × scale factor, double precision), and the number of voxels that disagree with the reference is reported (`report_binarised.py`, `reported.tsv`).
- **Smoothing reference: meets the rule; unchanged.**
  - Its descrip is fMRIPrep's descrip plus " - ", which is SPM's smoothing suffix cut off at 80 characters.
  - It is float32, written 2026-11-22 00:14:58, after its input (2026-11-16 01:52:00).
- **First-level reference: meets the rule for the images that `toam_first_level.m` writes, with one correction.** Read-only audit:
  - The fit is newer than its inputs: `mask.nii` and ResMS 14:04:20, scans and motion files of 2026-11-12, explicit mask 17:32:30 (2026-11-12). The mask search finds one file, the one recorded in `1st_level.mat`.
  - The spec JSON was rewritten at 16:24:22 the same day, after the fit, but its design equals the fitted one. Both have:
    - 3 sessions with 400, 405 and 726 frames;
    - the same scans, conditions, onsets and motion files;
    - high-pass 128, TR 2.7, 96 slices and AR(1);
    - the H3r weights.
  - At 14:14:03 a later job added a second contrast to the reference folder: `con_0002`/`spmT_0002`, "CONTROL all faceRecog > baseline". It also rewrote `SPM.mat`.
    - This contrast is not in the spec. The spec's second entry is H3a, which is ineligible ("fewer than 4 trials: cg30_SG").
    - The module's own `contrasts.tsv` (14:04:33) lists only H3r.
  - So the compared images are what the module writes: all 115 betas, ResMS, RPV, mask, `con_0001` and `spmT_0001`.
  - `make_repro_inputs.py` now asserts the design equality and the timing, and takes the con/spmT list from `contrasts.tsv`.
- **Criteria 1–4 and the stop rule are unchanged.** `compare_repro.py` is unchanged (sha256 `c3ccd7c2…9dbc`).
- **This record missed one thing: batch 1 already has fMRIPrep-route first levels.** MATLAB R2026a fitted them on 2026-11-22, in `derivatives/fmriprep_spm/<sub>/l1_toam_prereg_fmriprep_s6`, for 7 participants. Their values are not read.
  - Before the 20 compiled-SPM fits, they are moved aside to `…_s6_matlabR2026a`, not deleted, so that the fMRIPrep route has a single GLM engine.
- **Order:** the three checks (warp on `wskullStripped`, smoothing, first level) run together as three one-slot jobs. The CTF is already unpacked.
- **Production still waits for Halil's yes.** He was told that a failed check would stop the work.
- **Code** (only these files changed or are new):
  - `make_repro_inputs.py` `db44f27f…63ae3`
  - `report_binarised.py` `881e3972…e0f0f` (new)
  - `sa_validate.sge` `a8c92459…83894` (new case `warp_t1`)
  - `tests/test_standalone_repro.py` `32855fef…8020f` (14 tests)
  - The suite passes 104/104 on the Mac.

## Results of the Amendment 1 checks (2026-12-02, 08:50 EST) and Amendment 2 (09:05 EST)
- **Jobs.** 150800 (warp_t1), 150801 (smoothing) and 150802 (first level) ran on adrian with rc 0, taking 67 s, 89 s and 1,891 s.
- **Comparison** (`tmp/sa_validation/compare_all.tsv`, `compare_repro.py` unchanged): 121 of 122 images pass.
  - **First level, 120 of 120.** The largest relative |Δ| is 1.1e-7 over the 115 betas, 7.4e-8 for `con_0001`, 6.0e-8 for `spmT_0001`, 2.0e-11 for ResMS and 8.5e-12 for RPV. The mask is identical. r rounds to 1.000000 everywhere, and the finite voxels agree.
  - **Smoothing: identical.** Max |Δ| is 0 over 65,654,501 voxel-frames.
  - **Warp, `wskullStripped`: fails.** r 0.287, max |Δ| 3,597 (= the input's maximum).
- **Report only:** `wrfc1` from `warp/`, binarised at 0.2, equals the authors' binary `wrfc1`. Both have 1,071,599 voxels, with 0 disagreeing.
- **Diagnosis of the warp failure** (read-only, no criterion changed):
  - Inside the reference's non-zero voxels (1,778,631), the reproduction equals the reference exactly: r 1.0, max |Δ| 0.0. Outside them, the reference is zero.
  - Cause: SPM's Normalise: Write masks every image of a job to the field of view the images share.
    - In `tools/spm12/config/spm_run_norm.m` (`write_norm`), `defs.out{1}.pull.mask = 1`, and the job's whole resample list goes to `spm_deformations.m`, which applies the mask at lines 371 and 524.
    - The authors' job resampled three images together: the skull-stripped T1, plus `rfc1` and `rfbrainMask`, both on the small-field-of-view EPI slab. So their `wskullStripped` is cut to the slab: the non-zero MNI box runs y −92 to 31, z −55 to 51.
    - The reproduction resampled the T1 alone.
  - This was again a fault in the check, not a difference between engines: the input set of the reference job was not reproduced.
- **Amendment 2: the warp check repeats the whole reference job.**
  - Byte copies of the three images go into one Normalise: Write job, in the authors' order (`warp_job/`; `sa_repro_warp.m` now takes several images).
  - Gated: `wskullStripped`, with criteria 1–4 unchanged.
  - Report only: the other two outputs, binarised at 0.2. Their references were binarised in place by the authors, so they have no unmodified reference.
  - The earlier invalid checks stay on record in `warp/` and `warp_t1/`.
  - **Production:** `sa_warp_head_roi.m`, like `warp_head_roi.m`, resamples only the head mask, so the joint mask is the same under both engines.
- **Code:**
  - `make_repro_inputs.py` `ac087983…c05bf`
  - `sa_repro_warp.m` `7f951d77…b792c`
  - `sa_validate.sge` `de350a5f…c271` (new case `warp_job`)
  - The suite passes 104/104 on the Mac.
- **Production still waits for Halil's yes.**

## Results of the Amendment 2 check (2026-12-02, 09:10 EST): all checks pass
- **Job 150803** (`warp_job`, adrian): rc 0 in 62 s, with the three images in one Normalise: Write job.
- **Comparison** (`tmp/sa_validation/compare_all2.tsv`, `compare_repro.py` unchanged): **122 of 122 images pass**, so the stop rule is not triggered.
  - **Warp, `wskullStripped`: identical.** Max |Δ| is 0.0 over all 1,778,631 voxels that are non-zero in either image, r 1.0, and the finite voxels agree.
  - **Smoothing: identical** (max |Δ| 0).
  - **First level, 120 images:** the largest relative |Δ| is 1.1e-7 and r rounds to 1.000000.
- **Report only, binarised at 0.2:** the job's `wrfc1` (1,071,599 voxels) and `wrfbrainMask` (1,501,036 voxels) equal the authors' binary images, with 0 disagreeing voxels in each.
- **Conclusion.** On these three modules (Normalise: Write, Smooth, and the first-level GLM with contrasts), the compiled SPM12 r7771 on the MATLAB Runtime R2018a reproduces MATLAB R2026a + SPM12 r7771. Warping and smoothing are bit-identical; the GLM differs only at floating-point rounding (≤ 1.1e-7 relative).
- **Production:** it waits for Halil's yes. The order is the one under "After the checks pass", and the 7 batch-1 MATLAB fits of the fMRIPrep route are moved aside first (Amendment 1).

## Production (Halil, 2026-12-02, about 09:05 EST)
- **Halil's answers:**
  - "Evet, başla": start the RQ2 secondary-ROI chain, sub-60743 first.
  - "float32 kopya": warp a float32 copy of the 0/1 mask, so that the registered 0.2 cut acts as written (SECONDARY_ROI_WARP_CHECK.md, implementation note). Both warp drivers are changed in the same way.
  - "20'sini yeniden kestir": fit all 20 fMRIPrep-route first levels with the compiled SPM.
    - The 7 batch-1 MATLAB fits are moved, not deleted, to `$TOAM/archive/fmriprep_route_l1_matlabR2026a/<sub>/`. That is outside `derivatives`, where no spec `outdir` points.
    - This must happen before the refit, because `sa_first_level.m`, like `toam_first_level.m`, removes an existing `outdir`.
- **Load:** at most 3 TOAM jobs at once on `short.q@adrian`, 1 slot each. The RQ2 warps run first; the fMRIPrep-route smoothing runs alongside them, so that `-tc` limits always add up to 3 or less.

## Production runs (2026-12-02 to 2026-12-03)
- **RQ2 head-mask warps:** 150804 (sub-60743) and 150806 (the other 15), 16/16 rc 0. The warp check and its two fixes are in SECONDARY_ROI_WARP_CHECK.md.
- **fMRIPrep-route smoothing:** 150805, 13/13 rc 0 (batch 2: 12, batch 3: 1). Each participant has its 3 `s6` runs; the unsmoothed uncompressed copies were deleted by `sa_prep_smooth.sge`.
- **fMRIPrep-route first levels**, all with the compiled SPM:
  - 150807: batch 1 refit, 7/7 rc 0;
  - 150811: batches 2 and 3, 13/13 rc 0 (`results/glm_specs_fmriprep/list_batch23.txt`).
  - Before 150811, each spec was checked to have exactly one `s6` scan and one `rp_fmriprep_*.txt` per session and no existing output folder.
  - After it, all 20 have `SPM.mat`, `mask.nii`, `contrasts.tsv` and every listed contrast image. Eligible: H3r 18, H3a 13, as in the SPM route.
- **Order kept:** no fMRIPrep-route GLM value was read until all 20 fits were done. The archived MATLAB batch-1 fits (`archive/fmriprep_route_l1_matlabR2026a/`) have still not been read.
- **Load:** TOAM never had more than 3 one-slot jobs at once on `short.q@adrian`.
