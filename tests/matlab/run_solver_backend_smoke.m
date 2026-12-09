function report = run_solver_backend_smoke(projectRoot, stage)
% Run only explicitly prepared synthetic fixtures, never a user competition model.
arguments
    projectRoot (1,1) string
    stage (1,1) string {mustBeMember(stage,["primary","analysis"])}
end
preprocessed = isfile(fullfile(projectRoot,"preprocessing_native_fixture.json"));
if preprocessed
    preprocessingBook = fullfile(projectRoot,"数据预处理","数据预处理结果.xlsx");
    preprocessingBytes = fileread_bytes(preprocessingBook);
else
    assert(isfile(fullfile(projectRoot,"input.json")), 'Synthetic input is missing.');
end
marker = jsondecode(fileread(fullfile(projectRoot,"synthetic_fixture.json")));
assert(strcmp(marker.fixture,'solver_backend_native_v1') && strcmp(marker.purpose,'repository_test'), ...
    'This harness only runs explicitly prepared repository fixtures.');
repo = string(fileparts(fileparts(fileparts(mfilename('fullpath')))));
folder = fullfile(projectRoot,"问题一求解");
previousPath = path;
cleanup = onCleanup(@() path(previousPath));
addpath(folder,projectRoot,fullfile(repo,"templates","matlab"));
primary = fullfile(folder,"问题一求解结果.xlsx");
if preprocessed, bindings = struct('model',preprocessingBook);
else, bindings = struct('model',fullfile(projectRoot,"input.json")); end
clear q1_solver q1_analysis hsk_stage_run hsk_read_roles
if stage == "primary"
    diagnostics = checkcode(fullfile(folder,"q1_solver.m"),'-id','-cyc');
    workbook = q1_solver(bindings);
    negative = strings(0, 1);
    typeProbe = "not_run_for_preprocessing";
    answerProbe = "not_run_for_preprocessing";
    readerArtifactProbe = "not_run_for_preprocessing";
    producerContextProbe = "not_run_for_preprocessing";
    producerContextCases = strings(0,1);
    if ~preprocessed
        negative = run_negative_cases(projectRoot, workbook);
        typeProbe = run_type_probe(projectRoot);
        native_hash_probe(projectRoot);
        answerProbe = run_answer_probe(projectRoot);
        readerArtifactProbe = run_reader_artifact_probe(projectRoot);
        producerContextCases = run_producer_context_probe(projectRoot);
        producerContextProbe = "current_offline_and_first_write_rejections_passed";
    end
else
    diagnostics = checkcode(fullfile(folder,"q1_analysis.m"),'-id','-cyc');
    before = fileread_bytes(primary);
    workbook = q1_analysis(bindings);
    assert(isequal(before,fileread_bytes(primary)), 'Analysis changed the primary workbook.');
    negative = strings(0, 1);
    typeProbe = "not_run_for_analysis";
    answerProbe = "not_run_for_analysis";
    readerArtifactProbe = "not_run_for_analysis";
    producerContextProbe = "not_run_for_analysis";
    producerContextCases = strings(0,1);
end
if stage == "analysis"
    books = hsk_read_result_workbooks(folder);
    assert(books.solution == primary, 'The reader selected another accepted primary workbook.');
    headerBook = primary;
else
    assert(~isfile(primary),'A numerical producer wrote the formal workbook before promotion.');
    headerBook = workbook;
end
raw = readcell(headerBook,'Sheet','核心指标');
assert(isequal(string(raw(1,:)),["指标","数值"]), 'Native headers changed.');
report = struct('stage',stage,'matlab_release',version('-release'),'matlab_version',version, ...
    'workbook',workbook,'actual_matlab_execution',true,'code_analyzer',diagnostics, ...
    'negative_cases',negative,'type_probe',typeProbe,'answer_delivery_probe',answerProbe, ...
    'reader_artifact_probe',readerArtifactProbe,'producer_context_probe',producerContextProbe, ...
    'producer_context_cases',producerContextCases,'status','passed');
if preprocessed
    assert(isequal(preprocessingBytes,fileread_bytes(preprocessingBook)), 'Solver changed the preprocessing workbook.');
    report.preprocessing_workbook_unchanged = true;
end
approvedProject = fullfile(projectRoot,"approved-primary-quality");
if stage == "primary" && isfolder(approvedProject)
    report.approved_primary_quality_workbook = run_primary_fixture(approvedProject);
end
scaleProject = fullfile(projectRoot,"execution-scale");
if stage == "primary" && isfolder(scaleProject)
    report.execution_scale_workbook = run_primary_fixture(scaleProject);
end
fid = fopen(fullfile(projectRoot,stage + "_matlab_report.json"),'w','n','UTF-8');
assert(fid >= 0, 'Cannot write smoke report.');
reportCleanup = onCleanup(@() fclose(fid));
fwrite(fid,jsonencode(report),'char');
end

