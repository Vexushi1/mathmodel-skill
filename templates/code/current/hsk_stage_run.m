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
require_current_state(lines,root);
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
    indent = lines{k,1}; line = regexp(lines{k,2},'^[^\n]*','match','once');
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
quote = ''; flow = ''; block = -1; lines = cell(0,3);
for k = 1:numel(rawLines)
    raw = rawLines{k};
    indent = numel(raw) - numel(regexprep(raw,'^ *',''));
    prefix = regexp(raw,'^\s*','match','once');
    assert(~any(raw == char(13) | raw == char(0)) && ~contains(prefix,char(9)), ...
        'HSK:ProjectContext','Unsupported project State text.');
    if block >= 0
        if isempty(strtrim(raw)) || indent > block
            lines{end,3} = [lines{end,3},raw,newline]; %#ok<AGROW>
            continue
        end
        block = -1;
    end
    if isempty(strtrim(raw)) || startsWith(strtrim(raw),'#'), continue; end
    continued = ~isempty(quote) || ~isempty(flow);
    [line,quote,flow] = scan_state_line(raw,quote,flow);
    if continued
        lines{end,2} = [lines{end,2},newline,line]; %#ok<AGROW>
        continue
    end
    literal = [];
    if isempty(quote) && isempty(flow) && ~isempty(regexp(line,'(?:^|[:\-])\s*[|>][0-9+\-]*$','once'))
        dash = regexp(line,'^(?:-\s+)+','match','once');
        block = indent + numel(dash); % A list-item note ends before its sibling keys.
        literal = '';
    end
    lines(end+1,:) = {indent,line,literal}; %#ok<AGROW>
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

function require_current_state(lines,root)
% Inspect only consumed State containers; unrelated descriptions stay opaque.
state = state_mapping(state_value('',lines,[]));
project = state_mapping(state_field(state,'project'));
[kind,marker] = state_scalar(state_field(project,'evidence_format'));
assert(strcmp(kind,'string') && strcmp(marker,'2.0.0'),'HSK:ProjectContext','Use the exact current project marker.');
reject_state_fields(project,{'problem_types'});
declared = strings(0,1);
[questions,present] = state_field(state,'subproblems');
if present
    questions = state_mapping(questions);
    for k = 1:size(questions,1)
        declared = [declared; state_question(questions{k,1},questions{k,2},root)]; %#ok<AGROW>
    end
end
[framework,present] = state_field(state,'paper_framework');
if present
    framework = state_mapping(framework);
    reject_state_fields(framework,{'proposition_limit','proposition_budget_status','proposition_budget_reason'});
    [version,present] = state_field(framework,'version');
    if present
        [kind,value] = state_scalar(version);
        assert(strcmp(kind,'string') && strcmp(value,'v0.8-project-memory'), ...
            'HSK:ProjectContext','Use the current model framework version.');
    end
end
selected = "";
[plotting,present] = state_field(state,'plotting');
if present
    plotting = state_mapping(plotting);
    [kind,value] = state_scalar(state_field(plotting,'backend'));
    assert(strcmp(kind,'string') && ismember(string(value),["python","matlab"]), ...
        'HSK:ProjectContext','Choose python or matlab for project plotting.');
    selected = string(value);
    [kind,value] = state_scalar(state_field(plotting,'selection_reason'));
    assert(strcmp(kind,'string') && ~isempty(strtrim(value)), ...
        'HSK:ProjectContext','Project plotting requires a nonempty selection reason.');
end
assert(isempty(declared) || (selected ~= "" && all(declared == selected)), ...
    'HSK:ProjectContext','Figure source/hash declarations require one matching project plotting backend.');
end

function declared = state_question(question,node,root)
assert(~isempty(question) && strcmp(regexp(question,'^Q[1-9][0-9]*','match','once'),question), ...
    'HSK:ProjectContext','State question keys must be Q1, Q2, ...');
entry = state_mapping(node);
declared = strings(0,1);
reject_state_fields(entry,{'problem_types','model_hash','validated_model_hash', ...
    'semantic_hash','validated_semantic_hash','approved_semantic_hash', ...
    'validation_status','robustness_workbook'});
[classification,found] = state_field(entry,'classification');
if found
    reject_state_fields(state_mapping(classification),{'capabilities','legacy_task_packs'});
end
for field = ["artifact_hashes","validated_artifact_hashes"]
    [hashes,found] = state_field(entry,char(field));
    if ~found || state_is_null(hashes), continue; end
    hashes = state_mapping(hashes);
    reject_state_fields(hashes,{'model','robustness_workbook'});
    for h = 1:size(hashes,1)
        [kind,~] = state_scalar(hashes{h,2});
        assert(ismember(string(kind),["string","null"]),'HSK:ProjectContext', ...
            'State artifact hashes must be strings or null.');
    end
    declared = [declared; state_plot_declarations(hashes,false)]; %#ok<AGROW>
