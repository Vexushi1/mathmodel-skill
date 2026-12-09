function stage = hsk_stage_run(entrypoint, config, bindings)
% Bind the selected files and delivered source to one candidate workbook.
assert(strcmp(config.solver_backend, 'matlab') && strcmp(config.run_receipt_protocol_version, '2.0.0'), ...
    'HSK:Backend', 'Use the current MATLAB stage configuration.');
check_config(config);
entrypoint = string(java.io.File(char(entrypoint)).getCanonicalPath());
root = stage_root(entrypoint, config);
require_candidate_context(root);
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

function check_config(config)
retired = {'ordinary_experiment_protocol_version','analysis_comparison_protocol_version', ...
    'primary_quality_protocol_version','data_paths','auxiliary_data_paths','data_identity_mode', ...
    'data_sha256','auxiliary_data_sha256'};
assert(~any(isfield(config,retired)),'HSK:Configuration','Use the current MATLAB stage configuration.');
fields = {'primary_quality_spec_sha256','primary';'analysis_comparison_plan_sha256','analysis'};
for k = 1:size(fields,1)
    if isfield(config,fields{k,1})
        value = config.(fields{k,1});
        assert(strcmp(config.stage,fields{k,2}) && ischar(value) && ...
            ~isempty(regexp(value,'^[0-9a-fA-F]{64}$','once')), ...
            'HSK:Configuration','Use a valid digest for the declared stage.');
    end
end
end

function publish(root, entrypoint, config, source, guard, output, sheets)
require_candidate_context(root);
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

function root = stage_root(entrypoint, config)
problem = string(config.problem_name);
if strcmp(config.stage,'preprocessing') && problem == "数据预处理"
    directory = "数据预处理"; workbook = "数据预处理结果.xlsx";
elseif ismember(string(config.stage),["primary","analysis"]) && ...
        ~isempty(regexp(char(problem),'^问题[一二三四五六七八九十百]+$','once'))
    directory = problem + "求解";
    if strcmp(config.stage,'primary'), workbook = problem + "求解结果.xlsx";
    else, workbook = problem + "结果深化分析.xlsx"; end
else
    error('HSK:ProjectContext','Use a declared numerical stage and problem name.');
end
folder = string(fileparts(entrypoint));
[~, name] = fileparts(folder);
assert(string(config.expected_workbook) == directory + "/" + workbook && name == directory, ...
    'HSK:ProjectContext','Place the entrypoint in the standard stage directory.');
assert(~path_exists(fullfile(folder,"state")) && ~path_exists(fullfile(folder,"模型论文框架.md")), ...
    'HSK:ProjectContext','The entrypoint is in a project root; place it in its stage directory.');
root = string(fileparts(folder));
end

function require_candidate_context(root)
assert(~path_exists(fullfile(root,"state",".project_transaction.yaml")), ...
    'HSK:ProjectContext','Recover the pending project transaction before running a numerical stage.');
state = fullfile(root,"state","project_state.yaml");
if ~path_exists(state)
    markers = ["state","模型论文框架.md","sync_report.yaml","final_latex","draft_docx"];
    for marker = markers
        assert(~path_exists(fullfile(root,marker)), 'HSK:ProjectContext', ...
            'Incomplete project State; use the fixed project version to recover it.');
    end
    return
end
file = java.io.File(char(state));
canonical = string(file.getCanonicalPath());
assert(file.isFile() && ~java.nio.file.Files.isSymbolicLink(file.toPath()) && ...
    (canonical == state || (ispc && strcmpi(canonical,state))), ...
    'HSK:ProjectContext','Project State must be an ordinary file.');
text = state_text(state);
lines = visible_state_lines(text);
require_state_marker(lines);
end

function require_state_marker(lines)
fields = direct_state_fields(lines);
projects = 0; markers = 0;
for k = 1:size(fields,1)
    indent = fields{k,1}; key = fields{k,2}; value = fields{k,3};
    if indent == 0 && strcmp(key,'project')
        projects = projects + 1;
        assert(isempty(value),'HSK:ProjectContext','Project State needs a plain project mapping.');
    elseif indent == 2 && strcmp(key,'evidence_format')
        markers = markers + 1;
        assert(ismember(string(value),["2.0.0","'2.0.0'",'"2.0.0"']), ...
            'HSK:ProjectContext','Use project.evidence_format: 2.0.0; replay older projects at their fixed version.');
    end
end
assert(projects == 1 && markers == 1,'HSK:ProjectContext','Project State needs one project.evidence_format: 2.0.0.');
end

