% SA_SMOOTH_S6  Compiled-SPM twin of ../fmriprep_route/smooth_s6.m (qc_records/SPM_STANDALONE.md): the fMRIPrep route
% for RQ3, 6-mm smoothing in SPM12 r7771 of the uncompressed MNI152NLin2009cAsym BOLD of one participant (prefix s6),
% the same batch. Script, not function (the compiled SPM evaluates script text); the participant is in `inputs`:
%   spm_sa.sh <tag> <log> sa_smooth_s6.m sub-XXXXX
assert(isdeployed, 'sa_smooth_s6.m is for the compiled SPM (spm_sa.sh)');
assert(numel(inputs) == 1, 'usage: sa_smooth_s6.m sub-XXXXX');
sub = inputs{1};
toam = getenv('TOAM'); assert(~isempty(toam), 'TOAM environment variable is not set');
spm('Defaults', 'fMRI'); spm_jobman('initcfg'); spm_get_defaults('cmdline', true);
[v, r] = spm('Ver'); assert(strcmp(r, '7771'), 'expected SPM12 r7771, found %s r%s', v, r);
d = fullfile(toam, 'derivatives', 'fmriprep_spm', sub);
f = cellstr(spm_select('FPListRec', d, '^sub-.*_space-MNI152NLin2009cAsym_desc-preproc_bold\.nii$'));
assert(numel(f) == 3 && ~isempty(f{1}), 'expected 3 runs in %s', d);
clear matlabbatch
for k = 1:numel(f)
    matlabbatch{k}.spm.spatial.smooth.data = cellstr(spm_select('ExtFPList', fileparts(f{k}), ['^' spm_file(f{k}, 'filename') '$'], Inf)); %#ok<SAGROW>
    matlabbatch{k}.spm.spatial.smooth.fwhm = [6 6 6];
    matlabbatch{k}.spm.spatial.smooth.dtype = 0;
    matlabbatch{k}.spm.spatial.smooth.im = 0;
    matlabbatch{k}.spm.spatial.smooth.prefix = 's6';
end
spm_jobman('run', matlabbatch);
fprintf('[sa_smooth_s6] %s: %d runs smoothed | %s r%s | MATLAB Runtime %s\n', sub, numel(f), v, r, version);