end
[stale,found] = state_field(entry,'stale_layers');
if found && ~state_is_null(stale)
    layers = state_sequence(stale);
    for h = 1:numel(layers)
        [kind,value] = state_scalar(layers{h});
        assert(strcmp(kind,'string') && ~ismember(string(value),["model","robustness_workbook"]), ...
            'HSK:ProjectContext','Use current string stale layers.');
    end
end
state_dependencies(entry);
declared = [declared; state_plot_declarations(entry,true)]; %#ok<AGROW>
for field = ["code","result_analysis_code","solution_workbook","result_analysis_workbook", ...
             "matlab_script","plot_script","result_analysis_report"]
    [value,found] = state_field(entry,char(field));
    if found && isempty(value.rows) && (ischar(value.literal) || ...
            ~startsWith(strtrim(value.text),{'{','['}))
        [kind,relative] = state_scalar(value);
        if strcmp(kind,'string'), require_current_artifact_path(relative,root); end
    end
end
end

function state_dependencies(entry)
[dependencies,found] = state_field(entry,'depends_on');
if found
    edges = state_sequence(dependencies);
    for h = 1:numel(edges)
        edge = state_mapping(edges{h});
        assert(all(ismember(edge(:,1),{'question','kind','note'})), ...
            'HSK:ProjectContext','State dependency has unknown fields.');
        [kind,source] = state_scalar(state_field(edge,'question'));
        assert(strcmp(kind,'string') && ~isempty(source) && ...
            strcmp(regexp(source,'^Q[1-9][0-9]*','match','once'),source), ...
            'HSK:ProjectContext','State dependency question must be Q1, Q2, ...');
        [kind,value] = state_scalar(state_field(edge,'kind'));
        assert(strcmp(kind,'string') && ismember(string(value),["data","parameter","model","result"]), ...
            'HSK:ProjectContext','State dependencies require one current typed kind.');
        [note,found] = state_field(edge,'note');
        if found
            [kind,~] = state_scalar(note);
            assert(strcmp(kind,'string'),'HSK:ProjectContext','State dependency note must be a string.');
        end
    end
end
end

function declared = state_plot_declarations(fields,checkPath)
declared = strings(0,1);
names = {'plot_script','python','.py';'matlab_script','matlab','.m'};
for k = 1:size(names,1)
    [value,present] = state_field(fields,names{k,1});
    if ~present, continue; end
    declared(end+1,1) = string(names{k,2}); %#ok<AGROW>
    if checkPath
        [kind,relative] = state_scalar(value);
        assert(strcmp(kind,'string') && endsWith(relative,names{k,3}), ...
            'HSK:ProjectContext','Figure source must name a file for its declared backend.');
    end
end
end

function reject_state_fields(fields,names)
assert(~any(ismember(fields(:,1),names)),'HSK:ProjectContext', ...
    'Retired State fields cannot authorize a current numerical producer.');
end

function value = state_value(text,rows,literal)
value = struct('text',text,'rows',{rows},'literal',literal);
end

function [value,present] = state_field(fields,name)
index = find(strcmp(fields(:,1),name));
present = ~isempty(index);
value = state_value('',cell(0,3),[]);
if present, value = fields{index,2}; end
end

function fields = state_mapping(value)
assert(~ischar(value.literal),'HSK:ProjectContext','A consumed State field must be a mapping.');
text = strtrim(value.text); rows = value.rows; fields = cell(0,2);
if startsWith(text,'{') && endsWith(text,'}') && isempty(rows)
    parts = state_flow_parts(text(2:end-1));
    for k = 1:numel(parts)
        [key,rest] = state_pair(parts{k});
        fields(end+1,:) = {key,state_value(rest,cell(0,3),[])}; %#ok<AGROW>
    end
else
    assert(isempty(text) && ~isempty(rows),'HSK:ProjectContext', ...
        'A consumed State field must be a mapping without aliases or tags.');
    base = rows{1,1}; k = 1;
    while k <= size(rows,1)
        assert(rows{k,1} == base && isempty(regexp(rows{k,2},'^-(?:\s|$)','once')), ...
            'HSK:ProjectContext','Unsupported consumed State mapping indentation.');
        [key,rest] = state_pair(rows{k,2});
        next = k+1;
        while next <= size(rows,1)
            sequence = ~isempty(regexp(rows{next,2},'^-(?:\s|$)','once'));
            if rows{next,1} > base || (rows{next,1} == base && sequence && isempty(rest))
                next = next+1;
            else, break; end
        end
        fields(end+1,:) = {key,state_value(rest,rows(k+1:next-1,:),rows{k,3})}; %#ok<AGROW>
        k = next;
    end
