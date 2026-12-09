function stage = hsk_stage_run(entrypoint, config, bindings)
% Bind the selected files and delivered source to one candidate workbook.
assert(strcmp(config.solver_backend, 'matlab') && strcmp(config.run_receipt_protocol_version, '2.0.0'), ...
    'HSK:Backend', 'Use the current MATLAB stage configuration.');
root = string(fileparts(fileparts(entrypoint)));
[inputs, identity, guard] = hsk_read_roles(config.input_roles, bindings);
source = check_source(root, entrypoint, config);
stage.inputs = inputs;
runId = char(java.util.UUID.randomUUID());
folder = project_path(root, "_candidates/" + string(runId));
[~, name, ext] = fileparts(config.expected_workbook);
stage.output = fullfile(folder, string(name) + ext);
stage.primary = "";
if strcmp(config.stage, 'analysis')
    original = project_path(root, config.primary_workbook);
    stage.primary = string(tempname) + ".xlsx";
    snapshotFile = stage.primary;
    stage.cleanup = onCleanup(@() remove_temporary(snapshotFile));
    copyfile(original, stage.primary);
    assert(strcmpi(file_digest(stage.primary), config.primary_workbook_sha256), ...
        'HSK:Primary', 'The primary workbook differs from its accepted bytes.');
end
stage.receipt = @(elapsed,reason,count) make_receipt(config, identity, source, runId, elapsed, reason, count);
stage.finish = @(sheets) publish(root, entrypoint, config, source, guard, stage.output, sheets);
end

function publish(root, entrypoint, config, source, guard, output, sheets)
guard();
assert(isequal(source,check_source(root,entrypoint,config)), 'HSK:Source', 'Source changed during execution.');
if strcmp(config.stage, 'analysis')
    assert(strcmpi(file_digest(project_path(root,config.primary_workbook)),config.primary_workbook_sha256), ...
        'HSK:Primary', 'Accepted primary workbook changed during execution.');
end
folder = fileparts(output);
assert(~isfolder(folder), 'HSK:Candidate', 'Candidate directory already exists.');
[ok, message] = mkdir(folder);
assert(ok, 'HSK:Candidate', '%s',message);
write_workbook(output, sheets);
end

