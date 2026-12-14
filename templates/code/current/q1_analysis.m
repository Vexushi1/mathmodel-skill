function workbook = q1_analysis(bindings)
RUN_CONFIG = jsondecode('{"stage":"analysis","problem_name":"问题一","solver_backend":"matlab","solver":"analytic_parameter_sweep","random_seed":2026,"tolerance":1e-10,"iteration_or_time_limit":3,"expected_workbook":"问题一求解/问题一结果深化分析.xlsx","run_receipt_protocol_version":"2.0.0","code_dependencies":[],"primary_workbook":"问题一求解/问题一求解结果.xlsx","primary_workbook_sha256":"__ACCEPTED_PRIMARY_SHA256__","ordinary_experiments":[{"id":"SENS-Q1-SIGN","method":"parameter_sensitivity","target":"系数扰动后解是否始终为正","claim":"声明的系数范围内解保持正值","impact_scope":"core_answer","criterion":"基准及全部场景的解均为正","evaluation_scope":"全部声明的系数场景及基准","requirement_ref":"Q1-REQ-01","expected_rows":3},{"id":"SENS-Q1-CHANGE","method":"parameter_sensitivity","target":"系数扰动是否改变已验收解","claim":"至少一个声明场景的解偏离基准超过容差","impact_scope":"core_answer","criterion":"至少一个场景 |x-x0| > RUN_CONFIG.tolerance","evaluation_scope":"全部声明的系数场景及基准","requirement_ref":"Q1-REQ-02","expected_rows":3}],"input_roles":[{"role":"model","kind":"raw","format":"bytes"}]}');
entrypoint = string(mfilename('fullpath')) + ".m";
stage = hsk_stage_run(entrypoint, RUN_CONFIG, bindings);
rng(RUN_CONFIG.random_seed, 'twister');
started = tic;
raw = readcell(stage.primary, 'Sheet', '核心指标');
headers = string(raw(1, :));
keyColumn = find(headers == "指标");
valueColumn = find(headers == "数值");
assert(isscalar(keyColumn) && isscalar(valueColumn), 'HSK:Headers', 'Primary headers are missing or duplicated.');
row = find(string(raw(:, keyColumn)) == "解");
assert(isscalar(row), 'HSK:Primary', 'The accepted primary solution must have one record.');
baseline = raw{row, valueColumn};
validateattributes(baseline, {'numeric'}, {'real','finite','scalar'});
input = model_input(stage.inputs);
validateattributes(input.right_hand_side, {'numeric'}, {'real','finite','scalar'});
coefficients = input.sensitivity_coefficients(:);
validateattributes(coefficients, {'numeric'}, {'real','finite','vector','nonzero'});
assert(strcmp(RUN_CONFIG.solver, 'analytic_parameter_sweep') && ...
    numel(coefficients) == RUN_CONFIG.iteration_or_time_limit, ...
    'HSK:Solver', 'Every declared sensitivity scenario must be executed.');
rng(RUN_CONFIG.random_seed, 'twister');
started = tic;
values = input.right_hand_side ./ coefficients;
assert(all(isfinite(values)), 'HSK:NumericalQuality', 'Nonfinite sensitivity output.');
scaleEnabled = isfield(RUN_CONFIG,'execution_scale_plan');
actualCount = numel(values);
if scaleEnabled
    scenarios = scenario_trace(RUN_CONFIG.execution_scale_plan, coefficients, values);
    actualCount = size(scenarios, 1);
end
receipt = stage.receipt(toc(started), 'all_scenarios_completed', actualCount);
sheets = ordinary_experiment_tables(RUN_CONFIG, input.coefficient, baseline, coefficients, values);
sheets(end + 1, :) = {'运行配置',receipt};
if scaleEnabled
    sheets(end + 1, :) = {'场景压力测试',[{'场景','变化条件','结果指标','是否可行'}; scenarios]};
end
stage.finish(sheets);
workbook = stage.output;
end

function input = model_input(inputs)
if istable(inputs.model)
    assert(height(inputs.model) == 1,'HSK:ModelInput','Expected one model-input row.');
    input = table2struct(inputs.model);
    input.sensitivity_coefficients = jsondecode(char(string(input.sensitivity_coefficients)));
else
    input = jsondecode(native2unicode(inputs.model(:).','UTF-8'));
end
if isfield(inputs,'constraints')
    auxiliary = jsondecode(native2unicode(inputs.constraints(:).','UTF-8'));
    input.right_hand_side = input.right_hand_side + auxiliary.right_hand_side_offset;
end
end

function sheets = ordinary_experiment_tables(config, baseCoefficient, baseline, coefficients, values)
plans = config.ordinary_experiments;
assert(numel(plans) == 2 && ...
    isequal(sort(string({plans.id})),sort(["SENS-Q1-SIGN","SENS-Q1-CHANGE"])) && ...
    all(strcmp({plans.method},'parameter_sensitivity')), 'HSK:Experiment', 'Unexpected experiment plan.');
validateattributes(baseCoefficient, {'numeric'}, {'scalar','real','finite','nonzero'});
deviations = abs(values - baseline);
assert(all(isfinite(deviations)), 'HSK:NumericalQuality', 'Nonfinite deviation from the primary solution.');
count = numel(coefficients);
common = [repmat({'a'},count,1), num2cell(repmat(baseCoefficient,count,1)), num2cell(coefficients)];
design = {'风险来源','分析问题','方法','指标','通过标准','检验ID','适用范围','必答项'};
detail = {'参数','基准值','变化值','结果指标','检验ID','观测状态'};
summary = {'核心结论','分析方法','稳定范围','是否保持','检验ID','证据工作表','主张处置','影响范围','证据处置ID'};
domain = sprintf('a in [%.17g, %.17g]',min(coefficients),max(coefficients));
for k = 1:numel(plans)
    experiment = plans(k);
    if strcmp(experiment.id,'SENS-Q1-SIGN')
        metric = 'x'; standard = '基准及全部场景的解均为正';
        observations = values;
        supported = baseline > 0 && all(values > 0);
    else
        metric = '|x-x0|'; standard = '至少一个场景 |x-x0| > RUN_CONFIG.tolerance';
        observations = deviations;
        supported = any(deviations > config.tolerance);
    end
    disposition = 'reject';
    if supported, disposition = 'support'; end
    actionId = '';
    if ~supported && strcmp(experiment.impact_scope,'auxiliary_wording')
        actionId = sprintf('E%d',k);
    end
    design(end+1,:) = {'系数变化',experiment.target,'参数敏感性',metric,standard,experiment.id, ...
        experiment.evaluation_scope,experiment.requirement_ref}; %#ok<AGROW>
    detail = [detail; common, num2cell(observations), repmat({experiment.id,'completed'},count,1)]; %#ok<AGROW>
    summary(end+1,:) = {experiment.claim,'参数敏感性',domain,supported,experiment.id, ...
        '参数敏感性',disposition,experiment.impact_scope,actionId}; %#ok<AGROW>
end
sheets = {'分析设计',design; '参数敏感性',detail; '结论稳定性汇总',summary};
end

function scenarios = scenario_trace(plan, coefficients, values)
identifiers = cellstr(compose('a=%.17g', coefficients));
expected = string(plan.required_scenario_ids(:));
actual = string(identifiers);
assert(numel(unique(actual)) == numel(actual) && numel(actual) == plan.count ...
    && isequal(sort(expected), sort(actual)), 'HSK:ExecutionScale', 'Recorded scenarios differ from the plan.');
scenarios = [identifiers, repmat({'改变系数 a'}, numel(values), 1), num2cell(values), num2cell(values > 0)];
end

