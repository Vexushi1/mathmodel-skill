#!/usr/bin/env python3
"""Resolve one or more user intents into an ordered HSK execution plan."""
from __future__ import annotations

import argparse
from pathlib import Path
import re
from typing import Any, Iterable

import yaml
import safe_yaml

ROOT = Path(__file__).resolve().parent.parent
BOOTSTRAP_PATH = ROOT / "core" / "bootstrap.yaml"
ROUTER_PATH = ROOT / "core" / "workflow_router.yaml"
MANIFEST_PATH = ROOT / "core" / "module_manifest.yaml"
TAXONOMY_PATH = ROOT / "core" / "task_taxonomy.yaml"
COMPETITION_PATH = ROOT / "config" / "competition_profiles.yaml"
EXECUTION_PATH = ROOT / "core" / "user_execution_contract.yaml"
OUTPUT_PATH = ROOT / "core" / "output_contract.yaml"
SCOPE_RANK = {"design": 0, "mechanism": 0.5, "code": 1, "results": 2, "figures": 3, "docx": 4, "latex": 5, "submission": 6}
VALID_PREPROCESSING_DECISIONS = {"not_needed", "question_local", "project_level"}


def load_yaml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(path)
    return safe_yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def unique(items: Iterable[str | None]) -> list[str]:
    return list(dict.fromkeys(str(item) for item in items if item and str(item).strip()))


def code_artifact_projection(value: Any, aliases: dict[str, str]) -> Any:
    """Project exact artifact tokens, never paths or free-text implementation names."""
    if isinstance(value, str):
        return aliases.get(value, value)
    if isinstance(value, list):
        return [code_artifact_projection(item, aliases) for item in value]
    if isinstance(value, dict):
        return {key: code_artifact_projection(item, aliases) for key, item in value.items()}
    return value


def add_solver_resources(plan: dict[str, Any], backends: Iterable[str], *, current=False) -> None:
    contract = load_yaml(EXECUTION_PATH).get("solver_backends", {})
    resources = contract.get("current_templates" if current else "template_resources", {})
    stages = [stage for stage, module in (
        ("primary", "modules/03_solve_validate.md"),
        ("analysis", "modules/03_result_analysis.md"),
    ) if module in plan["modules"]]
    additions = [path for backend in sorted(set(backends)) for stage in stages
                 for path in resources.get(backend, {}).get(stage, [])]
    plan["load_order"] = unique([*plan["load_order"], *additions])
    plan["templates"] = [path for path in plan["load_order"] if path.startswith("templates/")]


def competition_profile(token: str | None, profiles: dict[str, Any]) -> tuple[str | None, dict]:
    normalized = (token or "").strip().casefold()
    for name, config in profiles.get("profiles", {}).items():
        aliases = [name, *config.get("aliases", [])]
        if normalized and normalized in {str(item).strip().casefold() for item in aliases}:
            return name, config
    return None, {}


def resolve_competition_pack(token: str | None, profiles: dict[str, Any]) -> str | None:
    _, config = competition_profile(token, profiles)
    return config.get("stable", {}).get("competition_pack")


def paper_template(token: str | None, profiles: dict[str, Any], edition: str | None = None) -> dict[str, Any]:
    shared = profiles.get("default_latex_template")
    required = ("directory", "manifest", "entrypoint", "compile_profile", "default_language")
    if not isinstance(shared, dict) or any(not shared.get(key) for key in required):
        raise ValueError("default_latex_template requires a directory, manifest, entrypoint, compile profile and language")
    profile, config = competition_profile(token, profiles)
    rules = config.get("edition_rules", {})
    edition = str(edition) if edition else None
    verified = bool(edition and edition == str(rules.get("edition")) and rules.get("verification_status") == "verified")
    return {
        "edition": edition, "edition_rules_verified": verified,
        **{key: shared[key] for key in ("directory", "manifest", "entrypoint", "compile_profile")},
        "competition": token, "contest_profile": profile,
        "language": config.get("stable", {}).get("language") or shared["default_language"],
    }


# Commands must start a clause. A workflow mentioned as the object of a review
# or explanation stays on the ordinary keyword path.
_FLOW_DIRECTIVE = re.compile(
    r"(?P<boundary>^|[，,；;。！？!?\n])\s*(?:请\s*)?"
    r"(?P<negative>不要|不需要|不必|无需|暂不|禁止|别|不)?\s*"
    r"(?:按照|按|执行|运行|启动|完成|走|跑)\s*(?:数学建模\s*)?(?P<name>完整流程|全流程)"
    r"(?=\s*(?:$|[，,；;。！？!?\n]|只|仅|来做|做|处理|进行|推进|执行|求解|建模))"
)
_FLOW_STAGE_ONLY = re.compile(
    r"(?:只|仅)(?:需(?:要)?|要)?\s*(?:做|进行|执行|完成)?\s*"
    r"(?:审题|题目拆解|模型设计|建模|求解|绘图|写作)"
)
_FLOW_QUESTION = re.compile(
    r"(?:^|[，,；;。\n])\s*(?:为什么|怎么|如何|能否|是否)[^。！？!?\n]*[？?]"
    r"|还是[^。！？!?\n]*[？?]"
)
_FLOW_REVIEW_LIMIT = re.compile(
    r"(?<!不)(?:只|仅)(?:需|要)?\s*(?:给(?:出)?(?:修改)?(?:意见|建议)|审查|审阅|审稿|终审|读)"
    r"|(?:^|[，,；;。！？!?\n])\s*(?:请\s*)?(?:不做修改|(?:不要|不)(?:修改|执行))"
    r"(?:文件|项目文件)?\s*(?=$|[，,；;。！？!?\n])"
)


