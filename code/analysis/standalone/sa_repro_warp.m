% SA_REPRO_WARP  Equivalence check of qc_records/SPM_STANDALONE.md: the compiled SPM repeats a Normalise: Write that
% MATLAB R2026a + SPM12 r7771 already ran, with the settings of smallFOV_preprocessing_2.m (normalise anatomical files):
% the session-1 deformation y_*, bounding box [-90 -126 -72; 90 90 108], 0.6-mm voxels, 4th-degree B-spline, prefix w.
% The input is a byte copy under $TOAM/tmp (make_repro_inputs.py), so the output lands next to the copy, never next to
% the reference.   spm_sa.sh <tag> <log> sa_repro_warp.m <copy of the image> <y_ deformation>
assert(isdeployed, 'sa_repro_warp.m is for the compiled SPM (spm_sa.sh)');
assert(numel(inputs) == 2, 'usage: sa_repro_warp.m <image copy> <y_ deformation>');
img = inputs{1}; y = inputs{2};
toam = getenv('TOAM'); assert(~isempty(toam), 'TOAM environment variable is not set');
assert(strncmp(img, fullfile(toam, 'tmp', 'sa_validation'), numel(fullfile(toam, 'tmp', 'sa_validation'))), ...
    'the image copy must be under $TOAM/tmp/sa_validation');
spm('Defaults', 'fMRI'); spm_jobman('initcfg'); spm_get_defaults('cmdline', true);
[v, r] = spm('Ver'); assert(strcmp(r, '7771'), 'expected SPM12 r7771, found %s r%s', v, r);
clear matlabbatch
matlabbatch{1}.spm.spatial.normalise.write.subj.def = {y};
matlabbatch{1}.spm.spatial.normalise.write.subj.resample = {img};
matlabbatch{1}.spm.spatial.normalise.write.woptions.bb = [-90 -126 -72; 90 90 108];
matlabbatch{1}.spm.spatial.normalise.write.woptions.vox = [0.6 0.6 0.6];
matlabbatch{1}.spm.spatial.normalise.write.woptions.interp = 4;
matlabbatch{1}.spm.spatial.normalise.write.woptions.prefix = 'w';
spm_jobman('run', matlabbatch);
fprintf('[sa_repro_warp] %s | %s r%s | MATLAB Runtime %s\n', spm_file(img, 'prefix', 'w'), v, r, version);
