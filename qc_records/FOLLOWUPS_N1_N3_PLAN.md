# Unregistered follow-ups N1–N3: specification before running

- **Written** 2026-12-20, 13:10 EST.
- **Status.** Exploratory and unregistered: not part of OSF 58q3c. Nothing here changes a registered result, a Table 3 decision or a deviation. Every output is labelled "unregistered follow-up".
- **Origin.**
  - The three follow-ups are N1–N3 of `manuscript/PROPOSAL_causal_DAG_v1.md` §3f.
  - On 2026-12-19 Halil chose "write a plan, then run". Under that choice this file is committed before any of the quantities below is computed.

## Already read at this point
- **Registered RQ2 group results, both ROIs:**
  - primary, field-of-view spheres (`results/rq2_spm_fov/`): H2r mean 1.271 (n 15, d_z 1.00), H2a 1.342 (n 14, d_z 0.75), H2b −0.238 (n 13, d_z −0.15), composition share −0.06 [−0.40, 0.43];
  - secondary, hippocampal head (`results/rq2_spm_head/`): H2r 0.198, H2a 0.214, H2b −0.52.
- **Per-participant trial counts** by class and test (spec JSON), and from them the eligibility and the weights below.
- **Geometry only, no contrast or beta value:** beta header labels, `mask.nii`, volume 1 of the normalised retrieval runs, and the SPM12 tissue template. From these, white-matter voxel counts were taken at several settings (template WM ≥ 0.9 or ≥ 0.95; 3–6 mm from grey matter; with and without |x| ≥ 20 mm; with and without the eroded field of view). The definition fixed below is the last one counted.
- **What the registered means already imply (so N1 and N2 are not blind):**
  - D = mean H2r − mean H2a ≈ 1.27 − 1.34 = −0.07. These means are over different participants (15 and 14).
  - The leaving bracket defined below is roughly w̄_FO × mean H2b − D ≈ 0.39 × (−0.24) + 0.07 ≈ −0.02.
  - For the head ROI the same arithmetic gives D ≈ −0.02 and a leaving bracket ≈ −0.19.
  - In the 13 participants eligible for all three registered contrasts, the per-participant leaving bracket could be computed from the registered CSV. It was not.
- **Not yet computed:**
  - any per-participant D or bracket value;
  - the unweighted leaving contrast;
  - any white-matter value;
  - any value rebuilt from betas.

## The identity behind N1 and N2
- **The identity.** For every participant, voxel and ROI:

  H2r − H2a = (cg24_all − cg24_SG) − (cg30_all − cg30_SG) = ENT − LEAV.

  It holds because the ROI mean is linear and every contrast uses the same voxel set.
- **The terms.** cg_all is the registered count-weighted all-items regressor (`glm_spec._all_items`).
  - In all 16 participants the included guess parts are SG and FO at 24 h, and SG and other at 30 min. There are no "other" guess items at 24 h.
  - So ENT = w_FO × (FO24 − SG24), the entering bracket, with w_FO = n_FO24 / n_cg24_all. In the S14 sample defined below, w_FO ranges 0.18–0.74 (median 0.39).
  - And LEAV = v_L × (L30 − SG30), the leaving bracket, where L30 is the 30-min "other" part: items guessed at 30 min that are not guessed at 24 h. v_L = n_L30 / n_cg30_all ranges 0–0.53 in S14 (median 0.17).
- **Why the weighted form is used for N1.**
  - N1 as first written (the unweighted L30 − SG30) meets the registered four-trial rule in only 4 participants: sub-65837, sub-68227, sub-68766 and sub-69606.
  - The weighted bracket uses the registered all-items regressor. It is eligible whenever cg30_SG ≥ 4, so it covers the same 14 participants as H2a.
  - It is also the quantity that enters H2r: leaving parts with 1–3 trials enter H2r with their count weight, and enter the bracket the same way.

## Estimands
- **N2, same participants.** D = H2r − H2a per participant in S14, together with H2r and H2a in S14 and the composition share in S14.
  - The registered share took each mean over a different participant set.
- **N1, brackets.** ENT and LEAV per participant in S14, with D = ENT − LEAV.
  - The unweighted L30 − SG30 is listed for the 4 participants above, as description only.
- **N3, white-matter negative control.** The registered H2r, H2a and H2b contrast images, averaged over the white-matter control ROI defined below.

## Samples
- **S14.** Participants with cg24_SG ≥ 4 and cg30_SG ≥ 4 (H2a-eligible). That is the 16 minus sub-63158 and sub-62954.
  - Both brackets meet the registered rule in S14, because the all-items count is at least the SG count.
  - sub-64911 has no leaving items. Its LEAV is exactly 0 (no weight), and it stays in.
- **N3.** The registered eligibility per contrast: H2r 15, H2a 14, H2b 13.
- **Coverage, as registered:**
  - field-of-view spheres: missing if a sphere keeps no voxel;
  - head ROI: the 50% rule (all 16 pass);
  - white-matter ROI: at least 1,000 kept voxels.