def workflow_request_scope(request: str, router: dict[str, Any]) -> tuple[str, str | None]:
    """Keep the last direct workflow instruction and its independent stage requests."""
    if "full_workflow" not in (router.get("routing") or {}):
        return request, None
    directives = list(_FLOW_DIRECTIVE.finditer(request))
    if not directives:
        return request, None
    last = directives[-1]
    if last["negative"] or _FLOW_STAGE_ONLY.search(request) or _FLOW_QUESTION.search(request):
        return _FLOW_DIRECTIVE.sub(lambda match: match["boundary"], request), None
    keywords = _FLOW_DIRECTIVE.sub(
        lambda match: match["boundary"] if match["negative"] else match[0], request,
    )
    return keywords, last["name"]


def review_only_request(request: str, router: dict[str, Any]) -> bool:
    """Keep a review action distinct from the carrier being inspected.

    Negative clauses are removed only for the declared action verbs. In
    particular, 'do not change the model, adjust the figure' is still an edit.
    """
    policy = router.get("review_action_policy") or {}
    review_words = policy.get("review_words", [])
    edit_words = policy.get("edit_words", [])
    text, workflow = workflow_request_scope(request.casefold(), router)
    if workflow:
        # A read-only instruction applies on either side of the stage list.
        return bool(_FLOW_REVIEW_LIMIT.search(text))
    for word in [*review_words, *edit_words]:
        text = re.sub(r"(?:不要|不必|无需|不)\s*" + re.escape(word), "", text)
    has_review_action = any(word in text for word in review_words)
    text = re.sub(
        r"(?:生成|输出|列出|给出)(?:一份|一个)?\s*(?:(?:word|docx|latex)\s*)?(?:论文)?"
        r"(?:审查报告|审阅报告|审稿报告|终审报告|评分报告|修改建议|修复建议|问题清单)",
        "", text,
    )
    text = re.sub(r"(?:修改|修复|改写)(?:建议|方案|清单|意见)", "", text)
    return has_review_action and not any(word in text for word in edit_words)


def available_competition_pack(token: str | None, profiles: dict[str, Any]) -> tuple[str | None, dict | None]:
    """Fallback only for absent optional packs, never for unsafe resource paths."""
    declared = resolve_competition_pack(token, profiles)
    preferred = declared or "packs/competition/auto.md"
    path = (ROOT / preferred).resolve()
    if not path.is_relative_to((ROOT / "packs/competition").resolve()):
        raise ValueError(f"competition pack escapes its resource directory: {preferred}")
    if path.is_file():
        return preferred, None
    if path.exists():
        raise ValueError(f"competition pack is not a file: {preferred}")
    fallback = "packs/competition/auto.md"
    effective = fallback if (ROOT / fallback).is_file() else None
    return effective, {"requested": preferred, "effective": effective,
                       "reason": "optional_competition_pack_missing_generic_authorities_retained"}


def matched_inference_keywords(request: str, router: dict[str, Any]) -> dict[str, list[str]]:
    """Apply the router's bounded paper-carrier rule before either resolver scores."""
    text, workflow = workflow_request_scope(request.strip().lower(), router)
    text = re.sub(r"(python|matlab)\s+(?=绘图)", r"\1 ", text)
    if not text:
        return {}
    policy = router.get("paper_carrier_disambiguation", {}) or {}
    carrier_keywords = policy.get("explicit_keywords", {}) or {}
    review_text = text
    for word in (router.get("review_action_policy") or {}).get("review_words", []):
        review_text = re.sub(r"(?:不要|不必|无需|不)\s*" + re.escape(word), "", review_text)
    matches: dict[str, list[str]] = {}
    for name, route in (router.get("routing", {}) or {}).items():
        carrier_words = {str(word).lower() for word in carrier_keywords.get(name, [])}
        matched = []
        for word in route.get("infer_keywords", route.get("triggers", [])):
            keyword = str(word)
            normalized = keyword.lower()
            if name == "docx" and normalized in carrier_words and normalized.isascii():
                found = re.search(r"(?<![a-z0-9_])" + re.escape(normalized)
                                  + r"(?![a-z0-9_])", text) is not None
            else:
                found = normalized in (review_text if name == "review" else text)
            if found:
                matched.append(keyword)
        if matched:
            matches[str(name)] = matched

    if workflow and workflow not in matches.get("full_workflow", []):
        matches.setdefault("full_workflow", []).append(workflow)

    explicit_carriers = {
        str(name) for name, words in carrier_keywords.items()
        if any(str(word).lower() in {item.lower() for item in matches.get(str(name), [])}
               for word in words)
    }
    if explicit_carriers == {"docx"}:
        generic = {str(word).lower() for word in policy.get("generic_latex_keywords", [])}
        matches["latex"] = [word for word in matches.get("latex", []) if word.lower() not in generic]
        if not matches["latex"]:
            del matches["latex"]
    if review_only_request(request, router):
        # Carrier keywords remain in the request; they are not authoring actions.
        review = matches.get("review", [])
        if not review and workflow and "review" in (router.get("routing") or {}):
            limit = _FLOW_REVIEW_LIMIT.search(request)
            if limit:
                review = [limit[0]]
        return {"review": review} if review else {}
    # A chart name and an already accepted input can mention other route keywords
    # without requesting a new validation. Keep independently requested actions.
    policy = router.get("figure_delivery_policy", {})
    if policy and figure_request_outputs(request, policy):
        for route, pattern in (("validation", "result_figure"), ("returned_workbook_validation", "workbook_reference")):
            if route in matches:
                outside = re.sub(policy[pattern], "", request, flags=re.IGNORECASE)
                remaining = [word for word in matches[route] if word.casefold() in outside.casefold()]
                if remaining:
                    matches[route] = remaining
                else:
                    del matches[route]
    return matches