end
keys = fields(:,1);
assert(numel(unique(keys)) == numel(keys) && ~any(strcmp(keys,'<<')), ...
    'HSK:ProjectContext','Consumed State mappings require unique string keys without merges.');
end

function values = state_sequence(value)
assert(~ischar(value.literal),'HSK:ProjectContext','A consumed State field must be a list.');
text = strtrim(value.text); rows = value.rows; values = cell(0,1);
if startsWith(text,'[') && endsWith(text,']') && isempty(rows)
    parts = state_flow_parts(text(2:end-1));
    for k = 1:numel(parts), values{end+1,1} = state_value(parts{k},cell(0,3),[]); end %#ok<AGROW>
    return
end
assert(isempty(text) && ~isempty(rows),'HSK:ProjectContext','A consumed State field must be a list.');
base = rows{1,1}; k = 1;
while k <= size(rows,1)
    dash = regexp(rows{k,2},'^-(?:\s+|$)','match','once');
    assert(rows{k,1} == base && ~isempty(dash),'HSK:ProjectContext','Unsupported consumed State list.');
    rest = strtrim(rows{k,2}(numel(dash)+1:end)); next = k+1;
    while next <= size(rows,1) && rows{next,1} > base, next = next+1; end
    children = rows(k+1:next-1,:);
    if ~isempty(state_separators(rest,':'))
        children = [{base+numel(dash),rest,rows{k,3}}; children];
        values{end+1,1} = state_value('',children,[]); %#ok<AGROW>
    else
        values{end+1,1} = state_value(rest,children,rows{k,3}); %#ok<AGROW>
    end
    k = next;
end
end

function [key,rest] = state_pair(text)
indices = state_separators(text,':');
assert(numel(indices) == 1,'HSK:ProjectContext','Consumed State mappings require one string key/value pair.');
index = indices(1);
[kind,key] = state_scalar(state_value(strtrim(text(1:index-1)),cell(0,3),[]));
assert(strcmp(kind,'string'),'HSK:ProjectContext','Consumed State mapping keys must be strings.');
rest = strtrim(text(index+1:end));
end

function parts = state_flow_parts(text)
if isempty(strtrim(text)), parts = cell(0,1); return; end
indices = [0,state_separators(text,','),numel(text)+1]; parts = cell(0,1);
for k = 1:numel(indices)-1
    item = strtrim(text(indices(k)+1:indices(k+1)-1));
    if k == numel(indices)-1 && isempty(item), continue; end % YAML permits a trailing comma.
    assert(~isempty(item),'HSK:ProjectContext','Empty consumed State flow item.');
    parts{end+1,1} = item; %#ok<AGROW>
end
end

