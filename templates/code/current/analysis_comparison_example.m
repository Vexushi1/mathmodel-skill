function workbook = analysis_comparison_example(bindings)
RUN_CONFIG = jsondecode('{"stage":"analysis","problem_name":"问题一","solver_backend":"matlab","solver":"explicit_qr_svd_comparison","random_seed":2026,"tolerance":1e-10,"iteration_or_time_limit":"direct","expected_workbook":"问题一求解/问题一结果深化分析.xlsx","run_receipt_protocol_version":"2.0.0","code_dependencies":[],"primary_workbook":"问题一求解/问题一求解结果.xlsx","primary_workbook_sha256":"__PRIMARY_SHA256__","input_roles":[{"role":"model","kind":"raw","format":"bytes"}]}');
entrypoint = string(mfilename('fullpath')) + ".m";
stage = hsk_stage_run(entrypoint, RUN_CONFIG, bindings);
rng(RUN_CONFIG.random_seed, 'twister');
started = tic;
payload = jsondecode(native2unicode(stage.inputs.model(:).','UTF-8'));
holdout = find(string(payload.scenarios) == "holdout");
assert(isscalar(holdout), 'HSK:Scenarios', 'Expected exactly one holdout scenario.');
assert(numel(payload.scenarios) == numel(payload.evaluation_t) && ~isempty(payload.scenarios) && ...
    numel(unique(string(payload.scenarios))) == numel(payload.scenarios), ...
    'HSK:Scenarios', 'Every declared evaluation point needs one unique scenario.');
if strcmp(RUN_CONFIG.stage,'primary')
    assert(strcmp(RUN_CONFIG.solver,'explicit_qr'), 'HSK:Solver', 'Wrong primary decomposition policy.');
    [sheets,~] = primary_tables(RUN_CONFIG,payload,holdout);
    receipt = stage.receipt(toc(started),'all_declared_decompositions_completed',1);
else
    assert(strcmp(RUN_CONFIG.stage,'analysis') && strcmp(RUN_CONFIG.solver,'explicit_qr_svd_comparison'), ...
        'HSK:Solver', 'Wrong analysis decomposition policy.');
    sheets = analysis_tables(stage.primary,RUN_CONFIG,payload,holdout);
    receipt = stage.receipt(toc(started),'all_declared_decompositions_completed',2);
end
sheets(end+1,:) = {'运行配置',receipt};
stage.finish(sheets);
workbook = stage.output;
end

function [sheets,passed] = primary_tables(config,payload,holdout)
[coefficients,predictions,residual] = hsk_comparison_fit(payload.train_t,payload.train_y,2,"QR",payload.evaluation_t);
rows = cell(numel(predictions)+numel(coefficients),6);
for k = 1:numel(predictions)
    rows(k,:) = {sprintf('prediction-%d',k-1),'prediction',predictions(k),'dimensionless',payload.scenarios{k},'prediction'};
end
for k = 1:numel(coefficients)
    rows(numel(predictions)+k,:) = {sprintf('coefficient-%d',k-1),'coefficient',coefficients(k),'dimensionless',sprintf('coefficient-%d',k-1),'coefficient'};
end
passed = residual <= config.tolerance;
errors = polyval(flipud(coefficients),double(payload.train_t(:))) - double(payload.train_y(:));
sheets = {'核心指标',{'指标','数值';'留出预测',predictions(holdout);'正规方程残差',residual}; ...
    '数据审计',{'等级','检查项','信息','处理方式';'info','有限成对样本','完整原始训练和评价点','只读检查'}; ...
    '主结果质量门',{'Verification ID','检查项','是否通过','证据','判定关系','阈值或容差','实际值','证据工作表','阈值来源'; ...
      'PQ-Q1-01','最小二乘正规方程残差',passed,'从完整设计矩阵重算','abs<=',config.tolerance,residual,'均衡残差','solver_tolerance'}; ...
    '均衡残差',{'主体或均衡','残差','容差','是否满足';'X.T*(X*c-y)=0',residual,config.tolerance,passed}; ...
    '误差指标',{'指标','数值','数据划分','样本数';'RMSE',sqrt(mean(errors.^2)),'训练集',numel(errors)}; ...
    '状态明细',[{'记录键','状态','数值','单位','实例或场景','指标'};rows]};
end

function sheets = analysis_tables(primary,config,payload,holdout)
raw = readcell(primary,'Sheet','状态明细');
headers = string(raw(1,:));
metricColumn = find(headers == "指标");
scenarioColumn = find(headers == "实例或场景");
valueColumn = find(headers == "数值");
assert(isscalar(metricColumn) && isscalar(scenarioColumn) && isscalar(valueColumn), 'HSK:Headers', 'Primary headers are missing or duplicated.');
predicted = string(raw(2:end,metricColumn)) == "prediction";
scenarios = string(raw(2:end,scenarioColumn));
count = numel(payload.evaluation_t);
assert(nnz(predicted) == count, 'HSK:Primary', 'Expected one primary prediction per declared scenario.');
baseline = zeros(count,1);
for k = 1:count
    selected = find(predicted & scenarios == string(payload.scenarios{k}));
    assert(isscalar(selected), 'HSK:Primary', 'Primary prediction scenario is missing or duplicated.');
    baseline(k) = raw{selected+1,valueColumn};
end
[~,linear,linearResidual] = hsk_comparison_fit(payload.train_t,payload.train_y,1,"QR",payload.evaluation_t);
[~,svdPrediction,svdResidual] = hsk_comparison_fit(payload.train_t,payload.train_y,2,"SVD",payload.evaluation_t);
models = cell(1,17);
algorithms = cell(count,19);
for k = 1:count
    modelDifference = linear(k)-baseline(k);
    algorithmDifference = svdPrediction(k)-baseline(k);
    if k == holdout
        models(1,:) = {'CMP-Q1-01',sprintf('model-%d',k-1),'MODEL-Q1-01','MODEL-Q1-02','EVAL-Q1-01',payload.scenarios{k}, ...
            'prediction','dimensionless',baseline(k),linear(k),'difference',modelDifference,'CRIT-CMP-Q1-01', ...
            abs(modelDifference)>=payload.model_difference_threshold,linearResidual,char("QR/MATLAB " + string(version)),'decomposition_completed'};
    end
    algorithms(k,:) = {'CMP-Q1-02',sprintf('algorithm-%d',k-1),'MODEL-Q1-01','ALGO-Q1-01','ALGO-Q1-02','EVAL-Q1-02',payload.scenarios{k}, ...
        1,'prediction','dimensionless',baseline(k),svdPrediction(k),'difference',algorithmDifference,'CRIT-CMP-Q1-02', ...
        abs(algorithmDifference)<=config.tolerance,svdResidual,char("SVD/MATLAB " + string(version)),'decomposition_completed'};
end
sheets = {'分析设计',{'风险来源','分析问题','方法','指标','通过标准','检验ID','判据ID'; ...
    '模型结构','二次项是否影响共同留出预测','多模型检验','prediction','预设留出差异下界','CMP-Q1-01','CRIT-CMP-Q1-01'; ...
    '求解方法','同一二次模型QR与SVD是否一致','同模型多算法检验','prediction','预设数值容差','CMP-Q1-02','CRIT-CMP-Q1-02'}; ...
    '多模型检验',[{'检验ID','记录键','主模型ID','对照模型ID','评价协议ID','实例或场景','指标','单位','主模型数值','对照模型数值','差异类型','差异','判据ID','判定','残差','求解器及版本','停止原因'};models]; ...
    '同模型多算法检验',[{'检验ID','记录键','模型ID','基准算法ID','对照算法ID','评价协议ID','实例或场景','重复编号','指标','单位','基准数值','对照数值','差异类型','差异','判据ID','判定','残差','求解器版本','停止原因'};algorithms]; ...
    '结论稳定性汇总',{'核心结论','分析方法','稳定范围','是否保持','检验ID','证据工作表'; ...
      '此案例二次项影响留出预测','多模型检验','声明的共同留出点',models{end,14},'CMP-Q1-01','多模型检验'; ...
      '同模型预测对QR/SVD一致','同模型多算法检验','全部声明评价点',all(cell2mat(algorithms(:,16))),'CMP-Q1-02','同模型多算法检验'}};
end