def figure_uses_numerical_evidence(clause, policy):
    """Inspect what an encoding represents; the drawing's physical dimensions are presentation."""
    clause = re.sub(policy["negated_mapping"], "", clause, flags=re.IGNORECASE)
    if re.search(policy["numerical_evidence"], clause, re.IGNORECASE):
        return True
    for pattern in policy["visual_mapping"]:
        mapping = re.search(pattern, clause, re.IGNORECASE)
        if mapping:
            target = mapping["target"].strip(" 。.,")
            if not any(re.fullmatch(policy[key], target, re.IGNORECASE)
                       for key in ("categorical_target", "symbolic_target")):
                return True
    content = re.sub(policy["layout_value"], "", clause, flags=re.IGNORECASE)
    if re.search(policy["scalar_assignment"], content, re.IGNORECASE):
        return True
    return bool(re.search(policy["annotation"], content, re.IGNORECASE)
                and re.search(policy["observation_source"], content, re.IGNORECASE))


def figure_request_outputs(request, policy):
    """Bind recognized physical figures to their own evidence level and stated question."""
    if not request or not policy:
        return None
    text = request
    for name in ("negated_output", "negated_encoding"):
        text = re.sub(policy[name], "", text, flags=re.IGNORECASE)
    if re.search(policy["semantic_change"], text, re.IGNORECASE):
        return None
    mechanism = re.search(policy["mechanism_figure"], text, re.IGNORECASE)
    result = re.search(policy["result_figure"], text, re.IGNORECASE)
    if not mechanism:
        return None
    clauses = re.split(r"[。；;，,!?！？]|(?<![0-9])\.(?![0-9])", text)
    encoded = [clause for clause in clauses if figure_uses_numerical_evidence(clause, policy)]
    if not (result or encoded):
        return None

    questions = list(re.finditer(policy["question"], text, re.IGNORECASE))

    def question_at(match):
        from stage_code import question_number

        # Attach a local prefix such as "为问题一画" or "Q2 的". A single
        # question anywhere scopes the pair. Ambiguous lists need adjudication.
        prefix = [q for q in questions if q.end() <= match.start() and re.fullmatch(
            r"\s*(?:的|[的]?\s*(?:设计|绘制|画|制作|导出|生成|做))?\s*(?:一[张幅个])?\s*(?:可编辑)?",
            text[q.end():match.start()],
        )]
        q = prefix[-1] if prefix else (questions[0] if len(questions) == 1 else None)
        if q is None:
            return "unresolved" if questions else None
        raw = re.sub(r"\s+|问题|第|问", "", q[0].upper())
        number = raw.removeprefix("Q") if raw.removeprefix("Q").isdigit() else question_number("问题" + raw)
        return "Q" + str(number) if number else "unresolved"

    mechanism_q = question_at(mechanism)
    result_q = question_at(result) if result else None
    separate = False
    if result and not re.search(policy["same_output"], text, re.IGNORECASE):
        first, last = sorted((mechanism, result), key=lambda match: match.start())
        connector = re.sub(policy["question"], "", text[first.end():last.start()], flags=re.IGNORECASE)
        separate = bool(re.search(policy["separate_outputs"], text, re.IGNORECASE)
                        or re.fullmatch(policy["between_outputs"], connector, re.IGNORECASE))
    if not separate:
        target = "unresolved" if result and result_q != mechanism_q else mechanism_q
        return "single_numeric", [("combined", "figures", target)]

    # A result caption can have its own encoding. All unassigned numerical
    # encodings conservatively qualify the mechanism as numerical as well.
    mechanism_numeric = any(
        re.search(policy["mechanism_figure"], clause, re.IGNORECASE)
        or not re.search(policy["result_figure"], clause, re.IGNORECASE)
        for clause in encoded
    )
    return "separate", [("mechanism", "figures" if mechanism_numeric else "mechanism", mechanism_q),
                        ("result", "figures", result_q)]


def figure_delivery_plan(composition, router, manifest, preprocessing_decision):
    """Use the owning router and gate manifest for each requested physical output."""
    layout, outputs = composition
    deliveries = []
    for kind, scope, question in outputs:
        requirements = list(router["figure_delivery_policy"]["requirements"][scope])
        if scope == "figures" and preprocessing_decision == "project_level":
            requirements.append("accepted_preprocessing_workbook")
        gates = gate_plan(router["execution_contract"]["formal_delivery_gates"], manifest, scope)
        if scope == "mechanism":
            owner = question if question and re.fullmatch(r"Q[1-9][0-9]*", question) else "<registered_question>"
            for gate in gates:
                if gate["name"] == "project_sync":
                    gate["command"] += f' --mechanism-spec "<spec_source>" --mechanism-question "{owner}"'
        deliveries.append({
            "figure_kind": kind,
            "question": question,
            "delivery_scope": scope,
            "required_verified_artifacts": requirements,
            "missing_verified_artifacts": list(requirements),
            "evidence_status": "not_verified",
            "gate_condition": ("after_nonnumerical_drawio_backend_and_current_spec_are_selected"
                               if scope == "mechanism" else "after_current_figure_contract_evidence_is_verified"),
            "pre_delivery_gates": gates,
        })
    return {"layout": layout, "deliveries": deliveries, "gate_execution": "not_assessed_by_router",
            "completion": "each_requested_output_requires_its_own_applicable_evidence_and_checks"}


def infer_intents(request: str, router: dict[str, Any]) -> list[str]:
    matches: list[tuple[int, str]] = []
    for name, keywords in matched_inference_keywords(request, router).items():
        score = len(keywords)
        if score:
            matches.append((score, name))
    if not matches:
        return []
    selected = [name for _, name in sorted(matches, key=lambda item: (-item[0], item[1]))]
    if "full_workflow" in selected:
        return ["full_workflow"]
    return unique(selected)