## ROIs
- **Primary.** The field-of-view-restricted spheres (`tools/roi_fov.py`: 6-mm spheres at the published peaks, voxels inside both retrieval runs' fields of view, spheres averaged).
- **Secondary.** The hippocampal-head ROI (`tools/roi_anat.py`).
- **White-matter control ROI (N3)**, per participant, on the 0.8-mm contrast grid:
  1. SPM12 template `tools/spm12/tpm/TPM.nii`, grey matter (volume 1) and white matter (volume 2), resampled to the grid by trilinear interpolation.
  2. White matter ≥ 0.9.
  3. At least 6 mm (Euclidean, in mm) from any voxel with grey matter ≥ 0.5. 6 mm is the smoothing FWHM.
  4. |x| ≥ 20 mm, which excludes the brainstem and the midline.
  5. At least 6 mm inside the joint field of view of both retrieval runs (volume 1 of `wra*` non-zero, as in `roi_fov.py`). This keeps the ROI away from slab edges, where the smoothing mixes in zeros and where slab position differs between sessions.
  6. Inside the participant's analysis mask (`mask.nii`).
  - **Counted (geometry only):** 1,301–7,135 voxels per participant (median 4,493). No voxel lies below z = −30, and none in the cerebellum (z < −25 and y < −40).
  - The masks are written once, and their sha256 is recorded in this file before any contrast value is read.
  - **Known limits:**
    - it is a template mask, not the participant's own segmentation;
    - white matter carries a small task response of its own;
    - some smoothed grey-matter signal remains at 6 mm.

## Gates (each must pass before any value is used)
- **G0, labels.** Done 2026-12-20, outcome-free, passed. In all 16 participants, every (session, condition) in the spec weights matches exactly one beta label `Sn(k) <name>*bf(1)`. The " 2" suffix of the 24-h names is included, and k is taken from the spec, never assumed.
- **G1, reconstruction.** H2r, H2a and H2b are rebuilt from the betas with the spec weights. In every eligible participant they must match the stored contrast images (via `contrasts.tsv`): the same finite-voxel pattern, and max |Δ| ≤ 1e-4 × max(1, max |con|).
- **G2, ROI agreement.**
  - The beta-derived ROI values of H2r, H2a and H2b must equal the registered CSVs (`rq2_spm_fov`, `rq2_spm_head`) within 1e-5.
  - In the 13 participants eligible for all three, the beta-derived LEAV must equal w_FO × H2b − (H2r − H2a) computed from those CSVs, within 1e-5.
- **G3, identity.** |D − (ENT − LEAV)| ≤ 1e-8 per participant in S14, for both ROIs.
- **G4, white-matter size.** At least 1,000 kept voxels per participant.
- **If a gate fails:** stop, interpret nothing, and record the failure and its cause here first.

## Statistics
- All exploratory and two-sided, without multiplicity correction or decision rules.
- **For each quantity:**
  - n, mean (raw contrast units) and SD;
  - the 95% t-interval of the mean;
  - d_z, with a 95% CI from the noncentral t (`stats.dz_ci`);
  - the two-sided p.
- **N2, in addition:**
  - H2r and H2a in S14;
  - the composition share 1 − mean(H2a)/mean(H2r) in S14, with the registered percentile bootstrap (`h2h3.composition_share`: 10,000 resamples of participants, seed 20261112, pairs kept).
- **N3, in addition:**
  - the hippocampal mean of the same contrast in the same participants (registered primary values);
  - the paired difference hippocampus − white matter. It is descriptive only, because it assumes additive equi-confounding.
- **Scale.** Comparisons between regions use raw contrast units, never d_z. A d_z from a mean over thousands of voxels is not comparable with one from a 6-mm sphere.

## Reading rules, fixed now
- **N2.**
  - The 95% CI of D, in raw units and as a fraction of mean H2r in S14, is the range of composition contributions compatible with the data in the same participants.
  - If the CI excludes 0, composition is reported as detectable, with its sign. If it includes 0, it is reported as not detectable, with the compatible range.
- **N1.**
  - If D's CI includes 0 while ENT and LEAV both have CIs excluding 0 with the same sign, the reading is "composition present but cancelling".
  - If both bracket CIs include 0, the reading is "neither bracket detectable".
  - The unweighted contrast (n = 4) gets no test and no reading.
- **N3.** Read on the raw scale, against the hippocampal mean in the same participants:
  - **(a) CI excludes 0, same sign as the hippocampal effect.** The session contrast is not specific to grey matter. The hippocampal RQ2 effect cannot be read as a hippocampal trace change without a further control. The BRM paper reports this as a failed negative control.
  - **(b) CI includes 0.** No additive non-neural session component is detected.
    - The upper CI bound as a fraction of the hippocampal mean is the largest such component compatible with the white-matter data. This holds only if the component would be equal in white matter and hippocampus, which cannot be tested here.
    - This is necessary, not sufficient. White matter cannot show multiplicative (gain) differences between sessions, because its task response is near zero.
  - **(c) CI excludes 0 with the opposite sign.** Reported, with no adjustment.
  - **Precision.** With n = 13–15, the d_z CI half-width is about 0.55, so only large components can be excluded.

## Not done
- No change to registered results or decisions.
- No other ROI, threshold, trial minimum or white-matter definition, unless it is written here first with a date.
- No subtraction-"corrected" effect presented as a result.
- No N4: it needs new first levels.

## Software and run
- **Code.** `code/analysis/tools/followups_n1n3.py`, with subcommands `wmmask` and `extract` (milner) and `group` (Mac). Synthetic tests are in `code/analysis/tests/test_followups_n1n3.py`.
- **milner.**
  - Location: `/analysis/halilaziz/halil/TOAM`.
  - Interpreter: the TOAM `.venv` (Python 3.13.16; nibabel 5.5.0, numpy 2.5.4, pandas 3.1.1, scipy 1.18.1). This is the interpreter of the probes above, not the fMRIPrep container.
  - Load: `nice -n 19`, single-threaded (OMP, OpenBLAS and MKL set to 1), one process, no SGE.
  - Files: registered first-level files (SPM.mat, beta, con) are read only, and nothing is written under `derivatives/`.
  - Outputs go to `results/followups_n1n3/`: `wm_masks/` with its sha256 list, `gates.csv`, `brackets_fov.csv`, `brackets_head.csv`, `wm_values.csv` and logs.
- **Mac.** Group statistics from those CSVs go to `results/followups_n1n3/group_followups.json`. Interpreter: the Mac `.venv` (Python 3.13.15, same package versions).
- **Order:**
  1. this plan, code and tests, committed locally;
  2. `wmmask` on milner, with the mask sha256 recorded here;
  3. `extract`, with gates G1–G4;
  4. `group`;
  5. results recorded in `qc_records/FOLLOWUPS_N1_N3_RESULTS.md`.
- **Commits** stay local until Halil approves a push.

## Reporting
The results are reported as an unregistered follow-up in the TOAM worked example of the Behavior Research Methods paper (supplement), with this file's commit hash and sha256.

## Addendum, 2026-12-20 13:13 EST: white-matter masks written, before any contrast value
- **Run.** `followups_n1n3.py wmmask` on milner, 13:12:01–13:12:35 EST. The tool's sha256 on milner (`5da4c7d9c362…ccc31`) equals the committed one (bc1188b). The modules it imports (`glm_spec`, `roi`, `stats`, `h2h3`, `roi_anat`) have the same sha256 on milner as on the Mac.
- **Counts.** Per participant they are identical to the geometry count above: 1,301–7,135 voxels, median 4,493, smallest sub-64143 (998 left, 303 right).
- **sha256 of the masks** (`results/followups_n1n3/wm_masks/`):

```
abd35e34cbc62849e166f97f580c1adc51c9a63a2fb816aa9381d510284652c1  sub-60743_wmctrl.nii.gz
a60e15424f5abc865ea0307a4901f5c37984cfba0cd25004d282e1dd2b7f2bfa  sub-62954_wmctrl.nii.gz
6229a2c0597e11adbaf402a112fb691d79cc36a2bb93c54b00abc88c2eb3acc5  sub-63071_wmctrl.nii.gz
53663b5ec1485850cf714ac2d70fa7adbfeda39e5ef57d2ef63fc32d666e4de4  sub-63158_wmctrl.nii.gz
39e18fbede42695daad497403d7b272dbfd1bfd9e308a698b7947d77219d2a37  sub-64143_wmctrl.nii.gz
20307f4c203b761528746d23359e3428520d5af196e52e4323ea150ca30e9ac4  sub-64741_wmctrl.nii.gz
fb04a4312249cee73346f26c1a1401e559f252f9e176227d37869324d07a4c75  sub-64763_wmctrl.nii.gz
062060223cc490239ae75211f5c174c38fd5da542665626ed906975b46640152  sub-64911_wmctrl.nii.gz
bdc5f400493d3eb98e3fee6b33891b1bf6fe6772359ba8b3dd18f6b71efa0fd2  sub-65837_wmctrl.nii.gz
865fdb8eb5604410afc703748b16abbae2fc3cbb7b1bf023288dd0a0fed55b8a  sub-66299_wmctrl.nii.gz
b32b9951d53e147507cbf42807146db6a7e7afede610dd5c3d60919615e42038  sub-67400_wmctrl.nii.gz
a3c8eb8a9c86292ab94abedc34b768728f62b9da9d6c890a7c912149689f694e  sub-68227_wmctrl.nii.gz
05bca9df608ce0721662b7b9ca76624341d37db8034fb74a14bb9dd7a143b538  sub-68766_wmctrl.nii.gz
16c8c35e947215fbd5f1b2774a24cf575b3b9dbae1a9ed2051afce308eb882c5  sub-69313_wmctrl.nii.gz
1b84ad486fbe0add01908be6dc5698f72c70fef2b7899f096cca70d2a758975a  sub-69606_wmctrl.nii.gz
82abb48d4b2157a09f36cf10eb34ca2ca1ee245711d707cea5e0247cbe3031a6  sub-69632_wmctrl.nii.gz
```
