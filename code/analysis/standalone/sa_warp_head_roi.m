% SA_WARP_HEAD_ROI  Compiled-SPM twin of ../anat_roi/warp_head_roi.m (qc_records/SPM_STANDALONE.md): the same batch and
% the same outputs, for one participant. The compiled SPM evaluates script text, so this is a script (no function
% definitions); the participant is the extra argument, in the cell array `inputs`:
%   spm_sa.sh <tag> <log> sa_warp_head_roi.m sub-XXXXX
% RQ2 secondary ROI, step 4 of qc_records/SECONDARY_ROI_PLAN.md: the native hippocampal-head mask (HPhead_T1.nii, from
% head_mask.sh) goes to MNI with the session-1 SPM12 deformation (y_*), with the settings of the authors'
% normalisation_spm.m: Normalise: Write, bounding box [-90 -126 -72; 90 90 108], 0.8-mm voxels, 4th-degree B-spline,
% prefix w; then imcalc 'i1 > 0.2' (dmtx 0, mask 0, interp 1, uint8) into bwHPhead_T1.nii. Writes only inside
% $TOAM/derivatives/anat_roi/<sub>.
assert(isdeployed, 'sa_warp_head_roi.m is for the compiled SPM (spm_sa.sh)');
assert(numel(inputs) == 1, 'usage: sa_warp_head_roi.m sub-XXXXX');
sub = inputs{1};
toam = getenv('TOAM'); assert(~isempty(toam), 'TOAM environment variable is not set');
spm('Defaults', 'fMRI'); spm_jobman('initcfg'); spm_get_defaults('cmdline', true);
[v, r] = spm('Ver'); assert(strcmp(r, '7771'), 'expected SPM12 r7771, found %s r%s', v, r);
d = fullfile(toam, 'derivatives', 'anat_roi', sub);
anat = fullfile(toam, 'derivatives', 'spmMB', sub, 'preproc', 'ses-1', 'anat');
y = cellstr(spm_select('FPList', anat, '^y_sub-.*_T1w\.nii$'));
assert(numel(y) == 1 && ~isempty(y{1}), 'expected one session-1 deformation in %s', anat);
m = fullfile(d, 'HPhead_T1.nii');
assert(exist(m, 'file') == 2, 'no native head mask %s (run head_mask.sh first)', m);
clear matlabbatch
matlabbatch{1}.spm.spatial.normalise.write.subj.def = y;
matlabbatch{1}.spm.spatial.normalise.write.subj.resample = {[m ',1']};
matlabbatch{1}.spm.spatial.normalise.write.woptions.bb = [-90 -126 -72; 90 90 108];
matlabbatch{1}.spm.spatial.normalise.write.woptions.vox = [0.8 0.8 0.8];
matlabbatch{1}.spm.spatial.normalise.write.woptions.interp = 4;
matlabbatch{1}.spm.spatial.normalise.write.woptions.prefix = 'w';
matlabbatch{2}.spm.util.imcalc.input = {fullfile(d, 'wHPhead_T1.nii,1')};
matlabbatch{2}.spm.util.imcalc.output = 'bwHPhead_T1.nii';
matlabbatch{2}.spm.util.imcalc.outdir = {d};
matlabbatch{2}.spm.util.imcalc.expression = 'i1 > 0.2';
matlabbatch{2}.spm.util.imcalc.var = struct('name', {}, 'value', {});
matlabbatch{2}.spm.util.imcalc.options.dmtx = 0;
matlabbatch{2}.spm.util.imcalc.options.mask = 0;
matlabbatch{2}.spm.util.imcalc.options.interp = 1;
matlabbatch{2}.spm.util.imcalc.options.dtype = 2;
spm_jobman('run', matlabbatch);
V = spm_vol(fullfile(d, 'bwHPhead_T1.nii'));
x = spm_read_vols(V);
fprintf('[sa_warp_head_roi] %s: %d voxels in the MNI head mask, dim %s | %s r%s | MATLAB Runtime %s\n', ...
    sub, nnz(x > 0.5), mat2str(V.dim), v, r, version);
