# RQ2 secondary ROI: check of the warp (plan step 4), fixed before computing

- **Written** 2026-11-29, 02:40 EST. No warped head mask exists yet: `derivatives/anat_roi/<sub>/` holds no `wHPhead_T1.nii` or `bwHPhead_T1.nii` for any of the 16 participants (checked 02:39 EST). The MATLAB licence servers are down, so the warp has not run.
- **Scope.** This file adds a check to step 4 of [SECONDARY_ROI_PLAN.md](SECONDARY_ROI_PLAN.md) (2026-11-22), which stays unchanged.
  - It is a pipeline check, not an inclusion rule. A failed gate stops the batch for inspection.
  - No participant is excluded by this check. Inclusion stays with the registered 50% field-of-view rule (`tools/roi_anat.py`).
- **Code.** `code/analysis/anat_roi/check_head_roi_mni.py` (sha256 `09b29223…a6aab`) and `code/analysis/tests/test_head_roi_check.py` (sha256 `ddac2419…a336`). The two files on milner are identical to the local ones.

## Gates (all must hold, per participant; hemisphere = world x < 0 or x > 0)
| Gate | Rule |
|---|---|
| G1 grid | `bwHPhead_T1.nii` has the shape and affine (tolerance 1e-4) of the participant's first-level contrast images. Only the contrast header is read, never its data. |
| G2 binary | Values are 0 and 1 only, and each hemisphere has at least one voxel. |
| G3 midline | No mask voxel lies within 5 mm of x = 0. |
| G4 anatomy | Per hemisphere, ≥ 50% of the mask voxels lie inside the same-side hippocampus of SPM12's Neuromorphometrics atlas (`tools/spm12/tpm/labels_Neuromorphometrics.nii`; labels 47 right and 48 left, read from its XML), dilated by 2 mm. The label goes onto the mask grid by nearest neighbour; a voxel counts as inside the dilation if its centre is within 2 mm of a label voxel centre. |
| G5 anterior | Per hemisphere, the mask's y-centroid lies in the anterior half of that label's y-extent (2nd to 98th percentile of the label's voxel y-coordinates). |
| G6 volume | Per hemisphere, MNI volume / native volume (`lh/rh.HPhead_T1.nii`) is between 0.25 and 4. Gross failures only: the `i1 > 0.2` threshold and MNI scaling make the ratio differ from 1. |

**Reported, not gated:**
- the share of the mask inside the undilated label;
- the centroids;
- the y position along the label (0 = posterior end, 1 = anterior end);
- the volumes;
- the overlap with the primary ROI's 6-mm spheres;
- the range of the continuous `wHPhead_T1.nii`.

**Flag, not a gate (column `attention`):** a hemisphere is flagged if less than 70% of it lies inside the dilated label, or its y position is below 0.6. Flagged hemispheres get a closer look.

**Overlay (one PNG per participant):**
- the mask contour (yellow) and the atlas hippocampus (cyan) over the participant's normalised session-1 grey matter (`wrfc1*`);
- the primary-ROI spheres (magenta);
- sagittal, coronal and axial slices through each hemisphere's centroid.

Every PNG is looked at.

## Procedure
1. Warp one participant: `head_roi.sge` without `MASK_ONLY`, line 1 of `results/anat_roi/participants.txt` (sub-60743).
2. Run `check_head_roi_mni.py <TOAM> <TOAM>/results/anat_roi/mni_check sub-60743`. It must exit 0, and the PNG must show the mask in the hippocampal head.
3. Warp the other 15 (`-tc 3`). Run the check on all 16; every participant must pass, and every PNG is looked at.
4. If a gate fails, stop: no `roi_anat.py` until the cause is found and recorded here.

## Self-test (2026-11-29 02:38 EST, milner, before any warped mask)
`check_head_roi_mni.py --atlas-selftest` builds pseudo-masks from the atlas on the real contrast grid. The grid comes from the header of sub-60743's `con_0001.nii`: 226 × 271 × 226 voxels of 0.8 mm. The pseudo head is the anterior 35% (along y) of each atlas hippocampus. Outputs are in `results/anat_roi/mni_check_selftest/`.

| Case | Expected | Result | Share inside label + 2 mm (L / R) |
|---|---|---|---|
| pseudo head | pass | pass | 1.00 / 1.00 (y position 0.82 / 0.83) |
| shifted 10 mm posterior | report | fail (G4) | 0.52 / 0.44 |
| shifted 10 mm lateral | report | **pass** | 0.50 / 0.57 |
| shifted 10 mm superior | report | fail (G4) | 0.31 / 0.31 |
| shifted 20 mm posterior | fail | fail (G4, G5) | 0.00 / 0.00 |
| shifted 20 mm lateral | fail | fail (G4) | 0.02 / 0.08 |
| shifted 20 mm superior | fail | fail (G4) | 0.00 / 0.00 |
| 3 × 3 × 3 voxels at x = 0 | fail | fail (G3) | |
| right hemisphere empty | fail | fail (G2) | |
| one voxel with value 2 | fail | fail (G2) | |

**Limit.**
- The gates catch displacements of about 2 cm, a crossed midline, an empty hemisphere and non-binary values.
- A 1-cm shift can pass: the lateral case does.
- This is why every PNG is looked at.
- **Mirror image.** A left-right mirror of the bilateral mask would pass every gate and would also look right on the overlay. The safeguard is upstream:
  - the native check of 2026-11-28 (all lh voxels at x < 0 and all rh voxels at x > 0 in scanner space);
  - the header pairing below.
- **Tests:** 16 synthetic tests for this check. One is an end-to-end `run()` on a synthetic TOAM tree with one passing and one failing participant: exit codes 1 and 0, TSV, PNGs. The whole suite is 90/90 on the Mac.

## Where the primary-ROI spheres sit (self-test, atlas only)
| Sphere | Inside atlas hippocampus | Within 2 mm | Inside the pseudo head | Centre y position |
|---|---|---|---|---|
| left (−27, −16, −14) | 59% | 83% | 46% | 0.74 (head) |
| right (39, −22, −12) | 22% | 47% | 0% | 0.51 (body) |

The right sphere is centred at the lateral edge of the hippocampal body, so a correct head mask may barely touch it. Sphere overlap is therefore reported, not gated. This is a description of the published right peak's position, not a result of the secondary ROI.

## Header pairing (checked 2026-11-29)
- For all 16 participants, `msub-*T1w.nii` was written 2–3 min before `y_sub-*T1w.nii` by the same segmentation run, and neither file has changed since. The original T1 was last written 45–50 min earlier, before the segmentation.
- The authors' coregistration (`smallFOV_preprocessing_2.m`) uses the msub T1 as reference. It moves only the mean EPI and the `ra*` runs, never the T1.
- FreeSurfer's `rawavg.mgz` equals the msub T1 for all 16 (2026-11-28). So the native head masks, the msub header and `y_` share one space.

## Engine and an implementation note (2026-12-02, 09:10 EST, before any warped mask exists)
- **Engine.** The warp runs in the compiled SPM12 r7771 on the MATLAB Runtime R2018a (`standalone/sa_warp_head_roi.m`, through `sa_head_roi.sge`). The lab's MATLAB licence servers are down. Equivalence with MATLAB R2026a was shown for Normalise: Write, Smooth and the first-level GLM ([SPM_STANDALONE.md](SPM_STANDALONE.md)): the warps were bit-identical. Halil said yes to start on 2026-12-02.
- **Implementation note (Halil's choice, 2026-12-02).**
  - All 16 native masks `HPhead_T1.nii` are int32, scale factor 1, values 0/1 (FreeSurfer `mri_binarize`).
  - SPM's Normalise: Write keeps the input's storage type (`wskullStripped` kept int16 and its scale factor). So the warped mask would be rounded to 0/1, and the registered `i1 > 0.2` would act like a 0.5 cut.
  - The authors' masks were uint8 with scale factor 1/255, so their 0.2 cut acted on near-continuous values.
  - So that 0.2 acts as written, the warp reads a float32 copy with the same 0/1 values (`float32/HPhead_T1.nii`, removed after the warp). The warped float image keeps its usual name `wHPhead_T1.nii`. Every other setting, and this check, is unchanged.
  - MATLAB twin `anat_roi/warp_head_roi.m`: sha256 `040ef314…77fa8`. Compiled twin `sa_warp_head_roi.m`: `f2497037…8086f`. With comments removed, they differ only in the wrapper lines.
- **Extra report for the first participant.** The compiled SPM has not run imcalc before. `report_binarised.py`, with `bwHPhead_T1.nii` as reference and `wHPhead_T1.nii` as the image binarised at 0.2, is expected to show 0 disagreeing voxels. It is a report, not a gate.

## First participant: G2 failed on SPM's storage format; check corrected (2026-12-02, 09:20 EST)
- **The run.** sub-60743 was warped (job 150804, adrian, rc 0, 45 s): 9,215 voxels, grid 226 × 271 × 226.
- **`check_head_roi_mni.py` exited 1: G2_binary failed. Every other gate passed:**
  - G1 grid;
  - G3 midline;
  - G4 anatomy: 0.94 (L) / 0.96 (R) inside the label + 2 mm;
  - G5 anterior: y position 0.79 / 0.81;
  - G6 volume: MNI/native 1.27 / 1.28.
  - The attention flag was not raised.
- **Cause: a fault in the check.**
  - imcalc writes the 0/1 mask as uint8 with stored values 0 and 255 and scale factor float32(1/255). So "1" reads back as 1.0000000591.
  - G2 tested exact membership in {0, 1}, and its synthetic tests used nibabel's unscaled uint8, so they never met this format.
  - The mask is binary: it has two stored values. The other gates and `roi_anat.py` threshold at > 0.5, so they are not affected.
- **Correction.** G2 now accepts values within 1e-6 of 0 or 1 (`BINARY_ATOL`). That allows only the float32 scale factor; a stored 128 (0.502) still fails. A new test reproduces SPM's storage. Check `c84c58ca…7b62`, tests `95c13ff8…789c`: 17 tests, suite 105/105 on the Mac.
- **Report only:** the compiled SPM's imcalc agrees with `wHPhead_T1.nii > 0.2` (9,215 voxels, 0 disagreeing).
- **The warped image.** `wHPhead_T1.nii` is float32, range −0.43 to 1.48 (4th-degree B-spline ringing on a 0/1 input). It has 9,215 voxels > 0.2 against 8,022 ≥ 0.5, so the registered 0.2 cut keeps 15% more edge voxels than a 0.5 cut would.
- **Next.** Re-run the check for sub-60743 and look at the PNG. Then the other 15.

## Other 15 participants: the check stopped at a participant without contrasts; grid source corrected (2026-12-02, 09:40 EST)
- **Warps.** Job array 150806 (`-tc 1`) ran lines 2–16, all rc 0, 41–93 s each. Masks have 8,069–11,460 voxels. No float32 copy is left behind.
- **Report only:** imcalc equals `wHPhead_T1.nii > 0.2` in all 16 participants (0 disagreeing voxels in total).
- **The check on all 16 stopped at sub-63158**, after 3 passes (sub-60743, sub-62954, sub-63071).
  - G1 takes its grid from the header of the first image listed in the participant's `contrasts.tsv`.
  - sub-63158 has no eligible contrast: H2r, H2a and H2b are all 0 in `contrast_status.tsv`. Its `contrasts.tsv` is empty, so the script found no image. This participant contributes no RQ2 value.
- **Correction.** Without a contrast, the grid now comes from the same first level's `mask.nii`. SPM writes it on the grid of the betas and contrasts, and only its header is read. The gates are unchanged.
  - Check `dd9b615e…eee94`. Tests `2afe2f0c…4997d`: 18 tests (a new one covers this case); suite 106/106 on the Mac.
- **Check on all 16 (09:45 EST): exit 0, 16/16 pass, no attention flag.**
  - G1 grid source: `con_0001.nii` for 15 participants, `mask.nii` for sub-63158.
  - Inside the label + 2 mm: 0.88–1.00. y position: 0.72–0.82. MNI/native volume: 1.27–1.80.
  - Every PNG was looked at. In all 16, the mask lies in the anterior part (head) of the atlas hippocampus on both sides, with no displacement and no midline crossing.
  - The slight spill past the atlas outline is largest in sub-64763 (0.88/0.89) and sub-68766 (L 0.89).
  - The left primary sphere overlaps the top of the left head mask in most participants. The right sphere (x = 39) lies lateral to these slices.
- **Next:** `roi_anat.py`, then `run_toam.py group` (plan steps 5–6), with outputs in `results/rq2_spm_head/`.
