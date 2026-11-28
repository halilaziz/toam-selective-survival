#!/bin/bash
# RQ2 secondary ROI, steps 2-3 of qc_records/SECONDARY_ROI_PLAN.md, for one participant:
#   2. HP_head (label 232, checked against FreeSurferColorLUT.txt) from ?h.hippoAmygLabels-T1.v21.HBT.mgz;
#   3. each hemisphere's binary mask (mri_binarize --match 232) is resampled to the grid of the session-1 SPM
#      bias-corrected T1 (msub-*T1w.nii, the recon-all input) with mri_vol2vol --regheader --interp nearest;
#      the two hemispheres are then combined (logical OR) into one bilateral mask, HPhead_T1.nii.
# FreeSurfer 7.2.0 tools only (no MATLAB runtime). Writes only inside $TOAM/derivatives/anat_roi/<sub>.
# usage: bash head_mask.sh <sub>      (needs $TOAM; called by head_roi.sge)
set -euo pipefail
source "${TOAM:?set TOAM}/code/env.sh"
S=${1:?sub-XXXXX}
export FREESURFER_HOME=/misc/opt/freesurfer7.2
export FS_LICENSE=${FSLIC:?set FSLIC in code/site.local.sh}
export SUBJECTS_DIR=$TOAM/derivatives/freesurfer7.2
set +u   # FreeSurferEnv.sh reads unset variables
source "$FREESURFER_HOME/SetUpFreeSurfer.sh" > /dev/null 2>&1 || { echo "$S: FreeSurfer setup failed"; exit 6; }
set -u
grep -qE '^232[[:space:]]+HP_head[[:space:]]' "$FREESURFER_HOME/FreeSurferColorLUT.txt" || { echo "LUT: 232 is not HP_head"; exit 3; }
MRI=$SUBJECTS_DIR/$S/mri
T1=$(ls "$TOAM"/derivatives/spmMB/"$S"/preproc/ses-1/anat/msub-*T1w.nii | head -1)
[ -f "$T1" ] || { echo "$S: no bias-corrected session-1 T1"; exit 2; }
O=$TOAM/derivatives/anat_roi/$S
case "$O" in "$TOAM"/derivatives/anat_roi/sub-*) ;; *) echo "refusing to write to $O"; exit 9 ;; esac
mkdir -p "$O"
for h in lh rh; do
  L=$MRI/$h.hippoAmygLabels-T1.v21.HBT.mgz
  [ -f "$L" ] || { echo "$S: no $L"; exit 2; }
  mri_binarize --i "$L" --match 232 --o "$O/$h.HPhead.mgz" > "$O/$h.binarize.log" 2>&1
  mri_vol2vol --mov "$O/$h.HPhead.mgz" --targ "$T1" --regheader --interp nearest --o "$O/$h.HPhead_T1.nii" \
    > "$O/$h.vol2vol.log" 2>&1
done
mri_concat --i "$O/lh.HPhead_T1.nii" "$O/rh.HPhead_T1.nii" --max --o "$O/HPhead_T1_max.nii" > "$O/concat.log" 2>&1
mri_binarize --i "$O/HPhead_T1_max.nii" --min 0.5 --o "$O/HPhead_T1.nii" > "$O/binarize_both.log" 2>&1
n=$(grep -iE "^Found .* voxels in final mask" "$O/binarize_both.log" | head -1)
echo "$S head mask in T1 space: ${n:-see $O/binarize_both.log}"