function completed = run_producer_context_probe(projectRoot)
cases = jsondecode(fileread(fullfile(projectRoot,"context-cases.json")));
completed = strings(numel(cases),1);
previousPath = path;
cleanup = onCleanup(@() path(previousPath));
for k = 1:numel(cases)
    item = cases(k);
    folder = fullfile(projectRoot,string(item.directory));
    project = fullfile(projectRoot,string(item.project));
    before = reader_snapshot(fullfile(projectRoot,"context-cases"));
    addpath(folder);
    clear q1_solver hsk_stage_run hsk_read_roles
    caught = false;
    try
        candidate = q1_solver(struct('model',fullfile(projectRoot,string(item.model))));
    catch failure
        caught = true;
        assert(~item.allowed && string(failure.identifier) == string(item.expected_identifier), ...
            'Wrong first-write rejection for %s: %s',item.name,failure.message);
    end
    if item.allowed
        assert(~caught && isfile(candidate),'A supported current/offline producer failed.');
        assert(startsWith(candidate,fullfile(project,"_candidates") + filesep), 'Candidate escaped its stage root.');
        raw = readcell(candidate,'Sheet','核心指标');
        assert(raw{find(string(raw(:,1)) == "解"),2} == 3,'A context probe changed the actual solve.');
        if item.repeat
            first = candidate; original = fileread_bytes(first);
            modelPath = fullfile(projectRoot,string(item.model));
            inputBytes = fileread_bytes(modelPath);
            candidate = q1_solver(struct('model',modelPath));
            assert(candidate ~= first && isequal(original,fileread_bytes(first)), 'A replay replaced an earlier candidate.');
            assert(isequal(inputBytes,fileread_bytes(modelPath)), 'A replay changed the raw same-named attachment.');
        end
    else
        assert(caught,'An unsupported project context was accepted.');
        after = reader_snapshot(fullfile(projectRoot,"context-cases"));
        if item.state_changes_after_start
            statePath = fullfile(project,"state","project_state.yaml");
            index = find(before.paths == statePath);
            assert(isscalar(index),'Missing initial State in the publish-time probe.');
            expected = uint8(sprintf('project:\n  evidence_format: 1.0.0\n')).';
            assert(isequal(after.bytes{index},expected),'Unexpected State mutation in the fixture.');
            before.bytes{index} = expected;
        end
        assert(isequal(before,after),'A rejected producer changed files or directories.');
        assert(~isfolder(fullfile(project,"_candidates")), 'A rejected producer created a candidate folder.');
    end
    rmpath(folder);
    completed(k) = string(item.name);
end
clear q1_solver hsk_stage_run hsk_read_roles
end

function result = run_answer_probe(projectRoot)
answerRoot = fullfile(projectRoot,"r2-answers");
for scenario = ["baseline","ties","precision"]
    filename = r2_answer_probe(answerRoot,scenario);
    peakSpec = struct('headers',["记录键","站点","峰值","时刻","单位","时间单位"], ...
        'key_header',"记录键",'numeric_headers',["峰值","时刻"]);
    stopSpec = struct('headers',["迭代或样本数","指标","数值","单位"], ...
        'numeric_headers',["迭代或样本数","数值"]);
    eventSpec = struct('headers',["站点","状态","时刻","原因"], ...
        'key_header',"站点",'numeric_headers',"时刻",'allow_missing_headers',"时刻");
    requirements.solution = {'站点峰值',peakSpec;'执行停止证据',stopSpec;'事件状态',eventSpec};
    hsk_read_result_workbooks(string(fileparts(filename)),"",requirements);
    actual = readcell(filename,'Sheet','站点峰值');
    if scenario == "ties"
        expected = ["A","2";"A","6";"B","2";"B","4"];
        assert(size(actual,1) == 5 && isequal(string(actual(2:end,[2,4])),expected), ...
            'Tied peak records were lost.');
    elseif scenario == "baseline"
        assert(isequal(string(actual(2:end,[2,4])),["A","2";"B","4"]), 'Station or peak-time mismatch.');
        assert(isequal(cell2mat(actual(2:end,3)),[9;7]), 'Peak values changed.');
    else
        assert(all(abs(cell2mat(actual(2:end,3)) - [9.123456789;7.987654321]) < 1e-12), ...
            'Stored precision changed.');
    end
end
result = "baseline_ties_precision_passed";
end

