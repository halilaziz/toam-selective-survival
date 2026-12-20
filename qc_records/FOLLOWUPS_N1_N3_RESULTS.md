# Unregistered follow-ups N1–N3: results

- **Written** 2026-12-20, 13:17 EST (commit e646ff0). Wording corrected 13:23 EST; no number changed except one rounding (H2a white-matter p .21 → .20).
- **Status.** Exploratory and unregistered: not part of OSF 58q3c. Nothing here changes a registered result, a Table 3 decision or a deviation.
- **Plan.** `FOLLOWUPS_N1_N3_PLAN.md`, committed before any value was computed (bc1188b). Its addendum records the white-matter mask sha256 before extraction (6c99df3). The plan was followed without change.

## Runs
- **milner** (`/analysis/halilaziz/halil/TOAM`, TOAM `.venv` Python 3.13.16, `nice -n 19`, single-threaded, one process):
  - `wmmask`: 13:12:01–13:12:35 EST;
  - `extract`: 13:13:12–13:15:59 EST.
  - Tool sha256 `5da4c7d9c362…ccc31`, the same as the committed file.
- **Mac.** `group` ran about 13:16 EST (Mac `.venv`, Python 3.13.15).
- **Copies.** The milner outputs were copied to the Mac. The sha256 of all eight output files and of the two registered ROI tables are identical on both machines.
- **Outputs** (`results/followups_n1n3/`, not tracked):

| File | sha256 |
|---|---|
| `group_followups.json` | `db69a2b9d8811661453e0e35644920cfc3599fd6f18e29ba76ad3629ef814467` |
| `brackets_fov.csv` | `3b866f50cdcafadc82ff96933274cd4bc7eb6247647b41bf09fa71450fdac965` |
| `brackets_head.csv` | `fd620c20f2d83d0c21a1563603cca67d675ad2d97c5ed7df92d3dedbe9e62c99` |
| `wm_values.csv` | `eb97599aec85ba70f4212610bb047210417eb0e58d1ee59c63c52185e674078f` |
| `gates.csv` | `a3ebca70b05d8be5da8541e38e8cd24b2d0c961000963b0e35256d108a98aaa6` |

## Gates: all 238 checks passed

| Gate | Checks | Largest value | Limit |
|---|---|---|---|
| G1: contrasts rebuilt from betas = stored contrast images | 42 | max abs Δ 3.8e-6 | 1e-4 × max(1, max abs con): 1.7e-3 to 8.3e-3 |
| G2: rebuilt ROI values = registered CSV values; LEAV = value derived from the CSVs | 110 | 1.0e-8 | 1e-5 |
| G3: D = ENT − LEAV | 28 | 6.7e-16 | 1e-8 |
| G4: white-matter voxels | 58 | smallest 1,301 | ≥ 1,000 |

## N2: H2r and H2a in the same participants (S14, n = 14)

| ROI | H2r mean (d_z) | H2a mean (d_z) | D = H2r − H2a [95% CI] | d_z of D [95% CI], p | D / mean H2r [CI] | Composition share in S14 [bootstrap CI] |
|---|---|---|---|---|---|---|
| Field-of-view spheres (primary) | 1.292 (0.98) | 1.342 (0.75) | −0.049 [−0.533, 0.435] | −0.06 [−0.58, 0.47], .83 | −0.04 [−0.41, 0.34] | −0.04 [−0.39, 0.41] |
| Hippocampal head (secondary) | 0.095 (0.06) | 0.214 (0.11) | −0.119 [−0.733, 0.495] | −0.11 [−0.64, 0.42], .68 | −1.25 [−7.73, 5.22]; unstable, mean H2r near 0 | −1.25 [−10.55, 9.69]; unstable |

**Reading (plan rule).**
- Composition is not detectable in either ROI.
- At the primary ROI, the compatible range is −0.53 to +0.44 contrast units, that is, −41% to +34% of the same participants' mean H2r.
- The registered share (−0.06), computed over different participant sets, becomes −0.04 [−0.39, 0.41] in the same 14 participants.

