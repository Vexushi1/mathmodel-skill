function workbook = q1_solver(bindings)
RUN_CONFIG = jsondecode('{"stage":"primary","problem_name":"问题一","solver_backend":"matlab","solver":"mldivide","random_seed":2026,"tolerance":1e-10,"iteration_or_time_limit":"direct","expected_workbook":"问题一求解/问题一求解结果.xlsx","run_receipt_protocol_version":"2.0.0","code_dependencies":[],"input_roles":[{"role":"model","kind":"raw","format":"bytes"}]}');
entrypoint = string(mfilename('fullpath')) + ".m";
stage = hsk_stage_run(entrypoint, RUN_CONFIG, bindings);
rng(RUN_CONFIG.random_seed, 'twister');
started = tic;
input = model_input(stage.inputs);
validateattributes(input.coefficient, {'numeric'}, {'real','finite','scalar','nonzero'});
validateattributes(input.right_hand_side, {'numeric'}, {'real','finite','scalar'});
assert(strcmp(RUN_CONFIG.solver, 'mldivide') && strcmp(RUN_CONFIG.iteration_or_time_limit, 'direct'), ...
    'HSK:Solver', 'This instantiated direct solver does not support another solver or limit.');
solution = input.coefficient \ input.right_hand_side;
residual = abs(input.coefficient * solution - input.right_hand_side);
passed = isfinite(solution) && residual <= RUN_CONFIG.tolerance;
trace = {'1','解',solution};
receipt = stage.receipt(toc(started), 'direct_solve_completed', size(trace, 1));
sheets = cell(0, 2);
if isfield(RUN_CONFIG,'execution_scale_plan')
    sheets(end + 1, :) = {'重复试验结果',[{'重复编号','指标','数值'}; trace]};
end
sheets(end + 1, :) = {'运行配置',receipt};
sheets(end + 1, :) = {'核心指标',{'指标','数值'; '解',solution; '绝对方程残差',residual}};
sheets(end + 1, :) = {'数据审计',{'等级','检查项','信息','处理方式'; ...
    'info','有限输入与非零系数','全部已验证；未改变原始输入','只读检查'}};
quality = {'Verification ID','检查项','是否通过','证据','判定关系', ...
    '阈值或容差','实际值','证据工作表','阈值来源'; ...
    'PQ-Q1-01','方程残差',passed,'由原始系数与求解值重算','abs<=', ...
    RUN_CONFIG.tolerance,residual,'均衡残差','solver_tolerance'};
residual_detail = {'主体或均衡','残差','容差','是否满足'; ...
    'a*x=b',residual,RUN_CONFIG.tolerance,passed};
if isfield(RUN_CONFIG,'primary_quality_spec_sha256')
    quality(:, end + 1) = {'单位'; '1'};
    residual_detail(:, end + 1) = {'单位'; '1'};
end
sheets(end + 1, :) = {'主结果质量门',quality};
sheets(end + 1, :) = {'均衡残差',residual_detail};
sheets(end + 1, :) = {'状态明细',{'记录键','状态','数值','单位'; '0001','解',solution,'无量纲'}};
stage.finish(sheets);
workbook = stage.output;
end

function input = model_input(inputs)
if istable(inputs.model)
    assert(height(inputs.model) == 1,'HSK:ModelInput','Expected one model-input row.');
    input = table2struct(inputs.model);
else
    input = jsondecode(native2unicode(inputs.model(:).','UTF-8'));
end
if isfield(inputs,'upstream')
    row = string(inputs.upstream{:,1}) == "解";
    assert(nnz(row) == 1,'HSK:ModelInput','Expected one upstream solution.');
    input.right_hand_side = inputs.upstream{row,2};
end
if isfield(inputs,'constraints')
    auxiliary = jsondecode(native2unicode(inputs.constraints(:).','UTF-8'));
    input.right_hand_side = input.right_hand_side + auxiliary.right_hand_side_offset;
end
end