function workbook = run_primary_fixture(projectRoot)
folder = fullfile(projectRoot,"问题一求解");
previousPath = path;
cleanup = onCleanup(@() path(previousPath));
addpath(folder);
clear q1_solver hsk_stage_run hsk_read_roles
actual = string(which("q1_solver"));
expected = fullfile(folder,"q1_solver.m");
assert(actual == expected || (ispc && strcmpi(actual, expected)), 'Primary fixture source is shadowed.');
workbook = q1_solver(struct('model',fullfile(projectRoot,"input.json")));
assert(~isfile(fullfile(folder,"问题一求解结果.xlsx")), 'A producer bypassed candidate promotion.');
clear q1_solver hsk_stage_run hsk_read_roles
end

function bytes = fileread_bytes(filename)
fid = fopen(filename,'rb');
assert(fid >= 0, 'Cannot read the primary workbook.');
cleanup = onCleanup(@() fclose(fid));
bytes = fread(fid,Inf,'*uint8');
end

function completed = run_negative_cases(projectRoot, primary)
cases = ["input_drift","missing_input","nonfinite_result"];
identifiers = ["HSK:InputDrift","HSK:Read","HSK:Cell"];
completed = strings(0, 1);
originalPath = path;
cleanup = onCleanup(@() path(originalPath));
for index = 1:numel(cases)
    folder = fullfile(projectRoot,"negative",cases(index),"问题一求解");
    target = fullfile(folder,"问题一求解结果.xlsx");
    copyfile(primary,target);
    before = fileread_bytes(target);
    addpath(folder);
    clear q1_solver hsk_stage_run hsk_read_roles
    caught = false;
    try
        q1_solver(struct('model',fullfile(fileparts(folder),"input.json")));
    catch failure
        caught = true;
        assert(string(failure.identifier) == identifiers(index), 'Unexpected negative-case failure: %s',failure.message);
    end
    assert(caught, 'Invalid synthetic input was accepted.');
    assert(isequal(before,fileread_bytes(target)), 'A failed run replaced the valid old workbook.');
    assert(numel(dir(fullfile(folder,"*.xlsx"))) == 1, 'A temporary workbook leaked into output.');
    rmpath(folder);
    completed(end + 1, 1) = cases(index); %#ok<AGROW>
end
clear q1_solver hsk_stage_run hsk_read_roles
end

function result = run_type_probe(projectRoot)
folder = fullfile(projectRoot,"type-probe","问题一求解");
if ~isfolder(folder), mkdir(folder); end
filename = fullfile(folder,"问题一求解结果.xlsx");
native_writer_probe(filename,"valid");
spec = struct('headers',["记录键","数值","标记"], ...
    'key_header',"记录键",'numeric_headers',["数值","标记"],'allow_missing_headers',"数值");
requirements.solution = {'类型往返',spec};
hsk_read_result_workbooks(folder,"",requirements);
check_reader_requirements(folder,requirements,spec);
before = fileread_bytes(filename);
modes = ["duplicate_header","duplicate_key","infinite","duplicate_sheet","empty_sheet"];
identifiers = ["HSK:Sheet","HSK:Key","HSK:Cell","HSK:Sheet","HSK:Sheet"];
for k = 1:numel(modes)
    caught = false;
    try
        native_writer_probe(filename,modes(k));
    catch failure
        caught = true;
        assert(string(failure.identifier) == identifiers(k), 'Unexpected writer rejection: %s',failure.message);
    end
    assert(caught && isequal(before,fileread_bytes(filename)), 'Invalid write was accepted or changed the old workbook.');
end
result = "text_keys_logicals_missing_rows_and_rejections_passed";
end

function check_reader_requirements(folder,requirements,spec)
bad = {{'类型往返',spec;'类型往返',spec}, {'',spec}};
for k = 1:numel(bad)
    invalid.solution = bad{k};
    caught = false;
    try
        hsk_read_result_workbooks(folder,"",invalid);
    catch failure
        caught = true;
        assert(string(failure.identifier) == "HSK:SheetRequirements");
    end
    assert(caught, 'Invalid exact sheet declarations were accepted.');
end
filename = fullfile(folder,"问题一求解结果.xlsx");
writecell({'记录键','数值','标记';'0001',1.5,true},filename,'Sheet','LegacyASCII','UseExcel',false);
legacy.solution.LegacyASCII = spec;
hsk_read_result_workbooks(folder,"",legacy);
hsk_read_result_workbooks(folder,"",requirements);
end

function result = run_reader_artifact_probe(projectRoot)
probeRoot = fullfile(projectRoot,"reader-artifacts");
currentRoot = fullfile(probeRoot,"current");
current = fullfile(currentRoot,"问题一求解");
write_reader_tables(current,11,23);
spec = struct('headers',["记录键","数值","单位"], ...
    'key_header',"记录键",'numeric_headers',"数值");
requirements.solution = {'主结果',spec};
requirements.analysis = {'分析结果',spec};
books = hsk_read_result_workbooks(currentRoot,"问题一",requirements);
check_reader_values(books,current,11,23);
books = hsk_read_result_workbooks(current,"",requirements);
check_reader_values(books,current,11,23);

