function [inputs, identity, guard] = hsk_read_roles(roles, bindings)
% Read the selected attachments once. The guard checks their bytes before output.
if isstruct(roles), roles = num2cell(roles); end
assert(iscell(roles) && ~isempty(roles) && numel(roles) <= 64, 'Declare the input roles.');
names = cellfun(@(r) char(r.role), roles, 'UniformOutput', false);
assert(numel(unique(lower(string(names)))) == numel(names) && ...
    isequal(sort(fieldnames(bindings)), sort(names(:))), 'Select one file per input role.');
inputs = struct();
members = cell(1,numel(roles));
base = java.security.MessageDigest.getInstance('SHA-256');
aux = java.security.MessageDigest.getInstance('SHA-256');
hasAux = false;
total = 0;
paths = strings(0);
for k = 1:numel(roles)
    rule = roles{k};
    role = names{k};
    assert(isvarname(role) && numel(role) <= 63, 'Invalid input role.');
    path = char(bindings.(role));
    canonical = string(char(java.io.File(path).getCanonicalPath()));
    if ispc, canonical = lower(canonical); end
    assert(~ismember(canonical, paths), 'Two roles select the same input.');
    paths(end+1) = canonical; %#ok<AGROW>
    raw = readBytes(path, 128*1024^2-total);
    total = total + numel(raw);
    [~, stem, suffix] = fileparts(path);
    bytes = hashBytes(raw);
    members{k} = struct('role',role,'name',[stem suffix],'byte_sha256',hex(bytes));
    if strcmp(rule.kind, 'auxiliary')
        aggregate = aux;
        hasAux = true;
    else
        assert(ismember(string(rule.kind), ["raw","preprocessing_workbook"]), 'Invalid input kind.');
        aggregate = base;
    end
    aggregate.update(typecast([unicode2native(role,'UTF-8') uint8(0)],'int8'));
    aggregate.update(typecast(bytes,'int8'));
    if strcmp(rule.format, 'bytes')
        inputs.(role) = raw;
    else
        data = readSnapshotTable(raw, rule);
        inputs.(role) = data;
        member = members{k};
        member.columns = data.Properties.VariableNames;
        if isfield(rule,'fields') && ~isempty(rule.fields)
            member.read_values_sha256 = digestTable(data,rule.fields);
        end
        member.rows = height(data);
        member.column_count = width(data);
        if isfield(rule,'rows'), first = rule.rows(1); else, first = 2; end
        member.first_data_row = first;
        member.last_data_row = first+height(data)-1;
        members{k} = member;
    end
end
identity.input_members = members;
identity.data_sha256 = hex(typecast(base.digest(),'uint8'));
if hasAux, identity.auxiliary_data_sha256 = hex(typecast(aux.digest(),'uint8')); end
guard = @() verifyCurrent(bindings, names, members);
end

function verifyCurrent(bindings, names, members)
for j = 1:numel(members)
    actual = hex(hashBytes(readBytes(bindings.(names{j}), 128*1024^2)));
    assert(strcmp(actual,members{j}.byte_sha256), 'HSK:InputDrift', '%s changed during execution.', names{j});
end
end

function raw = readBytes(path, limit)
info = dir(path);
assert(isscalar(info) && ~info.isdir && info.bytes <= limit, 'HSK:Read', 'Missing or oversized input.');
f = fopen(path,'rb');
assert(f >= 0, 'HSK:Read', 'Cannot open input.');
cleanup = onCleanup(@() fclose(f));
raw = fread(f,limit+1,'*uint8');
assert(numel(raw) <= limit, 'Input exceeds the byte budget.');
end

function raw = hashBytes(bytes)
md = java.security.MessageDigest.getInstance('SHA-256');
md.update(typecast(bytes(:),'int8'));
raw = typecast(md.digest(),'uint8');
end

function s = hex(bytes)
s = lower(reshape(dec2hex(bytes,2).',1,[]));
end

function t = readSnapshotTable(raw, rule)
fmt = string(rule.format);
assert(ismember(fmt,["csv","xlsx"]), 'Unsupported table format.');
p = [tempname '.' char(fmt)];
cleanup = onCleanup(@() delete(p));
f = fopen(p,'wb');
assert(f >= 0, 'Cannot save the input snapshot.');
closeFile = onCleanup(@() fclose(f));
assert(fwrite(f,raw,'uint8') == numel(raw), 'Incomplete input snapshot.');
clear closeFile;
if fmt == "xlsx"
    opts = detectImportOptions(p,'Sheet',rule.sheet,'VariableNamingRule','preserve');
else
    opts = detectImportOptions(p,'Delimiter',',','Encoding','UTF-8','VariableNamingRule','preserve');
end
if isfield(rule,'fields') && ~isempty(rule.fields)
    fields = rule.fields;
    for k = 1:numel(fields)
        switch string(fields(k).type)
            case "text", typ = "string";
            case {"number","integer"}, typ = "double";
            case "boolean", typ = "logical";
            case {"date","datetime"}, typ = "datetime";
            otherwise, error('Unknown input field type.');
        end
        opts = setvartype(opts,fields(k).name,typ);
    end
end
t = readtable(p,opts);
if isfield(rule,'rows'), t = t(rule.rows(1)-1:rule.rows(2)-1,:); end
if isfield(rule,'fields') && ~isempty(rule.fields)
    t = t(:,{rule.fields.name});
end
assert(height(t) > 0, 'Selected input table is empty.');
end

function value = digestTable(t, fields)
md = java.security.MessageDigest.getInstance('SHA-256');
for i = 1:height(t)
    for j = 1:numel(fields)
        v = t{i,j};
        if iscell(v), v = v{1}; end
        if isempty(v) || any(ismissing(v),'all')
            atom = uint8('m');
        else
            atom = fieldBytes(v, fields(j).type);
        end
        len = numel(atom);
        prefix = uint8([floor(len/2^24), mod(floor(len/2^16),256), mod(floor(len/256),256), mod(len,256)]);
        md.update(typecast([prefix atom], 'int8'));
    end
end
value = hex(typecast(md.digest(),'uint8'));
end

function atom = fieldBytes(v, typ)
switch string(typ)
    case "text"
        assert(isstring(v) || ischar(v), 'Expected a text value.');
        atom = [uint8('s') unicode2native(char(v),'UTF-8')];
    case "boolean"
        assert(islogical(v), 'Expected a Boolean value.');
        atom = uint8(['b' char('0'+v)]);
    case "integer"
        assert(isnumeric(v) && isfinite(v) && v == fix(v), 'Expected an integer.');
        atom = uint8(['i' sprintf('%.0f',v)]);
    case "number"
        assert(isnumeric(v) && isfinite(v), 'Expected a finite number.');
        [~,~,endianness] = computer;
        value = double(v);
        if endianness == 'L', value = swapbytes(value); end
        atom = [uint8('n') typecast(value,'uint8')];
    case "date"
        assert(isdatetime(v) && v == dateshift(v,'start','day'), 'Expected a date.');
        atom = uint8(['d' char(v,'yyyy-MM-dd')]);
    case "datetime"
        assert(isdatetime(v), 'Expected a datetime.');
        atom = uint8(['t' char(v,'yyyy-MM-dd''T''HH:mm:ss.SSSSSS')]);
    otherwise
        error('Unknown field type.');
end
end