def legacy_to_axes(
    primary: str | None,
    secondary: Iterable[str],
    taxonomy: dict[str, Any],
) -> tuple[str | None, list[str], list[str]]:
    labels = unique(([primary] if primary else []) + list(secondary))
    mapping = taxonomy.get("legacy_mapping", {})
    objective: str | None = None
    structures: list[str] = []
    packs: list[str] = []
    for label in labels:
        if label not in mapping:
            raise ValueError(f"unknown legacy task label: {label}")
        item = mapping[label]
        objective = objective or item.get("objective")
        structures.extend(item.get("structures", []))
        packs.append(label)
    return objective, unique(structures), unique(packs)


def axes_to_packs(
    objective: str | None,
    structures: Iterable[str],
    taxonomy: dict[str, Any],
) -> list[str]:
    packs: list[str] = []
    if objective:
        objective_spec = taxonomy.get("objectives", {}).get(objective)
        if not objective_spec:
            raise ValueError(f"unknown objective: {objective}")
        packs.append(objective_spec.get("legacy_pack"))
    for structure in structures:
        structure_spec = taxonomy.get("structures", {}).get(structure)
        if not structure_spec:
            raise ValueError(f"unknown structure: {structure}")
        packs.append(structure_spec.get("supplemental_pack"))
    return unique(packs)


def classification_task_pack_budget(router: dict[str, Any]) -> int:
    """Return the Router-authoritative classified task-pack loading budget."""
    contract = router.get("classification_contract", {}) or {}
    value = contract.get("task_pack_budget")
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(
            "router classification_contract.task_pack_budget must be a positive integer"
        )
    return value


def ordered_modules(paths: Iterable[str], manifest: dict[str, Any], workflow_order: Iterable[str]) -> list[str]:
    order = list(workflow_order)
    rank = {name: index for index, name in enumerate(order)}
    module_to_path = {
        name: spec.get("path") for name, spec in manifest.get("modules", {}).items() if isinstance(spec, dict)
    }
    path_rank = {path: rank.get(name, 10_000) for name, path in module_to_path.items()}
    modules = unique(path for path in paths if path.startswith("modules/"))
    return sorted(modules, key=lambda path: (path_rank.get(path, 10_000), modules.index(path)))


def close_module_dependencies(
    modules: Iterable[str],
    available_artifacts: set[str],
    manifest: dict[str, Any],
    workflow_order: Iterable[str],
    input_profile: str | None = None,
) -> list[str]:
    """Add unique unconditional upstream producers when current artifact state is supplied."""
    module_specs = manifest.get("modules", {})
    path_to_name = {
        spec.get("path"): name for name, spec in module_specs.items() if isinstance(spec, dict)
    }
    producers: dict[str, list[str]] = {}
    for name, spec in module_specs.items():
        if not isinstance(spec, dict):
            continue
        for artifact in spec.get("output_profiles", {}).get(input_profile, spec.get("outputs", [])):
            producers.setdefault(str(artifact), []).append(name)
    selected = set(modules)
    external = set(manifest.get("external_artifacts", []))
    while True:
        produced = set(available_artifacts)
        changed = False
        for path in ordered_modules(selected, manifest, workflow_order):
            name = path_to_name.get(path)
            if not name:
                continue
            spec = module_specs[name]
            for artifact in spec.get("input_profiles", {}).get(input_profile, spec.get("inputs", [])):
                if artifact in produced or artifact in external:
                    continue
                candidates = producers.get(str(artifact), [])
                if len(candidates) != 1:
                    continue
                producer_path = module_specs[candidates[0]].get("path")
                if producer_path and producer_path not in selected:
                    selected.add(producer_path)
                    changed = True
            produced.update(spec.get("output_profiles", {}).get(input_profile, spec.get("outputs", [])))
        if not changed:
            return ordered_modules(selected, manifest, workflow_order)


def prerequisite_report(
    modules: Iterable[str],
    available_artifacts: set[str],
    manifest: dict[str, Any],
    preprocessing_decision: str | None = None,
    input_profile: str | None = None,
) -> tuple[list[str], list[str]]:
    missing: list[str] = []
    produced = set(available_artifacts)
    path_to_module = {
        spec.get("path"): name for name, spec in manifest.get("modules", {}).items() if isinstance(spec, dict)
    }
    for path in modules:
        name = path_to_module.get(path)
        if not name:
            continue
        spec = manifest["modules"][name]
        for artifact in spec.get("input_profiles", {}).get(input_profile, spec.get("inputs", [])):
            if artifact not in produced and artifact not in manifest.get("external_artifacts", []):
                missing.append(f"{name}:{artifact}")
        if preprocessing_decision == "project_level" and input_profile != "mechanism":
            conditional = spec.get("conditional_inputs", {}) or {}
            if "preprocessing_workbook" in conditional and "preprocessing_workbook" not in produced:
                missing.append(f"{name}:preprocessing_workbook")
        produced.update(spec.get("output_profiles", {}).get(input_profile, spec.get("outputs", [])))
    return unique(missing), sorted(produced)


def highest_scope(scopes: Iterable[str]) -> str | None:
    valid = [scope for scope in scopes if scope in SCOPE_RANK]
    return max(valid, key=SCOPE_RANK.get) if valid else None


def gate_plan(
    gate_names: Iterable[str],
    manifest: dict[str, Any],
    delivery_scope: str | None,
) -> list[dict[str, Any]]:
    plans: list[dict[str, Any]] = []
    for name in unique(gate_names):
        spec = manifest.get("utility_gates", {}).get(name)
        if not isinstance(spec, dict):
            raise ValueError(f"unknown utility gate: {name}")
        command = str(spec.get("command", ""))
        if delivery_scope:
            command = command.replace("<delivery_scope>", delivery_scope)
        if delivery_scope in spec.get("read_only_delivery_scopes", []):
            command = command.replace(" --write", "")
        plans.append({
            "name": name,
            "path": spec.get("path"),
            "command": command,
            "delivery_scope": delivery_scope,
            "inputs": list(spec.get("inputs", [])),
            "outputs": list(spec.get("outputs_by_delivery_scope", {}).get(delivery_scope, spec.get("outputs", []))),
        })
    return plans



