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

## Results (2026-12-03, written after all ratings)
The rubric above was committed (ec86f1b, 09:06 EST) before any figure was rated, and it is unchanged.

**Tables:**
- [fmriprep_visual_ratings.tsv](fmriprep_visual_ratings.tsv): 132 rows. This is every reader rating joined to the key: participant, run, whether the run is in the GLM, and control type.
- [fmriprep_visual_reread.tsv](fmriprep_visual_reread.tsv): the main session's re-reads.

**Images** (Mac, git-ignored), all in `qc/fmriprep_visual/`:
- named sheets, in `coreg/`, `norm/` and `dseg/`;
- calibration controls, in `controls/`;
- re-read montages, in `reread/`.

**Builder:** `code/analysis/tools/qc_fmriprep_visual/` (`fpqc_build.py`, seed 20261203).

### How the reading went
- **Readers.** Four reader agents (Claude Opus 5.5, the model of the main session) each rated 33 coded images: 5 participants, plus 3 controls and 3 real figures taken from another reader's set.
  - They took 20–62 minutes each.
  - All 4 × 33 rows came back complete.
- **Reader 1** reported that coregistration figures from the same session share cut coordinates, so a reader can tell which figures belong together. It says it did not use this for any rating. This is a weakness of the blinding.
- **Readers 1 and 4** measured pixel offsets with short Python snippets. Reader 1 created helper files in the scratchpad and deleted them.
- **Reader 4** opened one image in the app's browser pane. The main session closed that tab afterwards.

### Rendering defect found and fixed
- **The defect.** Five `dseg` SVGs (sub-62038, sub-65399, sub-66287, sub-66376, sub-67475) each contain one `<image>` with a height but no width.
  - Browsers size such an image from the raster's aspect ratio (SVG 2). librsvg 2.60 draws nothing, so one sagittal cut showed contours on black in those five reader images.
  - The figures are intact, so a browser shows the report correctly; the defect is in this pass's rendering.
- **Readers.** Every reader who received one of these figures noted the blank cut. One rated it 2.
- **The fix.**
  - The builder now adds width = height × raster aspect.
  - The five named sheets were rebuilt.
  - The main session read the five repaired cuts. In each, the mask encloses the cerebrum and cerebellum and the tissue boundaries are plausible: rating 0.
- No coregistration or normalisation SVG has this defect.

### Calibration: what the readers detected
| Control (one per reader) | Reader 1 | Reader 2 | Reader 3 | Reader 4 | Detected (rating ≥ 2) |
|---|---|---|---|---|---|
| Another participant's contours | 3 | 3 | 3 | 2 | 4/4 |
| Rigid shift 5 mm (3.5 mm LR + 3.5 mm SI) | 3 | **1** | 3 | 3 | 3/4 |
| Rigid shift 2 mm (1.4 mm LR + 1.4 mm SI) | 2 | **0** | **0** | 2 | 2/4 |

- **The 2-mm shift** was caught only by readers 1 and 4, the two that measured pixel offsets.
  - Reader 1 also compared its control with sibling runs of the same participant.
  - Reader 1 gave a partly wrong direction: up and forward, when the shift was up and to the right.
  - Plain looking did not catch 2 mm.
- **The 5-mm shifts.** The three readers who caught one gave the right direction and about the right size.
- **Reader 2** rated the 5-mm control 1 and put it down to the occipital pole. Because of this, the main session re-read all 20 real coregistration figures in reader 2's set (below).
- **The main session looked at that control itself.** The participant has small ventricles.
  - Side by side with the real figure the 5-mm offset is obvious (`reread/M_shift5_vs_real_62015.png`). On its own it shows only on a careful look.
  - So for small-ventricle brains the practical floor approaches 5 mm, and the main session's strip-only re-read of that set has the same limit.
- **Detection floor.** In these figures a mismatch of about 2 mm is at the edge of what can be seen: placed side by side with the real figure, the 2-mm control is visible but subtle (`reread/M_shift2_vs_real.png`). About 5 mm was detected by 3 of 4 readers, and a wrong-participant mapping by all 4.

### Ratings of the real figures
| Figures | 0 | 1 | 2 | 3 |
|---|---|---|---|---|
| Coregistration, all 80 runs | 68 | 12 | 0 | 0 |
| Coregistration, the 60 runs in the GLM | 51 | 9 | 0 | 0 |
| Normalisation, 20 | 20 | 0 | 0 | 0 |
| Segmentation, 20 | 19 | 0 | 1 (rendering defect; 0 after repair) | 0 |

