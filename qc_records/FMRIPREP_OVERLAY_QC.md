# Registered QC overlay, applied post hoc to the fMRIPrep route of RQ3

The protocol below was fixed on 2026-12-07, before any overlay of the fMRIPrep route was made; the time of its commit is the record. Results are added under "Results" after the images have been looked at. The protocol is not edited afterwards: corrections go into a dated note at the end.

## Rule
OSF registration 10.17605/OSF.IO/58Q3C, Part 5: "Before any GLM is fitted, each participant's normalised mean EPI is overlaid on the MNI template and on the participant's normalised T1 image. Participants whose hippocampal region is visibly misaligned are excluded, and the images and decisions are archived."

## Why it is done now, and what is already known
- On 2026-11-21 the rule was applied to the SPM12 route (`QC_DECISIONS.md`). It was never applied to the fMRIPrep route.
  - The registration's section on the fMRIPrep pipeline names no QC step.
  - The registration does not say whether the Part 5 rule applies to each pipeline.
- On 2026-12-03 Halil was asked whether to run the check now or to record its absence as a deviation. On 2026-12-07 he answered "devam edebilir misin", read here as "run it". If he prefers to record the deviation only, no image is made.
- The check is post hoc. Running it now is itself a deviation from "before any GLM is fitted", so a deviation entry is owed either way (proposed row below).
- What the rater (Claude, main session) already knows:
  - The RQ3 group results of both routes. On 2026-12-03 the fMRIPrep route gave H3r d_z 0.64 (n 18) and H3a d_z 0.50 (n 13), and the registered agreement criterion was met.
  - The descriptive per-participant comparison of the two routes: r 0.88 and 0.91, with the same sign in every eligible participant. The rater also knows which two participants are ineligible.
  - The outcome of the visual QC of the fMRIPrep report figures (`FMRIPREP_VISUAL_QC.md`): no figure was rated 2 or 3. There is uncorrected distortion at the phase-encode ends; the frontal pole and orbitofrontal cortex are compressed.
- The per-participant contrast values (`results/rq3_fmriprep/roi_values_wb_fmriprep.csv`) are not opened during this check.

## Images
- **Script:** `code/analysis/fmriprep_route/qc_overlays_fmriprep.py`. It is the sibling of `code/analysis/tools/qc_overlays.py` (SPM route), with the same cuts, zoom, peaks and contour levels. It makes one sheet per participant and one row per modelled run.
- **Runs:** learning (ses-1 forgetexp), 30-min test (ses-1 retrieval) and 24-h test (ses-2 forgetexp). The SPM-route sheets showed only the two test runs and covered the learning run with the coregistration check. Here the learning run is added to the sheet.
- **Background:** the mean of the first 20 volumes of fMRIPrep's unsmoothed `space-MNI152NLin2009cAsym_desc-preproc_bold`, scaled to its 2nd–98th percentile inside the field of view.
- **Red contour:** grey matter (p = 0.5) of the template that fMRIPrep normalised to, TemplateFlow `tpl-MNI152NLin2009cAsym_res-01_label-GM_probseg`. It is not SPM's TPM.
- **Cyan contour:** the participant's grey matter (p = 0.5) from fMRIPrep's anatomical outputs in the same space (`label-GM_probseg`). fMRIPrep has one anatomical reference per participant; the SPM route used the T1 of the same session.
- **Yellow markers:** the published peaks, left (−27, −16, −14) and right (39, −22, −12). A marker is filled when its peak lies in the cut and open when it is projected onto it.
- **Cuts:** sagittal x = −27 and x = 39, and coronal y = −19, zoomed as in the SPM route.
- **Numbers per run,** as in the SPM route:
  - the share of the EPI coverage that lies inside the template (grey-matter probability > 0.05);
  - the Dice of participant versus template grey matter inside the coverage. Dice checks the T1 normalisation, not the EPI-to-T1 coregistration, so it is not used as evidence (`QC_DECISIONS.md`).
- **Template file:** read from `$TOAM/tmp/templateflow`, which was prefetched before the registration. If the file is missing or empty, the script stops: fetching it would be a download and needs Halil's OK.
- **Archive:**
  - the images go to `$TOAM/results/qc_overlays_fmriprep/` on milner and are copied to `qc/prereg_qc_fmriprep/` on the Mac (not tracked);
  - an input list goes next to the images, with the size of every file read and the SHA-256 of the template and anatomical files.

## Decisions
- **Rater:** Claude (main session), as on 2026-11-21. The rater is not blind.
- **Threshold:** to keep the 2026-11-21 threshold, each new sheet is viewed beside the same participant's SPM-route sheet (`qc/prereg_qc_v2/wb/`). They are the same 20 people and the same cuts, and all 20 were included on 2026-11-21.
- **Classes per participant:**
  - **include:** the EPI's medial-temporal anatomy (temporal horn, hippocampal outline, brain edge) follows both contours at both peaks and in the coronal view, as on the SPM-route sheets of 2026-11-21.
  - **borderline:** a medial-temporal displacement larger than any on those sheets, but not clearly a misalignment.
  - **exclude:** the hippocampal region is visibly misaligned.
- **Only the hippocampal region decides.** Mismatch at the frontal pole, orbitofrontal cortex or occipital pole is the known uncorrected distortion. It is described, not counted.
- **Consequences:**
  - Borderline and exclude go to Halil with the images. Nothing is excluded, re-estimated or rerun without his OK.
  - If he excludes anyone, H3r and H3a of the fMRIPrep route are re-estimated without them. Both versions are reported, with the timing stated.
  - If every participant is included, the registered numbers stand unchanged.

## Sensitivity limit
This check finds gross misplacement only. The visual QC of the same data's coregistration figures (`FMRIPREP_VISUAL_QC.md`) used hidden controls, which were caught as follows:
- a swapped participant: 4/4;
- a 5-mm shift: 3/4;
- a 2-mm shift: 2/4, only by readers who measured pixels.

A pass here therefore cannot certify alignment to about 2 mm.

## Proposed row for the deviations table (manuscript Table 4; not entered there yet)
| Item | Plan | What was done | Reason and consequence |
|---|---|---|---|
| Quality-control overlay for the fMRIPrep route | Part 5: the overlay is made before any GLM is fitted. The section on the fMRIPrep pipeline names no QC step | The same overlay, made for the fMRIPrep route's MNI-space EPI after its RQ3 results had been read | [to be completed with the result] |

## Status
- **2026-12-07:** protocol committed. The images cannot be made yet. `/analysis` has not been mounted on milner since its reboot at 11:04 EST today, and only the admins can fix this.
- **When `/analysis` is back:** a pre-flight check runs first. It confirms 20 participants, 60 BOLD files with non-zero size, and the template and anatomical files. The images are made only after it passes.

## Results
(added after the images have been looked at)