function identity = check_source(root, entrypoint, config)
entryRelative = replace(extractAfter(entrypoint, strlength(root) + 1), '\', '/');
sources = strings(numel(config.code_dependencies) + 1, 1);
sources(1) = entryRelative;
if ~isempty(config.code_dependencies)
    assert(isstruct(config.code_dependencies), 'HSK:Dependencies', 'Dependencies must be path/hash records.');
    for k = 1:numel(config.code_dependencies)
        dep = config.code_dependencies(k);
        path = project_path(root, dep.path);
        assert(strcmpi(file_digest(path), dep.sha256), 'HSK:Dependencies', 'Dependency hash mismatch.');
        [~, name, extension] = fileparts(path);
        if extension == ".m"
            actual = string(which(name));
            assert(actual ~= "" && string(java.io.File(char(actual)).getCanonicalPath()) == path, ...
                'HSK:DependencyShadow', 'A MATLAB dependency resolves to an undeclared file.');
        end
        sources(k + 1) = string(dep.path);
    end
end
identity.code_sha256 = file_digest(entrypoint);
identity.code_bundle_sha256 = files_digest(root, sources);
end

function path = project_path(root, relative)
relative = string(relative);
assert(isscalar(relative) && strlength(relative) > 0 && ~contains(relative, '\'), ...
    'HSK:Path', 'Use a nonempty project-relative POSIX path.');
parts = split(relative, '/');
assert(~any(parts == "" | parts == "." | parts == "..") && ...
    isempty(regexp(char(relative), '^[A-Za-z]:', 'once')), 'HSK:Path', 'Invalid relative path.');
root = string(java.io.File(char(root)).getCanonicalPath());
file = java.io.File(char(fullfile(root, relative)));
path = string(file.getCanonicalPath());
literal = string(file.getAbsolutePath());
assert(path == literal || (ispc && strcmpi(path,literal)), 'HSK:Path', 'Filesystem path aliases are not supported.');
assert(startsWith(path, root + filesep, 'IgnoreCase', ispc), 'HSK:Path', 'Path escapes the project.');
end

function result = file_digest(path)
[fid, message] = fopen(path, 'rb');
assert(fid >= 0, 'HSK:Read', 'Cannot read %s: %s', path, message);
cleanup = onCleanup(@() fclose(fid));
engine = java.security.MessageDigest.getInstance('SHA-256');
while ~feof(fid)
    engine.update(fread(fid, 1048576, '*uint8'));
end
result = digest_hex(engine);
end

function result = files_digest(root, paths)
paths = string(paths(:));
assert(numel(unique(lower(paths))) == numel(paths), 'HSK:Path', 'Duplicate or case-aliased paths.');
sortKeys = strings(size(paths));
for k = 1:numel(paths)
    sortKeys(k) = string(reshape(dec2hex(unicode2native(char(paths(k)), 'UTF-8'), 2).', 1, []));
end
[~, order] = sort(sortKeys); % Fixed-width UTF-8 hex gives byte order, including non-BMP names.
paths = paths(order);
engine = java.security.MessageDigest.getInstance('SHA-256');
for k = 1:numel(paths)
    path = project_path(root, paths(k));
    hash = file_digest(path);
    engine.update([unicode2native(char(paths(k)), 'UTF-8'), uint8(0)]);
    engine.update(uint8(sscanf(hash, '%2x').'));
end
result = digest_hex(engine);
end

function result = digest_hex(engine)
bytes = typecast(engine.digest(), 'uint8');
result = lower(reshape(dec2hex(bytes, 2).', 1, []));
end

function cells = make_receipt(config, identity, source, runId, elapsed, reason, count)
receipt = struct('run_receipt_version',config.run_receipt_protocol_version,'execution_owner','user', ...
    'execution_profile','full_fidelity','stage',config.stage,'problem_name',config.problem_name, ...
    'solver_backend','matlab','code_sha256',source.code_sha256, ...
    'code_bundle_sha256',source.code_bundle_sha256,'data_sha256',identity.data_sha256, ...
    'solver',config.solver,'solver_version',version,'tolerance',config.tolerance, ...
    'iteration_or_time_limit',config.iteration_or_time_limit,'actual_stop_reason',reason, ...
    'random_seed',config.random_seed,'repetitions_or_scenarios',count, ...
    'grid_or_time_range','all declared inputs','fallback_used',false,'platform',computer, ...
    'allow_reduced_data',false,'allow_coarser_grid',false,'allow_shorter_horizon',false, ...
    'allow_fewer_repetitions',false,'allow_relaxed_tolerance',false, ...
    'allow_silent_solver_fallback',false,'matlab_release',version('-release'), ...
    'elapsed_seconds',elapsed);
receipt.run_id = runId;
receipt.input_members = jsonencode(identity.input_members);
if isfield(identity,'auxiliary_data_sha256')
    receipt.auxiliary_data_sha256 = identity.auxiliary_data_sha256;
end
fields = {'primary_workbook_sha256','primary_quality_spec_sha256','analysis_comparison_plan_sha256','execution_scale_plan_sha256'};
for i = 1:numel(fields)
    if isfield(config,fields{i}), receipt.(fields{i}) = config.(fields{i}); end
end
if isfield(config,'execution_scale_plan'), receipt.actual_scale_count = count; end
cells = [{'项目','值'}; fieldnames(receipt),struct2cell(receipt)];
end

function write_workbook(path, sheets)
names = string(sheets(:, 1));
assert(all(strlength(strtrim(names)) > 0) && numel(unique(lower(strtrim(names)))) == numel(names), ...
    'HSK:Sheet', 'Empty or duplicate worksheet names.');
for index = 1:numel(names)
    validate_sheet(names(index), sheets{index, 2});
end
temporary = string(tempname(fileparts(path))) + ".xlsx";
cleanup = onCleanup(@() remove_temporary(temporary));
for index = 1:numel(names)
    writecell(sheets{index, 2}, temporary, 'Sheet', char(names(index)), 'UseExcel', false);
end
[success, message] = movefile(temporary, path, 'f');
assert(success, 'HSK:Write', 'Workbook replacement failed: %s', message);
end

function validate_sheet(name, cells)
assert(strlength(name) <= 31 && isempty(regexp(char(name), '[:\\/?*\[\]]', 'once')), ...
    'HSK:Sheet', 'Invalid worksheet name.');
headers = string(cells(1, :));
assert(size(cells, 1) > 1 && all(strlength(strtrim(headers)) > 0) && ...
    numel(unique(strtrim(headers))) == numel(headers), 'HSK:Sheet', 'Empty sheet or duplicate headers.');
key = find(headers == "记录键");
if ~isempty(key), validate_keys(cells(2:end, key)); end
for k = 1:numel(cells)
    item = cells{k};
    text = (ischar(item) && isrow(item)) || (isstring(item) && isscalar(item) && ~ismissing(item));
    numeric = (isnumeric(item) || islogical(item)) && isscalar(item) && isreal(item) && isfinite(item);
    assert(text || numeric, 'HSK:Cell', 'Only finite real scalars, logicals, or explicit text are supported.');
end
end

function validate_keys(cells)
for k = 1:numel(cells)
    value = cells{k};
    if isnumeric(value)
        assert(isscalar(value) && isfinite(value) && abs(value) <= flintmax, ...
            'HSK:Key', 'Large identifiers must be explicit text.');
    end
end
keys = strtrim(string(cells));
assert(all(~ismissing(keys) & strlength(keys) > 0) && numel(unique(keys)) == numel(keys), ...
    'HSK:Key', 'Record keys must be nonempty and unique.');
end

function remove_temporary(path)
if isfile(path), delete(path); end
end
