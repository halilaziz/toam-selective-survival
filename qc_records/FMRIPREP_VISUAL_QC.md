# fMRIPrep route: visual check of the report figures (post hoc)

## Why this check exists, and what it can and cannot do
- **Requested by Halil on 2026-12-03, after the RQ3 fMRIPrep-route results had been computed and read** (05:45 EST). The check is therefore not blind to the results.
- **The registered QC rule** (OSF 10.17605/OSF.IO/58Q3C, "Exclusions and quality control"): "Before any GLM is fitted, each participant's normalised mean EPI is overlaid on the MNI template and on the participant's normalised T1 image. Participants whose hippocampal region is visibly misaligned are excluded, and the images and decisions are archived."
  - It was applied to the SPM route on 2026-11-21 ([QC_DECISIONS.md](QC_DECISIONS.md)).
  - For the fMRIPrep route it was not applied before the first levels. On 2026-11-29 the 20 HTML reports were checked only for "No errors to report".
  - The registered section "Robustness: fMRIPrep pipeline" contains no QC or exclusion rule of its own.
- **What may follow from this check.** Flags are recorded, and that is all.
  - Nothing is rerun, refitted or excluded because of it.
  - The ROI table is not opened to interpret a flag.
  - Any exclusion would be a deviation from the registered plan and is Halil's decision.
- **Not the registered check.** This pass looks at fMRIPrep's own report figures, which show the EPI in its native grid and the T1w in MNI space. It does not reproduce the registered overlay of the normalised mean EPI.

## Facts recorded before any rating (from the 80 `desc-summary_bold.html` files)
- All 80 runs report "Susceptibility distortion correction: None".
- Phase encoding is anterior–posterior in all 80.
- Registration in all 80 is "FreeSurfer bbregister (boundary-based registration, BBR) - 6 dof".
- No HTML file in the figures folders contains "fallback", "rejected" or "fail".
- **EPI grid:** 210 × 210 × 96 at 1.105 × 1.105 × 1.1 mm, so the field of view is 232 × 232 × 105.6 mm. The superior–inferior coverage is short, so the cerebellum and vertex can be cut off.
- **Runs in the GLM.** All 20 GLM specs model 3 runs: ses-1 forgetexp (learning), ses-1 retrieval (30 min) and ses-2 forgetexp (24 h). The consolidation run is not modelled, so 60 of the 80 coregistrations feed the GLM.

## Figures in scope
All 20 participants, from `derivatives/fmriprep-25.2.7/sub-*/figures/` on milner, copied read-only:
- `desc-coreg_bold.svg`: BOLD-to-T1w coregistration, 4 runs each, 80 in total;
- `space-MNI152NLin2009cAsym_T1w.svg`: T1w-to-template normalisation, 20;
- `dseg.svg`: brain mask and tissue segmentation, 20. It feeds the GM and WM probability maps used in the explicit GLM mask.

**Not reviewed in this pass:**
- `desc-reconall` (surfaces). bbregister uses the white surface, so the coregistration outcome is judged directly instead.
- Carpet plots, CompCor variance, confound correlations and `desc-rois`. They do not enter this GLM, which uses only the six motion parameters.

**Seen before this rubric was written,** to learn the layout:
- sub-60100 ses-1 consolidation coreg (both layers);
- sub-60100 normalisation (both layers);
- template layers of sub-68576 and sub-63062, numerically only.

## How the figures are shown
- **The originals are flicker SVGs** with a background and a foreground layer.
  - They are rendered with rsvg-convert 2.60.0 from copies in the session scratchpad. Nothing on milner is changed.
  - Layer contents, read from the files: in fMRIPrep's `SimpleBeforeAfter` the background ("fixed") layer is the "after" image and the foreground is the "before" image.
- **Coregistration.**
  - The background layer is shown: the EPI reference in its own grid. fMRIPrep's red contour on it is the T1w white-matter segmentation mapped into the EPI grid.
  - The T1w layer is not shown, because the same contour fits it by construction.
  - Each image has two parts:
    - the full overview of 3 rows × 7 cuts, at about 1 px per mm;
    - a strip of three cuts at about 2–2.5 px per mm: axial cut 5, sagittal cut 3 and coronal cut 5 of 7.
  - The EPI and the contour are rendered separately and then composited, so the real figures and the calibration controls below are built the same way.
- **Normalisation.**
  - The report draws no contours. The static stand-in for its flicker is the participant layer, with the white-matter boundary of the template layer of the same figure drawn on it. Both layers share the same cuts and pixel grid. The boundary is traced by an intensity threshold.
  - Outer outlines are not judged. fMRIPrep masks each layer with the other image's brain mask, so both outlines are the same masks by construction.
  - Layout: overview plus the same three-cut strip.
- **Segmentation (`dseg`):** rendered as is, overview only.

## Rubric (fixed before any rating)
### Coregistration (EPI layer, red = T1w white-matter boundary)
- **Global alignment** is judged on landmarks that anterior–posterior distortion does not dominate:
  - the lateral ventricles, which are bright in the EPI and should sit inside the periventricular white-matter contour;
  - the midline and interhemispheric fissure;
  - the corpus callosum;
  - dorsal and posterior cortex, where the contour should follow the boundary between dark white matter and brighter grey matter.
- **Expected distortion, recorded separately and not a failure.** No distortion correction was applied, so mismatch or signal loss confined to these areas is expected:
  - ventral frontal and orbitofrontal cortex;
  - anterior and inferior temporal cortex;
  - areas near the sinuses and ear canals.
- **Scale, per figure:**
  - **0 good:** contours follow the landmarks; any mismatch is confined to the expected areas.
  - **1 minor:** local mismatch outside the expected areas of at most about 2 mm, or unusually large distortion in the expected areas.
  - **2 questionable:** a consistent mismatch of about 2–4 mm on the global landmarks in at least one view, or real doubt. This needs a closer look.
  - **3 fail:** a global offset or rotation of about 4–5 mm or more, contours that do not match this brain, or a flip.
- **For every figure, also record:**
  - the location and approximate size in mm of the largest mismatch;
  - image-quality notes: ghosting, dropout outside the expected areas, motion artefact, field-of-view cut-off.

### Normalisation (participant in MNI, red = template white-matter boundary)
- **Landmarks:** lateral and third ventricles, corpus callosum, central sulcus region, brainstem and cerebellum, overall brain extent.
- Individual differences in the sulcal pattern are normal and are not a mismatch.
- The 0–3 scale is the same, and so is the record of location and size.

### Segmentation (T1w with brain-mask and tissue contours)
- **The brain mask** should enclose the whole brain without large pieces of dura, sinus or skull, and without missing brain. Typical MP2RAGE problems are background noise, dura and the sagittal sinus.
- **Tissue boundaries** should be plausible.
- The 0–3 scale is the same, with a location for anything rated 1 or higher.

## Calibration and reading
- **Three doctored coregistration figures** are mixed in without labels:
  - contours shifted about 2 mm;
  - contours shifted about 5 mm;
  - one participant's contours on another participant's EPI.
- **Readers.** Four independent reader agents, the same model as the main session.
  - Each gets 5 participants' figures and all 3 controls, in random order under neutral codes, with a neutral brief: this rubric, no results and no expectation.
  - Each returns one row per figure.
- **Re-reading by the main session:** every rating of 2 or 3, all controls, and a random sample of figures rated 0–1.
- **Detection floor.** Any control a reader misses is reported as that reader's detection floor.