function fields = direct_state_fields(lines)
fields = cell(0,3); inProject = false; seenChild = false; listIndent = -1;
for k = 1:size(lines,1)
    indent = lines{k,1}; line = lines{k,2};
    if isempty(line), continue; end
    assert(~(inProject && indent > 2 && ~seenChild),'HSK:ProjectContext','Unsupported project State indentation.');
    if indent == 0 || (inProject && indent == 2)
        if ~isempty(regexp(line,'^-(?:\s|$)','once'))
            assert(listIndent == indent,'HSK:ProjectContext','Unsupported project State sequence.');
            continue
        end
        match = regexp(line,'^([A-Za-z_][A-Za-z_0-9]*):(?:\s.*)?$','tokens','once');
        assert(~isempty(match),'HSK:ProjectContext','Unsupported project State mapping.');
        key = match{1}; value = strtrim(line(numel(key)+2:end));
        if indent == 0
            inProject = strcmp(key,'project');
            seenChild = false;
        end
        if indent == 2, seenChild = true; end
        listIndent = -1;
        if isempty(value) && ~ismember(string(key),["project","evidence_format"]), listIndent = indent; end
        fields(end+1,:) = {indent,key,value}; %#ok<AGROW>
    elseif inProject && indent < 2
        error('HSK:ProjectContext','Unsupported project State indentation.');
    end
end
end

function present = path_exists(path)
file = java.io.File(char(path));
present = file.exists() || java.nio.file.Files.isSymbolicLink(file.toPath());
end

function text = state_text(path)
fid = fopen(path,'rb');
assert(fid >= 0,'HSK:ProjectContext','Cannot read project State as UTF-8.');
cleanup = onCleanup(@() fclose(fid));
raw = fread(fid,Inf,'*uint8').';
if numel(raw) >= 3 && isequal(raw(1:3),uint8([239,187,191])), raw = raw(4:end); end
try
    text = native2unicode(raw,'UTF-8');
catch
    error('HSK:ProjectContext','Cannot read project State as UTF-8.');
end
assert(isequal(unicode2native(text,'UTF-8'),raw),'HSK:ProjectContext','Cannot read project State as UTF-8.');
text = strrep(text,sprintf('\r\n'),newline);
end

function lines = visible_state_lines(text)
rawLines = strsplit(text,newline,'CollapseDelimiters',false);
quote = ''; flow = ''; block = -1; lines = cell(0,2);
for k = 1:numel(rawLines)
    raw = rawLines{k};
    indent = numel(raw) - numel(regexprep(raw,'^ *',''));
    prefix = regexp(raw,'^\s*','match','once');
    assert(~any(raw == char(13) | raw == char(0)) && ~contains(prefix,char(9)), ...
        'HSK:ProjectContext','Unsupported project State text.');
    if isempty(strtrim(raw)) || startsWith(strtrim(raw),'#'), continue; end
    if block >= 0
        if indent > block, continue; end
        block = -1;
    end
    continued = ~isempty(quote) || ~isempty(flow);
    [line,quote,flow] = scan_state_line(raw,quote,flow);
    if continued, continue; end
    if isempty(quote) && isempty(flow) && ~isempty(regexp(line,'(?:^|[:\-])\s*[|>][0-9+\-]*$','once'))
        block = indent;
    end
    lines(end+1,:) = {indent,line}; %#ok<AGROW>
end
assert(isempty(quote) && isempty(flow),'HSK:ProjectContext','Unclosed project State value.');
end

function [line,quote,flow] = scan_state_line(raw,quote,flow)
i = 1; last = numel(raw); previous = '';
while i <= numel(raw)
    ch = raw(i);
    if ~isempty(quote)
        if quote == '"' && ch == '\', i = i + 2; continue; end
        if ch == quote
            if quote == '''' && i < numel(raw) && raw(i+1) == '''', i = i + 2; continue; end
            quote = '';
        end
    elseif ch == '#' && (i == 1 || isspace(raw(i-1)))
        last = i-1; break
    elseif ismember(ch,['"','''']) && (isempty(previous) || ismember(previous,':,[{-?'))
        quote = ch;
    elseif ismember(ch,'[{') && (~isempty(flow) || isempty(previous) || ismember(previous,':,[{-?'))
        flow(end+1) = ch; %#ok<AGROW>
    elseif ismember(ch,']}') && ~isempty(flow)
        assert(ismember(string([flow(end),ch]),["[]","{}"]),'HSK:ProjectContext','Unsupported project State flow value.');
        flow(end) = [];
    end
    if ~isspace(ch), previous = ch; end
    i = i+1;
end
line = strtrim(raw(1:last));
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