def route_boundary_roles(intents: Iterable[str], router: dict[str, Any]) -> set[str]:
    roles: set[str] = set()
    for intent in intents:
        roles.update(str(item) for item in (router.get("routing", {}).get(intent, {}) or {}).get("boundary_roles", []))
    return roles


def artifact_condition_met(available: set[str], condition: dict[str, Any] | None) -> bool:
    condition = condition or {}
    if set(condition.get("any", [])) & available:
        return True
    return any(set(group).issubset(available) for group in condition.get("all_groups", []))


def module_path(manifest: dict[str, Any], module_name: str) -> str:
    spec = manifest.get("modules", {}).get(module_name)
    if not isinstance(spec, dict) or not spec.get("path"):
        raise ValueError(f"unknown module in runtime segment: {module_name}")
    return str(spec["path"])


def strip_modules_at_or_after(
    paths: Iterable[str],
    manifest: dict[str, Any],
    workflow_order: Iterable[str],
    start_module: str,
) -> list[str]:
    order = list(workflow_order)
    if start_module not in order:
        raise ValueError(f"runtime segment start module is not in workflow order: {start_module}")
    rank = {name: index for index, name in enumerate(order)}
    path_to_name = {
        str(spec.get("path")): name
        for name, spec in manifest.get("modules", {}).items()
        if isinstance(spec, dict) and spec.get("path")
    }
    start_rank = rank[start_module]
    return [
        item for item in paths
        if item not in path_to_name or rank.get(path_to_name[item], 10_000) < start_rank
    ]


def remove_named_modules(paths: Iterable[str], manifest: dict[str, Any], names: Iterable[str]) -> list[str]:
    blocked = {module_path(manifest, name) for name in names}
    return [item for item in paths if item not in blocked]


def runtime_segment(name: str, router: dict[str, Any]) -> dict[str, Any]:
    segment = dict((router.get("runtime_segments", {}) or {}).get(name, {}) or {})
    if not segment:
        raise ValueError(f"missing runtime segment: {name}")
    canonical = segment.get("canonical_route")
    if canonical:
        route = (router.get("routing", {}) or {}).get(canonical)
        if not isinstance(route, dict):
            raise ValueError(f"runtime segment canonical route missing: {name} -> {canonical}")
        for key in ("terminal_outputs", "pre_delivery_gates", "delivery_scope", "formal_delivery", "pause_for_user_execution"):
            if key not in segment and key in route:
                segment[key] = route[key]
    return segment


def segment_result(
    segment: dict[str, Any],
    paths: list[str],
) -> tuple[list[str], list[str], list[str], list[str], bool, bool]:
    scope = segment.get("delivery_scope")
    return (
        paths,
        list(segment.get("terminal_outputs", [])),
        [str(scope)] if scope else [],
        list(segment.get("pre_delivery_gates", [])),
        bool(segment.get("formal_delivery", False)),
        bool(segment.get("pause_for_user_execution", False) or segment.get("pause_state")),
    )


def apply_model_approval_boundary(
    intents: list[str],
    paths: list[str],
    outputs: list[str],
    scopes: list[str],
    gates: list[str],
    formal_delivery: bool,
    pause: bool,
    available: set[str],
    router: dict[str, Any],
    manifest: dict[str, Any],
    workflow_order: Iterable[str],
) -> tuple[list[str], list[str], list[str], list[str], bool, bool, bool]:
    """Stop before task code until the declarative Model Approval segment is satisfied."""
    if "model_approval" not in route_boundary_roles(intents, router):
        return paths, outputs, scopes, gates, formal_delivery, pause, False
    segment = runtime_segment("model_approval_pending", router)
    if artifact_condition_met(available, segment.get("satisfied_when")):
        return paths, outputs, scopes, gates, formal_delivery, pause, False
    paths = strip_modules_at_or_after(
        paths, manifest, workflow_order, str(segment["stop_before_module"])
    )
    for required in segment.get("required_load", []):
        if required not in paths:
            paths.append(str(required))
    paths, outputs, scopes, gates, formal_delivery, pause = segment_result(segment, paths)
    return paths, outputs, scopes, gates, formal_delivery, pause, True


def apply_preprocessing_boundary(
    intents: list[str],
    paths: list[str],
    outputs: list[str],
    scopes: list[str],
    gates: list[str],
    formal_delivery: bool,
    pause: bool,
    available: set[str],
    decision: str | None,
    router: dict[str, Any],
    manifest: dict[str, Any],
    workflow_order: Iterable[str],
) -> tuple[list[str], list[str], list[str], list[str], bool, bool]:
    """Apply the declarative project-level preprocessing execution boundary."""
    if decision is not None and decision not in VALID_PREPROCESSING_DECISIONS:
        raise ValueError(f"unknown preprocessing decision: {decision}")
    segment = runtime_segment("preprocessing", router)
    stage_path = module_path(manifest, str(segment["stage_module"]))
    if decision in {"not_needed", "question_local"}:
        return [item for item in paths if item != stage_path], outputs, scopes, gates, formal_delivery, pause
    if decision != "project_level" or "preprocessing" not in route_boundary_roles(intents, router):
        return paths, outputs, scopes, gates, formal_delivery, pause
    if artifact_condition_met(available, segment.get("satisfied_when")):
        return [item for item in paths if item != stage_path], outputs, scopes, gates, formal_delivery, pause
    paths = strip_modules_at_or_after(
        paths, manifest, workflow_order, str(segment["stop_before_module"])
    )
    if stage_path not in paths:
        paths.append(stage_path)
    return segment_result(segment, paths)