## N1: entering and leaving brackets (S14, n = 14)

| ROI | ENT = w_FO (FO24 − SG24) [95% CI], d_z, p | LEAV = v_L (L30 − SG30) [95% CI], d_z, p |
|---|---|---|
| Field-of-view spheres | −0.224 [−0.624, 0.177], −0.32, .25 | −0.174 [−0.406, 0.057], −0.43, .13 |
| Hippocampal head | −0.296 [−0.738, 0.147], −0.39, .17 | −0.177 [−0.559, 0.205], −0.27, .34 |

**Reading (plan rule):** neither bracket is detectable; all four CIs include 0.
- **Descriptive.** Both brackets are negative and of similar size, so they partly offset in D = ENT − LEAV. With n = 14 these data cannot tell offsetting brackets from absent ones.
- **sub-64911** has no leaving items; its LEAV is exactly 0.
- **The plan's rough figures.** From registered means over different participant sets, the plan put LEAV at about −0.02 (field-of-view spheres) and −0.19 (head). The same-participant estimates are −0.17 and −0.18.
- **Unweighted L30 − SG30** (n = 4, description only, no test):
  - field-of-view spheres: sub-65837 0.86, sub-68227 −2.49, sub-68766 1.02, sub-69606 −3.49;
  - hippocampal head: −0.83, −2.44, 0.08, −6.21.

## N3: white-matter negative control
The ROI has 1,301–7,135 voxels per participant (median 4,493).

| Contrast | n | White matter [95% CI] | d_z [CI], p | Hippocampus, same participants | WM / hippocampal mean [CI] | Hippocampus − WM (descriptive) [CI], p |
|---|---|---|---|---|---|---|
| H2r | 15 | 0.415 [−0.268, 1.098] | 0.34 [−0.19, 0.85], .21 | 1.271 | 0.33 [−0.21, 0.86] | 0.856 [−0.127, 1.839], .08 |
| H2a | 14 | 0.466 [−0.287, 1.219] | 0.36 [−0.19, 0.89], .20 | 1.342 | 0.35 [−0.21, 0.91] | 0.876 [−0.164, 1.916], .09 |
| H2b | 13 | 0.160 [−0.348, 0.667] | 0.19 [−0.36, 0.73], .51 | −0.238 | −0.67; unstable, hippocampal mean near 0 | −0.397 [−1.255, 0.461], .33 |

**Reading (plan rule, branch b for all three):** no additive non-neural session component is detected. The bound is wide, however:
- The white-matter data stay compatible with an additive component as large as 0.86 (H2r) and 0.91 (H2a) of the hippocampal effect. This holds only under the assumption, which cannot be tested, that such a component is equal in white matter and hippocampus.
- For H2r and H2a, the white-matter point estimates are about a third of the hippocampal ones, and in the same direction. For H2b, the hippocampal mean is close to 0, so the ratio is unstable; the tool prints 1.46 for the bound in the hippocampal direction.
- At this n, then, N3 is uninformative. It neither shows that the session contrast is specific to grey matter nor detects a non-specific component.
- As the plan states, white matter cannot show gain differences between sessions in any case.
- The WM / hippocampal ratios divide the white-matter CI by the hippocampal point estimate, as the plan specified. They ignore the uncertainty of the hippocampal mean.

## What this changes
- **Nothing registered.**
- **For the TOAM worked example** (Behavior Research Methods paper, supplement):
  - in the same participants, the composition term of C1 is not detectable, and its compatible range is wide (−41% to +34% of the effect);
  - neither entering nor leaving items give a detectable bracket;
  - the white-matter negative control is too imprecise to support or weaken the trace-change reading.
- The selective-survival evidence for RQ2 therefore still rests on H1a/H1c and H2b, as `manuscript/PROPOSAL_causal_DAG_v1.md` argued. N2 adds the same-participant composition interval.
