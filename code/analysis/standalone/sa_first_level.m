% SA_FIRST_LEVEL  Compiled-SPM twin of ../matlab/run_first_level.m + toam_first_level.m (qc_records/SPM_STANDALONE.md):
% the same first-level GLM of one participant from its JSON spec, the same batch and outputs. The compiled SPM
% evaluates script text, so the two functions are written out as one script: the local function as_cell is inlined at
% its four uses, and isfolder becomes exist(..., 'dir'). The spec file is the extra argument, in `inputs`:
%   spm_sa.sh <tag> <log> sa_first_level.m /path/spec_sub-XXXXX.json
% Model settings: the authors' multi_session_first_level.m (github.com/TomW92/TOAM-fMRI, commit e257c25; CC BY 4.0),
% as in toam_first_level.m, whose "l.N" notes refer to that file.
assert(isdeployed, 'sa_first_level.m is for the compiled SPM (spm_sa.sh)');
assert(numel(inputs) == 1, 'usage: sa_first_level.m spec.json');
spec_file = inputs{1};
toam = getenv('TOAM'); assert(~isempty(toam), 'TOAM environment variable is not set');
spm('Defaults', 'fMRI'); spm_jobman('initcfg');
spm_get_defaults('cmdline', true);
[v, r] = spm('Ver');
assert(strcmp(r, '7771'), 'expected SPM12 r7771, found %s r%s', v, r);
fprintf('[sa_first_level] %s | %s r%s | MATLAB Runtime %s\n', spec_file, v, r, version);

spec = jsondecode(fileread(spec_file));
outdir = spec.outdir;
x = spec.sessions; if isempty(x), sessions = {}; elseif iscell(x), sessions = x; else, sessions = num2cell(x); end

clear matlabbatch
fs = struct();
fs.dir = cellstr(outdir);                                                              % l.43-44
for s = 1:numel(sessions)
    S = sessions{s};
    files = cellstr(spm_select('ExtFPList', S.func_dir, S.scan_regex));               % contrast_multi_session.m l.100
    assert(~isempty(files{1}), 'no scans for session %d in %s', s, S.func_dir);
    fs.sess(s).scans = files;                                                          % l.54
    x = S.conditions; if isempty(x), conds = {}; elseif iscell(x), conds = x; else, conds = num2cell(x); end
    for k = 1:numel(conds)
        fs.sess(s).cond(k).name = conds{k}.name;                                       % l.59
        fs.sess(s).cond(k).onset = double(conds{k}.onsets(:));                         % l.60
        fs.sess(s).cond(k).duration = 0;                                               % l.61
        fs.sess(s).cond(k).tmod = 0;                                                   % l.62
        fs.sess(s).cond(k).pmod = struct('name', {}, 'param', {}, 'poly', {});        % l.63
    end
    fs.sess(s).multi = {''};                                                           % l.66
    fs.sess(s).regress = struct('name', {}, 'val', {});                               % l.67
    rp = cellstr(spm_select('FPList', S.func_dir, S.rp_regex));                       % l.68
    assert(numel(rp) == 1 && ~isempty(rp{1}), 'expected one motion file in %s', S.func_dir);
    fs.sess(s).multi_reg = rp;
    fs.sess(s).hpf = 128;                                                              % l.69
end
fs.timing.units = 'secs';                                                              % l.73
fs.timing.RT = spec.TR;                                                                % l.74
fs.timing.fmri_t = spec.nslices;                                                       % l.75
fs.timing.fmri_t0 = spec.nslices / 2;                                                  % l.76
fs.mthresh = -Inf;                                                                     % l.77
fs.fact = struct('name', {}, 'levels', {});                                           % l.78
fs.bases.hrf.derivs = [0 0];                                                           % l.79
fs.volt = 1;                                                                           % l.80
fs.global = 'None';                                                                    % l.81
mask = cellstr(spm_select('FPListRec', spec.preproc_dir, '^crossSessionWhiteandGreyMatterMask')); % setup_config.m l.159
assert(~isempty(mask{1}), 'NO mask image found');                                      % l.83
fs.mask = mask(1);                                                                     % l.84
fs.cvi = 'AR(1)';                                                                      % l.85
matlabbatch{1}.spm.stats.fmri_spec = fs;
matlabbatch{2}.spm.stats.fmri_est.spmmat = {fullfile(outdir, 'SPM.mat')};             % l.90-91
matlabbatch{2}.spm.stats.fmri_est.method.Classical = 1;                               % l.92

if exist(outdir, 'dir') == 7, rmdir(outdir, 's'); end                                  % l.107-109
mkdir(outdir);                                                                         % l.110
save(fullfile(outdir, '1st_level'), 'matlabbatch');                                    % l.111
spm_jobman('run', matlabbatch);

%% Preregistered contrasts, by regressor name (TOAM change: the authors built their own set of contrasts)
load(fullfile(outdir, 'SPM.mat'), 'SPM');
names = SPM.xX.name;
x = spec.contrasts; if isempty(x), cons = {}; elseif iscell(x), cons = x; else, cons = num2cell(x); end
consess = {};
fid = fopen(fullfile(outdir, 'contrast_status.tsv'), 'w');
fprintf(fid, 'name\teligible\treason\n');
for c = 1:numel(cons)
    C = cons{c};
    fprintf(fid, '%s\t%d\t%s\n', C.name, C.eligible, C.reason);
    if ~C.eligible, continue; end
    x = C.weights; if isempty(x), W = {}; elseif iscell(x), W = x; else, W = num2cell(x); end
    vec = zeros(1, numel(names));
    for k = 1:numel(W)
        target = sprintf('Sn(%d) %s*bf(1)', W{k}.session, W{k}.condition);
        j = find(strcmp(names, target));
        assert(numel(j) == 1, 'regressor not found: %s', target);
        vec(j) = W{k}.weight;
    end
    consess{end + 1}.tcon = struct('name', C.name, 'weights', vec, 'sessrep', 'none'); %#ok<SAGROW>
end
fclose(fid);
if ~isempty(consess)
    clear matlabbatch
    matlabbatch{1}.spm.stats.con.spmmat = {fullfile(outdir, 'SPM.mat')};               % l.96
    matlabbatch{1}.spm.stats.con.consess = consess;                                    % l.100-104
    matlabbatch{1}.spm.stats.con.delete = 1;                                           % l.97
    spm_jobman('run', matlabbatch);
end
load(fullfile(outdir, 'SPM.mat'), 'SPM');
fid = fopen(fullfile(outdir, 'contrasts.tsv'), 'w');
fprintf(fid, 'name\tcon\n');
if isfield(SPM, 'xCon')
    for i = 1:numel(SPM.xCon)
        fprintf(fid, '%s\t%s\n', SPM.xCon(i).name, SPM.xCon(i).Vcon.fname);
    end
end
fclose(fid);
fprintf('[sa_first_level] %s: %d sessions, %d contrasts written to %s\n', spec.sub, numel(sessions), numel(consess), outdir);