def apply_user_execution_boundary(
    intents: list[str],
    paths: list[str],
    outputs: list[str],
    scopes: list[str],
    gates: list[str],
    formal_delivery: bool,
    pause: bool,
    available: set[str],
    router: dict[str, Any],
    manifest: dict[str, Any],
    workflow_order: Iterable[str],
    *,
    project_result_prerequisites: Iterable[str] = (),
) -> tuple[list[str], list[str], list[str], list[str], bool, bool]:
    """Select the next declarative user-executed segment without crossing its boundary."""
    roles = route_boundary_roles(intents, router)
    primary = runtime_segment("primary_execution", router)
    analysis = runtime_segment("analysis_execution", router)
    final = runtime_segment("full_workflow_resume", router)
    primary_accepted = artifact_condition_met(available, primary.get("satisfied_when"))
    analysis_accepted = artifact_condition_met(available, analysis.get("satisfied_when"))
    solve_path = module_path(manifest, str(primary["stage_module"]))
    analysis_path = module_path(manifest, str(analysis["stage_module"]))

    def primary_segment(current: list[str]):
        current = strip_modules_at_or_after(
            current, manifest, workflow_order, str(primary["stop_before_module"])
        )
        if solve_path not in current:
            current.append(solve_path)
        return segment_result(primary, current)

    def analysis_segment(current: list[str]):
        current = strip_modules_at_or_after(
            current, manifest, workflow_order, str(analysis["reset_from_module"])
        )
        if analysis_path not in current:
            current.append(analysis_path)
        return segment_result(analysis, current)

    if "full_workflow_resume" in roles:
        if not primary_accepted:
            return primary_segment(paths)
        if not analysis_accepted:
            return analysis_segment(paths)
        if project_result_prerequisites:
            return segment_result({}, ["core/bootstrap.yaml", *router.get("default_load", [])])
        paths = strip_modules_at_or_after(paths, manifest, workflow_order, "solve_validate")
        paths.extend(str(item) for item in final.get("final_load", []))
        return segment_result(final, paths)

    if "analysis_execution" in roles:
        if not primary_accepted:
            return primary_segment(paths)
        if not analysis_accepted:
            return analysis_segment(paths)
    if "primary_execution" in roles and not primary_accepted:
        return primary_segment(paths)
    return paths, outputs, scopes, gates, formal_delivery, pause