oldRoot = fullfile(probeRoot,"only-old");
old = fullfile(oldRoot,"结果数据表","问题一");
write_reader_tables(old,91,92);
assert_reader_rejected(probeRoot,@() hsk_read_result_workbooks(oldRoot,"问题一",requirements), ...
    "HSK:ResultDirectory");
assert_reader_rejected(probeRoot,@() hsk_read_result_workbooks(old,"",requirements), ...
    "HSK:ResultDirectory");
write_reader_tables(fullfile(currentRoot,"结果数据表","问题一"),111,223);
books = hsk_read_result_workbooks(currentRoot,"问题一",requirements);
check_reader_values(books,current,11,23);

oldAnalysisRoot = fullfile(probeRoot,"old-analysis-name");
folder = fullfile(oldAnalysisRoot,"问题一求解");
write_reader_tables(folder,11,83);
oldAnalysis = fullfile(folder,"问题一敏感性与鲁棒性结果.xlsx");
movefile(fullfile(folder,"问题一结果深化分析.xlsx"),oldAnalysis);
analysisOnly.analysis = requirements.analysis;
assert_reader_rejected(probeRoot,@() hsk_read_result_workbooks(folder,"",analysisOnly), ...
    "HSK:WorkbookMissing");
solutionOnly.solution = requirements.solution;
books = hsk_read_result_workbooks(folder,"",solutionOnly);
assert(isempty(books.analysisSheets), 'An unused analysis workbook was inspected.');
books = hsk_read_result_workbooks(folder);
assert(isempty(books.analysisSheets) && ~isempty(books.solutionSheets), ...
    'Empty requirements must inspect only the primary workbook.');
writecell({'记录键','数值','单位';'0001',23,'kg'}, ...
    fullfile(folder,"问题一结果深化分析.xlsx"),'Sheet','分析结果','UseExcel',false);
books = hsk_read_result_workbooks(folder,"",requirements);
check_reader_values(books,folder,11,23);
assert(isfile(oldAnalysis), 'The reader removed a historical workbook.');

retired.robustness = requirements.analysis;
assert_reader_rejected(probeRoot,@() hsk_read_result_workbooks(current,"",retired), ...
    "HSK:WorkbookRole");
retired.analysis = requirements.analysis;
assert_reader_rejected(probeRoot,@() hsk_read_result_workbooks(current,"",retired), ...
    "HSK:WorkbookRole");
result = "current_paths_and_retired_artifacts_passed";
end

function write_reader_tables(folder,solutionValue,analysisValue)
if ~isfolder(folder), mkdir(folder); end
writecell({'记录键','数值','单位';'0001',solutionValue,'kg'}, ...
    fullfile(folder,"问题一求解结果.xlsx"),'Sheet','主结果','UseExcel',false);
writecell({'记录键','数值','单位';'0001',analysisValue,'kg'}, ...
    fullfile(folder,"问题一结果深化分析.xlsx"),'Sheet','分析结果','UseExcel',false);
end

function check_reader_values(books,folder,solutionValue,analysisValue)
assert(books.solution == fullfile(folder,"问题一求解结果.xlsx"), 'Wrong primary path selected.');
assert(books.analysis == fullfile(folder,"问题一结果深化分析.xlsx"), 'Wrong analysis path selected.');
files = {books.solution,'主结果',solutionValue;books.analysis,'分析结果',analysisValue};
for k = 1:size(files,1)
    raw = readcell(files{k,1},'Sheet',files{k,2});
    assert(isequal(string(raw(1,:)),["记录键","数值","单位"]), 'Exact reader headers changed.');
    assert(string(raw{2,1}) == "0001" && raw{2,2} == files{k,3} && string(raw{2,3}) == "kg", ...
        'Reader record key, numerical value or unit changed.');
end
end

function assert_reader_rejected(root,action,identifier)
before = reader_snapshot(root);
caught = false;
try
    action();
catch failure
    caught = true;
    assert(string(failure.identifier) == identifier, 'Unexpected reader rejection: %s',failure.message);
end
assert(caught, 'The reader accepted a retired artifact.');
assert(isequal(before,reader_snapshot(root)), 'A rejected read changed file bytes or directories.');
end

function snapshot = reader_snapshot(root)
entries = dir(fullfile(root,"**","*"));
entries = entries(~ismember({entries.name},{'.','..'}));
names = strings(numel(entries),1);
contents = cell(numel(entries),1);
for k = 1:numel(entries)
    names(k) = string(fullfile(entries(k).folder,entries(k).name));
    if ~entries(k).isdir, contents{k} = fileread_bytes(names(k)); end
end
[snapshot.paths,order] = sort(names);
snapshot.is_directory = [entries(order).isdir]';
snapshot.bytes = contents(order);
end