function indices = state_separators(text,delimiter)
indices = []; quote = ''; flow = ''; previous = ''; k = 1;
while k <= numel(text)
    ch = text(k);
    if ~isempty(quote)
        if quote == '"' && ch == '\', k = k+2; continue; end
        if ch == quote
            if quote == '''' && k < numel(text) && text(k+1) == '''', k = k+2; continue; end
            quote = '';
        end
    elseif ismember(ch,['"','''']) && (isempty(previous) || ismember(previous,':,[{-?'))
        quote = ch;
    elseif ismember(ch,'[{')
        flow(end+1) = ch; %#ok<AGROW>
    elseif ismember(ch,']}')
        assert(~isempty(flow) && ismember(string([flow(end),ch]),["[]","{}"]), ...
            'HSK:ProjectContext','Malformed consumed State flow container.');
        flow(end) = [];
    elseif ch == delimiter && isempty(flow)
        prefix = strtrim(text(1:k-1));
        if delimiter ~= ':' || k == numel(text) || isspace(text(k+1)) || ...
                ismember(text(k+1),'[]{},') || (~isempty(prefix) && ismember(prefix(end),['"','''']))
            indices(end+1) = k; %#ok<AGROW>
        end
    end
    if ~isspace(ch), previous = ch; end
    k = k+1;
end
assert(isempty(quote) && isempty(flow),'HSK:ProjectContext','Unclosed consumed State value.');
end

function yes = state_is_null(value)
yes = isempty(value.rows) && ~ischar(value.literal) && ...
    ismember(string(strtrim(value.text)),["","~","null","Null","NULL"]);
end

function [kind,value] = state_scalar(node)
assert(isempty(node.rows),'HSK:ProjectContext','Expected a consumed State scalar.');
if ischar(node.literal), kind = 'string'; value = state_block_text(node); return; end
text = strtrim(node.text); value = text;
if state_is_null(node), kind = 'null'; return; end
assert(~ismember(text(1),'!&*?{}[]|>@`%'),'HSK:ProjectContext', ...
    'Unsupported consumed State scalar, alias or tag.');
if ismember(text(1),['"',''''])
    assert(numel(text) >= 2 && text(end) == text(1),'HSK:ProjectContext','Unclosed State string.');
    text = regexprep(text,'\n[ ]*',' ');
    if text(1) == ''''
        body = text(2:end-1);
        pair = [char(39),char(39)];
        assert(~contains(strrep(body,pair,''),char(39)), ...
            'HSK:ProjectContext','Invalid quoted State string.');
        value = strrep(body,pair,char(39));
    else
        try, value = jsondecode(text);
        catch, error('HSK:ProjectContext','Unsupported quoted State escape.'); end
        assert(ischar(value),'HSK:ProjectContext','Expected a State string.');
    end
    kind = 'string'; return
end
kind = 'string';
number = ['^(?:[-+]?(?:0b[01_]+|0[0-7_]+|0|[1-9][0-9_]*|0x[0-9a-fA-F_]+|[1-9][0-9_]*(?::[0-5]?[0-9])+)', ...
    '|[-+]?[0-9][0-9_]*\.[0-9_]*(?:[eE][-+][0-9]+)?|\.[0-9][0-9_]*(?:[eE][-+][0-9]+)?', ...
    '|[-+]?[0-9][0-9_]*(?::[0-5]?[0-9])+\.[0-9_]*|[-+]?\.(?:inf|Inf|INF)|\.(?:nan|NaN|NAN))$'];
timestamp = ['^(?:[0-9]{4}-[0-9]{2}-[0-9]{2}|[0-9]{4}-[0-9]{1,2}-[0-9]{1,2}', ...
    '(?:[Tt]|[ \t]+)[0-9]{1,2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]*)?(?:[ \t]*(?:Z|[-+][0-9]{1,2}(?::[0-9]{2})?))?)$'];
booleans = ["true","True","TRUE","false","False","FALSE","yes","Yes","YES", ...
    "no","No","NO","on","On","ON","off","Off","OFF"];
if ismember(string(text),booleans) || ~isempty(regexp(text,number,'once')) || ...
        ~isempty(regexp(text,timestamp,'once'))
    kind = 'other';
end
end

function text = state_block_text(node)
rows = strsplit(node.literal,newline,'CollapseDelimiters',false);
if ~isempty(rows) && isempty(rows{end}), rows(end) = []; end
padding = Inf;
for k = 1:numel(rows)
    if ~isempty(strtrim(rows{k}))
        padding = min(padding,numel(rows{k})-numel(regexprep(rows{k},'^ *','')));
    end
end
if isinf(padding), padding = 0; end
for k = 1:numel(rows), rows{k} = rows{k}(min(padding,numel(rows{k}))+1:end); end
separator = newline;
if startsWith(node.text,'>'), separator = ' '; end
text = regexprep(strjoin(rows,separator),'\n+$','');
if ~contains(node.text,'-') && ~isempty(rows), text = [text,newline]; end
end

function require_current_artifact_path(relative,root)
relative = strrep(relative,'\','/'); root = strrep(char(root),'\','/');
parts = strsplit(relative,'/'); normalized = cell(0,1);
for k = 1:numel(parts)
    item = parts{k};
    if isempty(item) || strcmp(item,'.'), continue; end
    if strcmp(item,'..') && ~isempty(normalized) && ~strcmp(normalized{end},'..')
        normalized(end) = [];
    else, normalized{end+1,1} = item; end %#ok<AGROW>
end
folded = strjoin(normalized,'/');
if startsWith(relative,'/'), folded = ['/',folded]; end
for spelling = {relative,folded}
    path = spelling{1};
    if startsWith(path,[root,'/']), path = path(numel(root)+2:end); end
    parts = strsplit(path,'/');
    retired = strcmp(parts{1},'结果数据表') || ...
        (numel(parts) == 1 && ~isempty(regexp(path,'^问题[一二三四五六七八九十]+(?:求解|结果深化分析)\.py$','once'))) || ...
        ~isempty(regexp(parts{end},'^问题[一二三四五六七八九十]+敏感性与鲁棒性结果\.xlsx$','once'));
    assert(~retired,'HSK:ProjectContext','Use current question artifact directories and workbook names.');
end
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