def resolve_workflow(
    intents: str | Iterable[str] | None = None,
    *,
    request: str | None = None,
    objective: str | None = None,
    structures: Iterable[str] = (),
    capabilities: Iterable[str] = (),
    primary: str | None = None,
    secondary: Iterable[str] = (),
    competition: str | None = None,
    available_artifacts: Iterable[str] | None = None,
    preprocessing_decision: str | None = None,
    solver_backend: str | None = None,
    project_result_prerequisites: tuple[str, ...] = (),
    figure_request: str | None = None,
    paper_request: str | None = None,
    router_path: Path = ROUTER_PATH,
    manifest_path: Path = MANIFEST_PATH,
    taxonomy_path: Path = TAXONOMY_PATH,
    competition_path: Path = COMPETITION_PATH,
) -> dict[str, Any]:
    bootstrap = load_yaml(BOOTSTRAP_PATH)
    router = load_yaml(router_path)
    manifest = load_yaml(manifest_path)
    backend_contract = load_yaml(EXECUTION_PATH).get("solver_backends", {})
    if solver_backend is not None and solver_backend not in backend_contract.get("request_values", []):
        raise ValueError(f"unknown solver backend: {solver_backend}")
    code_aliases = load_yaml(OUTPUT_PATH).get("solver_artifact_aliases", {})
    workflow_order = list((router.get("execution_contract", {}) or {}).get("workflow_order", []))
    if not workflow_order:
        raise ValueError("router execution_contract.workflow_order is required")
    taxonomy: dict[str, Any] | None = None

    def get_taxonomy() -> dict[str, Any]:
        nonlocal taxonomy
        if taxonomy is None:
            taxonomy = load_yaml(taxonomy_path)
        return taxonomy

    explicit_intents = [intents] if isinstance(intents, str) else list(intents or [])
    inferred_intents = infer_intents(request or "", router)
    paper_routes = set((router.get("paper_carrier_disambiguation", {}) or {}).get("explicit_keywords", {}))
    if paper_routes.intersection(explicit_intents):
        inferred_intents = [name for name in inferred_intents
                            if name not in paper_routes or name in explicit_intents]
    resolved_intents = unique(explicit_intents + inferred_intents)
    if review_only_request(request or "", router) and set(explicit_intents) - {"review"}:
        raise ValueError("explicit intent conflicts with review-only request; resolve review without write actions")
    if not resolved_intents:
        raise ValueError("no workflow intent resolved; pass an intent or --request")
    figure_text = figure_request or request or ""
    figure_outputs = None
    if set(resolved_intents) <= {"figures", "editable_mechanism_diagram"}:
        figure_outputs = figure_request_outputs(figure_text, router.get("figure_delivery_policy", {}))
    if figure_outputs and "figures" not in resolved_intents:
        resolved_intents.append("figures")
    if (figure_outputs and figure_outputs[0] == "separate" and "editable_mechanism_diagram" not in resolved_intents
            and re.search(router["figure_delivery_policy"]["editable_backend"], figure_text, re.IGNORECASE)):
        resolved_intents.append("editable_mechanism_diagram")
    unknown_intents = [name for name in resolved_intents if name not in router.get("routing", {})]
    if unknown_intents:
        valid = ", ".join(sorted(router.get("routing", {})))
        raise ValueError(f"unknown intents {unknown_intents}; choose from {valid}")
    if preprocessing_decision is not None and preprocessing_decision not in VALID_PREPROCESSING_DECISIONS:
        raise ValueError(f"unknown preprocessing decision: {preprocessing_decision}")

    secondary_list = list(secondary)
    structure_inputs = list(structures)
    capability_inputs = list(capabilities)
    classification_requested = bool(primary or secondary_list or objective or structure_inputs or capability_inputs)
    if classification_requested:
        taxonomy_data = get_taxonomy()
        legacy_objective, legacy_structures, legacy_packs = legacy_to_axes(primary, secondary_list, taxonomy_data)
        objective = objective or legacy_objective
        structures = unique([*legacy_structures, *structure_inputs])
        max_structures = int(taxonomy_data.get("classification_contract", {}).get("structures_max_items", 3))
        if len(structures) > max_structures:
            raise ValueError(f"at most {max_structures} structures are allowed")
        allowed_capabilities = set(taxonomy_data.get("capabilities", {}))
        capability_list = unique(capability_inputs)
        unknown_capabilities = sorted(set(capability_list) - allowed_capabilities)
        if unknown_capabilities:
            raise ValueError(f"unknown capabilities: {unknown_capabilities}")
        task_packs = unique([*legacy_packs, *axes_to_packs(objective, structures, taxonomy_data)])
        task_pack_budget = classification_task_pack_budget(router)
        if len(task_packs) > task_pack_budget:
            raise ValueError(
                f"resolved task packs ({len(task_packs)}) exceed "
                f"router task_pack_budget={task_pack_budget}"
            )
    else:
        structures = []
        capability_list = []
        task_packs = []

    available_set = {code_aliases.get(item, item) for item in (available_artifacts or ())}
    if "accepted_preprocessing_workbook" in available_set:
        available_set.add("preprocessing_workbook")
    paths: list[str] = ["core/bootstrap.yaml"]
    module_terminal_outputs: list[str] = []
    formal_delivery = False
    route_scopes: list[str] = []
    explicit_gates: list[str] = []
    pause_for_user_execution = False
    resource_fallbacks = []
    for intent in resolved_intents:
        route = router["routing"][intent]
        paths.extend(router.get("default_load", []))
        paths.extend(route.get("load", []))
        paths.extend(route.get("then", []))
        module_terminal_outputs.extend(route.get("terminal_outputs", []))
        formal_delivery = formal_delivery or bool(route.get("formal_delivery"))
        if route.get("delivery_scope"):
            route_scopes.append(route["delivery_scope"])
        explicit_gates.extend(route.get("pre_delivery_gates", []))
        pause_for_user_execution = pause_for_user_execution or bool(route.get("pause_for_user_execution"))
        if route.get("load_competition_pack"):
            pack, fallback = available_competition_pack(competition, load_yaml(competition_path))
            if pack:
                paths.append(pack)
            if fallback and fallback not in resource_fallbacks:
                resource_fallbacks.append(fallback)
        if route.get("load_classified_task_packs") and task_packs:
            # Task packs refine the general classifier; explicit classification is not
            # a prerequisite for starting a fresh problem analysis/model-design route.
            paths.extend(f"packs/task/{label}.md" for label in task_packs)
    if any(router["routing"][name].get("load_proposition_pack") for name in resolved_intents):
        paths.append("packs/artifact/proposition_proof.md")
    if "full_submission" in resolved_intents:
        explicit_gates.append("submission_package_validation")

    (
        paths,
        module_terminal_outputs,
        route_scopes,
        explicit_gates,
        formal_delivery,
        pause_for_user_execution,
        model_approval_pause,
    ) = apply_model_approval_boundary(
        resolved_intents,
        paths,
        module_terminal_outputs,
        route_scopes,
        explicit_gates,
        formal_delivery,
        pause_for_user_execution,
        available_set,
        router,
        manifest,
        workflow_order,
    )

    preprocessing_pause = False
    if not model_approval_pause:
        paths, module_terminal_outputs, route_scopes, explicit_gates, formal_delivery, pause_for_user_execution = apply_preprocessing_boundary(
            resolved_intents,
            paths,
            module_terminal_outputs,
            route_scopes,
            explicit_gates,
            formal_delivery,
            pause_for_user_execution,
            available_set,
            preprocessing_decision,
            router,
            manifest,
            workflow_order,
        )
        preprocessing_pause = (
            preprocessing_decision == "project_level"
            and "modules/03_data_preprocessing.md" in paths
            and not {"accepted_preprocessing_workbook", "preprocessing_workbook"}.intersection(available_set)
        )
        if not preprocessing_pause:
            paths, module_terminal_outputs, route_scopes, explicit_gates, formal_delivery, pause_for_user_execution = apply_user_execution_boundary(
                resolved_intents,
                paths,
                module_terminal_outputs,
                route_scopes,
                explicit_gates,
                formal_delivery,
                pause_for_user_execution,
                available_set,
                router,
                manifest,
                workflow_order,
                project_result_prerequisites=project_result_prerequisites,
            )
    delivery_scope = highest_scope(route_scopes)
    artifact_profile = "mechanism" if delivery_scope == "mechanism" else None
    module_paths = ordered_modules(paths, manifest, workflow_order)
    dependency_closure_applied = available_artifacts is not None
    if dependency_closure_applied:
        module_paths = close_module_dependencies(
            module_paths, available_set, manifest, workflow_order,
            input_profile=artifact_profile,
        )
        paths.extend(module_paths)
    non_modules = [path for path in unique(paths) if not path.startswith("modules/")]
    ordered = unique([*non_modules, *module_paths])
    if formal_delivery:
        module_terminal_outputs.append("model_paper_framework")
        # Design/framework outputs are intermediate work products, not final delivery.
        # Run generic formal-delivery gates only for actual paper/review/submission scopes.
        if delivery_scope != "design":
            explicit_gates.extend(router.get("execution_contract", {}).get("formal_delivery_gates", []))
    gates = gate_plan(explicit_gates, manifest, delivery_scope)
    composition = figure_delivery_plan(figure_outputs, router, manifest, preprocessing_decision) if figure_outputs else None
    if (composition and composition["deliveries"][0]["delivery_scope"] == "mechanism"
            and "editable_mechanism_diagram" in resolved_intents):
        # Shared semantic governance runs once; recheck each requested physical output in its own scope.
        mechanism_sync = next(gate for gate in composition["deliveries"][0]["pre_delivery_gates"]
                              if gate["name"] == "project_sync")
        numeric_sync_index = next(index for index, gate in enumerate(gates) if gate["name"] == "project_sync")
        gates.insert(numeric_sync_index, mechanism_sync)

    missing, produced_after_modules = prerequisite_report(
        module_paths, available_set, manifest, preprocessing_decision,
        input_profile=artifact_profile,
    )
    missing.extend(project_result_prerequisites)
    available_after_plan = set(produced_after_modules)
    terminal_outputs = unique(module_terminal_outputs)
    for gate in gates:
        for artifact in gate["inputs"]:
            if artifact not in available_after_plan and artifact not in manifest.get("external_artifacts", []):
                missing.append(f"gate:{gate['name']}:{artifact}")
        available_after_plan.update(gate["outputs"])
        terminal_outputs.extend(gate["outputs"])

    pause_state = None
    if model_approval_pause:
        pause_state = "awaiting_model_approval"
    elif preprocessing_pause:
        pause_state = "awaiting_user_preprocessing"
    elif pause_for_user_execution:
        pause_state = "awaiting_user_execution"

    plan = {
        "version": bootstrap.get("skill_version", router.get("version")),
        "intents": resolved_intents,
        "preprocessing_decision": preprocessing_decision,
        "classification": {
            "objective": objective,
            "structures": structures,
            "legacy_task_packs": task_packs,
            "capabilities": capability_list,
        },
        "competition": competition,
        "delivery_scope": delivery_scope,
        "dependency_closure_applied": dependency_closure_applied,
        "modules": module_paths,
        "packs": [item for item in ordered if item.startswith("packs/")],
        "templates": [item for item in ordered if item.startswith("templates/")],
        "contracts": [item for item in ordered if item.startswith("core/")],
        "load_order": ordered,
        "module_terminal_outputs": unique(module_terminal_outputs),
        "pre_delivery_gates": gates,
        "terminal_outputs": unique(terminal_outputs),
        "missing_prerequisites": unique(missing),
        "available_after_modules": produced_after_modules,
        "available_after_plan": sorted(available_after_plan),
        "sync_required_before_delivery": any(gate["name"] == "project_sync" for gate in gates),
        "pause_for_model_approval": model_approval_pause,
        "pause_for_user_execution": pause_for_user_execution,
        "pause_state": pause_state,
        "task_code_execution_allowed": False,
    }
    if "modules/05_writing/latex.md" in plan["load_order"]:
        profiles = load_yaml(competition_path)
        supported = profiles.get("default_latex_template", {}).get("supported_intents", [])
        explicit = router["paper_carrier_disambiguation"]["explicit_keywords"]
        carrier_request = (paper_request or request or "").casefold()
        word_only = any(re.search(r"(?<![a-z0-9_])" + re.escape(token.casefold()) + r"(?![a-z0-9_])", carrier_request)
                        for token in explicit["docx"]) and not any(token.casefold() in carrier_request for token in explicit["latex"])
        if set(supported).intersection(resolved_intents) and not (word_only and "latex" not in resolved_intents):
            plan["paper_template"] = paper_template(competition, profiles)
    if composition:
        plan["figure_composition"] = composition
    if resource_fallbacks:
        plan["resource_fallbacks"] = resource_fallbacks
    if solver_backend is None:
        return code_artifact_projection(plan, {value: key for key, value in code_aliases.items()})
    plan["solver_backend"] = {
        "request": solver_backend,
        "resolved": solver_backend if solver_backend in backend_contract.get("resolved_values", []) else None,
        "source": "explicit",
        "environment_verified": False,
    }
    if solver_backend == "auto":
        if any(module in module_paths for module in ("modules/03_solve_validate.md", "modules/03_result_analysis.md")):
            plan["missing_prerequisites"] = unique([*plan["missing_prerequisites"], "solver_backend_selection"])
    else:
        add_solver_resources(plan, [solver_backend])
    return plan


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("intents", nargs="*")
    parser.add_argument("--request")
    parser.add_argument("--objective")
    parser.add_argument("--structures", nargs="*", default=[])
    parser.add_argument("--capabilities", nargs="*", default=[])
    parser.add_argument("--primary", help="legacy compatibility label")
    parser.add_argument("--secondary", nargs="*", default=[], help="legacy compatibility labels")
    parser.add_argument("--competition")
    parser.add_argument("--available-artifacts", nargs="*", default=None)
    parser.add_argument("--preprocessing-decision", choices=sorted(VALID_PREPROCESSING_DECISIONS))
    parser.add_argument("--solver-backend", choices=["auto", "python", "matlab"])
    args = parser.parse_args()
    try:
        plan = resolve_workflow(
            args.intents,
            request=args.request,
            objective=args.objective,
            structures=args.structures,
            capabilities=args.capabilities,
            primary=args.primary,
            secondary=args.secondary,
            competition=args.competition,
            available_artifacts=args.available_artifacts,
            preprocessing_decision=args.preprocessing_decision,
            solver_backend=args.solver_backend,
        )
    except (ValueError, FileNotFoundError) as exc:
        raise SystemExit(str(exc)) from exc
    print(yaml.safe_dump(plan, allow_unicode=True, sort_keys=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
