% SA_REPRO_SMOOTH  Equivalence check of qc_records/SPM_STANDALONE.md: the compiled SPM repeats the smoothing of
% ../fmriprep_route/smooth_s6.m (FWHM 6 mm, dtype 0, im 0, prefix s6) on the first frames of one run that MATLAB R2026a
% + SPM12 r7771 already smoothed. The input is a byte-for-byte copy of those frames under $TOAM/tmp/sa_validation
% (make_repro_inputs.py); SPM smooths each frame on its own, so frame k is comparable with frame k of the reference.
%   spm_sa.sh <tag> <log> sa_repro_smooth.m <scratch 4-D image>
assert(isdeployed, 'sa_repro_smooth.m is for the compiled SPM (spm_sa.sh)');
assert(numel(inputs) == 1, 'usage: sa_repro_smooth.m <scratch 4-D image>');
f = inputs{1};
toam = getenv('TOAM'); assert(~isempty(toam), 'TOAM environment variable is not set');
assert(strncmp(f, fullfile(toam, 'tmp', 'sa_validation'), numel(fullfile(toam, 'tmp', 'sa_validation'))), ...
    'the input must be under $TOAM/tmp/sa_validation');
spm('Defaults', 'fMRI'); spm_jobman('initcfg'); spm_get_defaults('cmdline', true);
[v, r] = spm('Ver'); assert(strcmp(r, '7771'), 'expected SPM12 r7771, found %s r%s', v, r);
clear matlabbatch
matlabbatch{1}.spm.spatial.smooth.data = cellstr(spm_select('ExtFPList', fileparts(f), ['^' spm_file(f, 'filename') '$'], Inf));
matlabbatch{1}.spm.spatial.smooth.fwhm = [6 6 6];
matlabbatch{1}.spm.spatial.smooth.dtype = 0;
matlabbatch{1}.spm.spatial.smooth.im = 0;
matlabbatch{1}.spm.spatial.smooth.prefix = 's6';
spm_jobman('run', matlabbatch);
fprintf('[sa_repro_smooth] %d frames of %s | %s r%s | MATLAB Runtime %s\n', ...
    numel(matlabbatch{1}.spm.spatial.smooth.data), f, v, r, version);