**The twelve coregistration figures rated 1** all have mismatch at the ends of the anterior–posterior phase-encode axis:
- **Nine, from reader 2:** the white-matter contour reaches the outer edge of the occipital pole, about 2 mm (sub-62015 × 3, sub-65037 × 1, sub-65399 × 4, sub-66287 × 1).
- **Three, from reader 4:** the contour sits 2–3 mm above the frontal-horn CSF at the front of the ventricle roof only, while the posterior roof and midline are aligned. These are all three modelled runs of sub-62150.

**Expected distortion** was seen in every coregistration figure: the frontal pole and orbitofrontal cortex are compressed along the anterior–posterior axis, with signal loss. Reader 1 estimated about 3–7 mm. This is expected, because no distortion correction was applied.

### Main-session re-read
Montages of the zoom strips are in `qc/fmriprep_visual/reread/`. The main session re-read:
- all 20 real coregistration figures of reader 2 (M1–M5);
- reader 4's three figures rated 1, plus one random clean figure (M6);
- two random clean figures each from readers 1 and 3 (M7);
- the five repaired segmentation cuts.

**Findings:**
- No figure shows misalignment on the global landmarks (ventricles, callosal roof, midline, dorsal cortex).
- Mismatch is confined to the frontal pole, the front of the frontal horn and the occipital pole, which fits phase-encode distortion and not a rigid offset.
- The main session rated none of the figures it re-read above 1.
  - Where it differed from a reader, it rated lower: 0 for two of reader 2's 1s.
  - For sub-62150 it also reads 1, as distortion.
  - The tenth "1" in reader 2's file is its 5-mm control, which is not counted among the real figures.

### Conclusion and limits
- **Nothing was flagged:** no real figure is rated 2 or 3 after the re-read. Nothing is rerun or excluded, and the RQ3 numbers stand as computed.
- **Post hoc.** This check was done after the RQ3 results had been read.
- **Not the registered check.** The registered overlay of the normalised mean EPI, with the hippocampal region as its criterion, has still not been done for the fMRIPrep route. Whether to run it is Halil's decision.
- **Resolution.** Rigid offsets of about 2 mm are not reliably visible in these figures, and 1 of 4 readers missed 5 mm (its set was then re-read). Local distortion of a few mm at the frontal and occipital ends is present in every run, and these figures cannot rule it out elsewhere.
- **Coverage.**
  - Only three cuts per figure were shown at higher resolution.
  - Segmentation was judged from the overview only.
  - Normalisation was judged against a template white-matter boundary traced by threshold.
  - Surfaces, carpet plots and CompCor figures were not reviewed.

### Added after review (same day, before the report to Halil)
- **Overview resolution.** The protocol above says about 1 px/mm. The sheets were built at about 0.8 px/mm (overview width 1300 px), and the readers were told 0.8.
- **Normalisation and segmentation had no controls.**
  - Reader 2's five normalisation and five segmentation figures were read only by reader 2. The main session therefore viewed them as reduced-resolution overviews (`reread/R2set_norm.png`, `reread/R2set_dseg.png`).
  - No gross failure was seen. At that resolution, small errors cannot be seen.
- **Limits of the main session's re-read:**
  - only the three zoomed cuts per coregistration run were re-read;
  - it was not blind to participant or control;
  - its own detection was not tested against a hidden control.
- **Blinding check.** The four reader transcripts were searched for any mention of the answer key, the named sheets, the SVG copies, the merged tables or another reader's folder: 0 hits each. Each reader opened only its own folder.
- **Cost.** About 1.61 M subagent tokens for the four readers (246 k, 338 k, 422 k and 607 k).
- **Relevance of the distortion.** Neither route corrects static susceptibility distortion.
  - The registered SPM12 steps list realignment, coregistration and normalisation, with no field-map step.
  - The authors' `realign.m` runs SPM Realign (estimate and reslice), not Realign & Unwarp. The section header in `smallFOV_preprocessing_1.m` says "Realign & Unwarp", but the code does not unwarp. The agreement between the two routes therefore says nothing about the phase-encode distortion seen here.
