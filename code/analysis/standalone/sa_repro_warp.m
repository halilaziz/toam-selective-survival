% SA_REPRO_WARP  Equivalence check of qc_records/SPM_STANDALONE.md: the compiled SPM repeats a Normalise: Write that
% MATLAB R2026a + SPM12 r7771 already ran, with the settings of smallFOV_preprocessing_2.m (normalise anatomical files):
% the session-1 deformation y_*, bounding box [-90 -126 -72; 90 90 108], 0.6-mm voxels, 4th-degree B-spline, prefix w.
% The inputs are byte copies under $TOAM/tmp (make_repro_inputs.py), so the outputs land next to the copies, never next
% to the references. All images go into ONE job, as in the authors' batch: SPM masks the images of a job to their
% common field of view (spm_run_norm.m, pull.mask = 1; qc_records/SPM_STANDALONE.md, Amendment 2).
%   spm_sa.sh <tag> <log> sa_repro_warp.m <image copy> [<image copy> ...] <y_ deformation>
assert(isdeployed, 'sa_repro_warp.m is for the compiled SPM (spm_sa.sh)');
assert(numel(inputs) >= 2, 'usage: sa_repro_warp.m <image copy> [...] <y_ deformation>');
imgs = inputs(1:end-1); y = inputs{end};
toam = getenv('TOAM'); assert(~isempty(toam), 'TOAM environment variable is not set');
for k = 1:numel(imgs)
    assert(strncmp(imgs{k}, fullfile(toam, 'tmp', 'sa_validation'), numel(fullfile(toam, 'tmp', 'sa_validation'))), ...
        'the image copies must be under $TOAM/tmp/sa_validation');
end
spm('Defaults', 'fMRI'); spm_jobman('initcfg'); spm_get_defaults('cmdline', true);
[v, r] = spm('Ver'); assert(strcmp(r, '7771'), 'expected SPM12 r7771, found %s r%s', v, r);
clear matlabbatch
matlabbatch{1}.spm.spatial.normalise.write.subj.def = {y};
matlabbatch{1}.spm.spatial.normalise.write.subj.resample = imgs(:);
matlabbatch{1}.spm.spatial.normalise.write.woptions.bb = [-90 -126 -72; 90 90 108];
matlabbatch{1}.spm.spatial.normalise.write.woptions.vox = [0.6 0.6 0.6];
matlabbatch{1}.spm.spatial.normalise.write.woptions.interp = 4;
matlabbatch{1}.spm.spatial.normalise.write.woptions.prefix = 'w';
spm_jobman('run', matlabbatch);
fprintf('[sa_repro_warp] %d image(s) in one job, first %s | %s r%s | MATLAB Runtime %s\n', numel(imgs), spm_file(imgs{1}, 'prefix', 'w'), v, r, version);
