from copy import deepcopy
import base64
import hashlib
from io import BytesIO
import json
import subprocess
import sys
import tempfile
from textwrap import indent
import unittest
from pathlib import Path

import yaml
import openpyxl

from current_reading_behavior import (
    VerifiedCheckout, authority_differences, compare, compare_case, current_artifact_outputs, current_classification,
    current_runtime_assurance, differences, model_approval_errors, release_differences,
)
from reading_plan_observer import worker
from shared_template_expectations import (
    CHART, RESULT_QA, CURRENT_FALLBACK_TRIGGERS, FIGURE, MATLAB_README, MECHANISM_REVIEW, PRIOR_FALLBACK_TRIGGERS,
    PRIOR_QUESTION_BRANCHES, PRIOR_GENERIC_MANUALS, PRIOR_REVIEW_FIGURE_HEADINGS, PRIOR_PUBLICATION_HEADING,
    PRIOR_FIGURE_PROFILE_HEADINGS, PRIOR_PREPROCESSING_FIGURE_HEADING, PUBLICATION_HEADING,
    REVIEW_FIGURE_HEADINGS, MECHANISM_HEADING, RUNTIME, figure_profile_specs, question_conditions,
)

ROOT = Path(__file__).resolve().parents[1]


class AuthorityVersionTransitionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory(prefix="p2-authority-versions-")
        cls.addClassCleanup(temporary.cleanup)
        cls.checkouts = {}
        cls.runtime_checkouts = {}
        cls.state_checkouts = {}
        cls.reasoning_checkouts = {}
        versions = [(version, "3.0.0", "9.0.0", "2.0.0", "2.0.0")
                    for version in ("1.8.0", "2.0.0", "9.0.0")]
        versions.extend(("2.0.0", runtime, "9.0.0", "2.0.0", "2.0.0") for runtime in ("2.5.0", "9.0.0"))
        versions.extend(("2.0.0", "3.0.0", state, transition, "2.0.0")
                        for state, transition in (("8.16.0", "1.7.0"), ("9.1.0", "2.1.0")))
        versions.extend(("2.0.0", "3.0.0", "9.0.0", "2.0.0", reasoning)
                        for reasoning in ("1.11.0", "9.0.0", None))
        for version, runtime, state, transition, reasoning in versions:
            root = Path(temporary.name) / f"claim-{version}-runtime-{runtime}-state-{state}-{transition}-reasoning-{reasoning}"
            retired = ["problem_types_by_subproblem"] if runtime == "2.5.0" else []
            figure_roles = (("preprocessing_matlab_script", "matlab_scripts") if runtime == "2.5.0"
                            else ("preprocessing_plot_script", "figure_scripts"))
            figure_outputs = [figure_roles[0], "preprocessing_figures", figure_roles[1],
                              "figure_contracts", "approved_figures", "model_paper_framework"]
            (root / "core").mkdir(parents=True)
            sources = {
                "bootstrap.yaml": {"skill_version": "fixture"},
                "runtime_assurance_contract.yaml": {
                    "version": runtime, "authority_fingerprint": {"ordered_sources": []}},
                "project_state.schema.yaml": {"version": state},
                "state_transition_contract.yaml": {"version": transition},
                "writing_reasoning_contract.yaml": ({"schema_version": reasoning}
                                                    if reasoning is not None else {"version": "2.0.0"}),
                "module_manifest.yaml": {
                    "artifact_catalog": {name: "旧版题型标签兼容派生输出" for name in retired},
                    "modules": {"problem_audit": {"path": "modules/01_problem_audit.md",
                        "outputs": ["requirement_map", *retired, "data_schema"]},
                        "figure_evidence": {"path": "modules/04_figure_evidence.md",
                            "outputs": [*figure_outputs, "result_figures", "evidence_map"]}}},
                "workflow_router.yaml": {"routing": {"figures": {"terminal_outputs": figure_outputs}}},
                "output_contract.yaml": {"project_sync": {"plotting_backend_contract": {"stage_roles": {
                    "figure_scripts": {"python": "plot_scripts", "matlab": "matlab_scripts"},
                    "preprocessing_plot_script": {
                        "python": "preprocessing_python_plot_script", "matlab": "preprocessing_matlab_script"},
                }}}},
                "claim_consumption_contract.yaml": {"version": version},
                "task_taxonomy.yaml": {
                    "objectives": {"optimization": {"legacy_pack": "optimization"},
                                   "explanation": {"legacy_pack": "mechanism"}},
                    "structures": {"scheduling": {"supplemental_pack": "scheduling"},
                                   "physical_mechanism": {"supplemental_pack": "mechanism"}}},
            }
            for name, payload in sources.items():
                (root / "core" / name).write_text(yaml.safe_dump(payload), encoding="utf-8", newline="\n")
            git = ["git", "-C", str(root), "-c", "core.autocrlf=false",
                   "-c", "user.name=Test", "-c", "user.email=test@example.org"]
            subprocess.check_output([*git, "init", "--quiet"])
            subprocess.check_output([*git, "add", "core"])
            subprocess.check_output([*git, "commit", "--quiet", "-m", "Freeze authority version fixture"])
            pin = subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip()
            checkout = VerifiedCheckout(root, pin)
            if state == "9.0.0" and transition == "2.0.0" and reasoning == "2.0.0":
                if runtime == "3.0.0":
                    cls.checkouts[version] = checkout
                if version == "2.0.0":
                    cls.runtime_checkouts[runtime] = checkout
            if version == "2.0.0" and runtime == "3.0.0" and reasoning == "2.0.0":
                cls.state_checkouts[(state, transition)] = checkout
            if (version, runtime, state, transition) == ("2.0.0", "3.0.0", "9.0.0", "2.0.0"):
                cls.reasoning_checkouts[reasoning] = checkout

    @staticmethod
    def versions(claim_version, runtime="3.0.0", state="9.0.0", transition="2.0.0", reasoning="2.0.0"):
        return {"skill": "fixture", "project_state": state, "claim_consumption": claim_version,
                "state_transition": transition, "runtime_assurance": runtime, "writing_reasoning": reasoning}

    def test_only_the_approved_claim_transition_is_removed(self):
        for before, after in (("1.8.0", "2.0.0"), ("2.0.0", "2.0.0")):
            with self.subTest(before=before, after=after):
                self.assertEqual(authority_differences(self.versions(before), self.versions(after),
                    self.checkouts[before], self.checkouts[after]), [])
        for before, after in (("1.8.0", "9.0.0"), ("9.0.0", "2.0.0"), ("2.0.0", "1.8.0")):
            with self.subTest(before=before, after=after):
                self.assertEqual(authority_differences(self.versions(before), self.versions(after),
                    self.checkouts[before], self.checkouts[after]), ["claim_consumption"])
        changed = self.versions("2.0.0")
        changed["state_transition"] = "2.1.0"
        self.assertEqual(authority_differences(self.versions("1.8.0"), changed,
            self.checkouts["1.8.0"], self.checkouts["2.0.0"]), ["state_transition"])

    def test_state_and_transition_versions_require_both_git_sources(self):
        old_key, new_key = ("8.16.0", "1.7.0"), ("9.0.0", "2.0.0")
        old, new = (self.state_checkouts[key] for key in (old_key, new_key))
        reports = [self.versions("2.0.0", state=key[0], transition=key[1]) for key in (old_key, new_key)]
        self.assertEqual(authority_differences(*reports, old, new), [])
        for side in (0, 1):
            for field in ("project_state", "state_transition"):
                changed = deepcopy(reports)
                changed[side][field] = "unregistered"
                with self.subTest(side=side, field=field):
                    self.assertIn(field, authority_differences(*changed, old, new))
        unsupported = self.state_checkouts[("9.1.0", "2.1.0")]
        report = self.versions("2.0.0", state="9.1.0", transition="2.1.0")
        self.assertEqual(set(authority_differences(reports[0], report, old, unsupported)),
                         {"project_state", "state_transition"})

    def test_writing_schema_allows_only_the_registered_transition(self):
        for old, new in (("1.11.0", "2.0.0"), ("1.11.0", "1.11.0"), ("2.0.0", "2.0.0")):
            with self.subTest(old=old, new=new):
                reports = [self.versions("2.0.0", reasoning=value) for value in (old, new)]
                self.assertEqual(authority_differences(*reports,
                    self.reasoning_checkouts[old], self.reasoning_checkouts[new]), [])
        for old, new in (("1.11.0", "9.0.0"), ("9.0.0", "2.0.0"), ("2.0.0", "1.11.0")):
            with self.subTest(old=old, new=new):
                reports = [self.versions("2.0.0", reasoning=value) for value in (old, new)]
                self.assertEqual(authority_differences(*reports,
                    self.reasoning_checkouts[old], self.reasoning_checkouts[new]), ["writing_reasoning"])

    def test_writing_schema_reports_must_match_both_git_sources(self):
        old, new = (self.reasoning_checkouts[value] for value in ("1.11.0", "2.0.0"))
        original = [self.versions("2.0.0", reasoning=value) for value in ("1.11.0", "2.0.0")]
        for side in (0, 1):
            for value in (None, "unregistered", "2.0.0" if side == 0 else "1.11.0", 2.0, False):
                reports = deepcopy(original)
                if value is None:
                    del reports[side]["writing_reasoning"]
                else:
                    reports[side]["writing_reasoning"] = value
                with self.subTest(side=side, value=value):
                    self.assertIn("writing_reasoning", authority_differences(*reports, old, new))
        for value in ("1.11.0", "2.0.0", "unregistered"):
            with self.subTest(both_reports=value):
                forged = self.versions("2.0.0", reasoning=value)
                self.assertIn("writing_reasoning", authority_differences(forged, forged, old, new))
        self.assertIn("writing_reasoning", authority_differences(*original, new, new))

    def test_writing_schema_requires_schema_version_in_both_git_sources(self):
        checkouts = [self.reasoning_checkouts[value] for value in ("1.11.0", "2.0.0")]
        reports = [self.versions("2.0.0", reasoning=value) for value in ("1.11.0", "2.0.0")]
        for side in (0, 1):
            incomplete = list(checkouts)
            incomplete[side] = self.reasoning_checkouts[None]
            with self.subTest(side=side), self.assertRaisesRegex(KeyError, "schema_version"):
                authority_differences(*reports, *incomplete)

    def test_retired_output_is_removed_only_for_its_selected_audit_module(self):
        reference, candidate = (self.runtime_checkouts[v] for v in ("2.5.0", "3.0.0"))
        retired = "problem_types_by_subproblem"
        for selected in (False, True):
            before = {"modules": ["modules/01_problem_audit.md"] if selected else [],
                      "available_after_modules": ["data_schema", *([retired] if selected else [])],
                      "available_after_plan": ["data_schema", *([retired] if selected else [])]}
            after = {"modules": list(before["modules"]), "available_after_modules": ["data_schema"],
                     "available_after_plan": ["data_schema"]}
            with self.subTest(selected=selected):
                current_artifact_outputs(before, after, reference, candidate)
                self.assertEqual(before, after)
        base = {"modules": ["modules/01_problem_audit.md"],
                "available_after_modules": ["data_schema", retired],
                "available_after_plan": ["data_schema", retired]}
        current = {**base, "available_after_modules": ["data_schema"], "available_after_plan": ["data_schema"]}
        for field in ("available_after_modules", "available_after_plan"):
            for side in (0, 1):
                rows = [deepcopy(base), deepcopy(current)]
                rows[side][field].append(retired)
                with self.subTest(field=field, side=side), self.assertRaises(ValueError):
                    current_artifact_outputs(*rows, reference, candidate)
            before, after = deepcopy(base), deepcopy(current)
            after[field].append("unregistered")
            current_artifact_outputs(before, after, reference, candidate)
            self.assertIn(field + ".length", differences(before, after))

    def test_observed_claim_versions_must_match_both_git_authorities(self):
        for old, new in (("2.0.0", "2.0.0"), ("1.8.0", "1.8.0"), ("9.0.0", "9.0.0"),
                         (None, "2.0.0"), ("1.8.0", None)):
            with self.subTest(old=old, new=new):
                before, after = self.versions(old), self.versions(new)
                for record in (before, after):
                    if record["claim_consumption"] is None:
                        del record["claim_consumption"]
                self.assertIn("claim_consumption", authority_differences(before, after,
                    self.checkouts["1.8.0"], self.checkouts["2.0.0"]))
        self.assertIn("claim_consumption", authority_differences(
            self.versions("1.8.0"), self.versions("2.0.0"),
            self.checkouts["2.0.0"], self.checkouts["2.0.0"]))

    @staticmethod
    def figure_plans():
        plans = []
        for preprocessing, question in (("preprocessing_matlab_script", "matlab_scripts"),
                                        ("preprocessing_plot_script", "figure_scripts")):
            outputs = [preprocessing, "preprocessing_figures", question,
                       "figure_contracts", "approved_figures", "model_paper_framework"]
            terminal = [*outputs, "semantic_governance_report"]
            plans.append({"modules": ["modules/04_figure_evidence.md"],
                          "available_after_modules": sorted([*outputs, "formula_closure", "result_figures"]),
                          "available_after_plan": sorted([*terminal, "formula_closure", "result_figures"]),
                          "module_terminal_outputs": outputs, "terminal_outputs": terminal,
                          "runtime_plan": {"terminal_outputs": list(terminal)}})
        return plans

    def test_stateless_figure_retirement_checks_sources_and_preserves_current_observation(self):
        reference, candidate = (self.runtime_checkouts[v] for v in ("2.5.0", "3.0.0"))
        before, after = self.figure_plans()
        original_after = deepcopy(after)
        current_artifact_outputs(before, after, reference, candidate)
        self.assertEqual(before, after)
        self.assertEqual(after, original_after)
        self.assertLess(before["available_after_plan"].index("figure_scripts"),
                        before["available_after_plan"].index("formula_closure"))
        self.assertEqual(before["terminal_outputs"][0], "preprocessing_plot_script")
        before, after = self.figure_plans()
        current_artifact_outputs(before, after, candidate, candidate)
        self.assertTrue(differences(before, after))
        for old, new in ((reference, reference), (candidate, reference)):
            with self.subTest(reference=old.commit, candidate=new.commit), self.assertRaises(ValueError):
                current_artifact_outputs(*self.figure_plans(), old, new)

    def test_figure_retirement_does_not_hide_missing_extra_reordered_or_duplicate_outputs(self):
        reference, candidate = (self.runtime_checkouts[v] for v in ("2.5.0", "3.0.0"))
        fields = ("available_after_modules", "available_after_plan", "module_terminal_outputs",
                  "terminal_outputs", "runtime_plan.terminal_outputs")
        for field in fields:
            for side in (0, 1):
                for mutation in ("missing", "extra", "order", "duplicate", "unknown", "wrong_role"):
                    before, after = self.figure_plans()
                    target = (before, after)[side]
                    roles = target["runtime_plan"]["terminal_outputs"] if field.startswith("runtime_plan.") else target[field]
                    if mutation == "missing":
                        roles.pop(0)
                    elif mutation == "extra":
                        roles.append("unexpected_artifact")
                    elif mutation == "order":
                        roles.reverse()
                    elif mutation == "duplicate":
                        roles.append(roles[0])
                    else:
                        original = "matlab_scripts" if side == 0 else "figure_scripts"
                        replacement = ("unknown_figure_role" if mutation == "unknown" else
                                       "figure_scripts" if side == 0 else "matlab_scripts")
                        roles[roles.index(original)] = replacement
                    original_after = deepcopy(after)
                    with self.subTest(field=field, side=side, mutation=mutation):
                        try:
                            current_artifact_outputs(before, after, reference, candidate)
                        except ValueError:
                            pass
                        else:
                            self.assertTrue(differences(before, after))
                        self.assertEqual(after, original_after)

    def test_project_selected_matlab_roles_are_not_retired_stateless_defaults(self):
        reference, candidate = (self.runtime_checkouts[v] for v in ("2.5.0", "3.0.0"))
        before, neutral = self.figure_plans()
        concrete = deepcopy(before)
        current_artifact_outputs(before, concrete, reference, candidate, project_scoped=True)
        self.assertEqual(before, concrete)
        self.assertIn("matlab_scripts", before["terminal_outputs"])
        current_artifact_outputs(before, neutral, reference, candidate, project_scoped=True)
        self.assertTrue(differences(before, neutral))
        reordered = deepcopy(concrete)
        reordered["available_after_plan"].reverse()
        current_artifact_outputs(before, reordered, reference, candidate, project_scoped=True)
        self.assertTrue(differences(before, reordered))


    def test_runtime_metadata_and_envelope_allow_only_the_verified_transition(self):
        for old, new in (("2.5.0", "3.0.0"), ("3.0.0", "3.0.0")):
            with self.subTest(before=old, after=new):
                reference, candidate = (self.runtime_checkouts[version] for version in (old, new))
                self.assertEqual(authority_differences(self.versions("2.0.0", old),
                    self.versions("2.0.0", new), reference, candidate), [])
                before, after = ({"schema_version": version, "status": "pass"} for version in (old, new))
                current_runtime_assurance(before, after, reference, candidate)
                self.assertEqual(before, after)
        for old, new in (("2.5.0", "9.0.0"), ("9.0.0", "3.0.0"), ("3.0.0", "2.5.0")):
            with self.subTest(before=old, after=new):
                reference, candidate = (self.runtime_checkouts[version] for version in (old, new))
                self.assertEqual(authority_differences(self.versions("2.0.0", old),
                    self.versions("2.0.0", new), reference, candidate), ["runtime_assurance"])
                with self.assertRaisesRegex(ValueError, "unregistered runtime assurance"):
                    current_runtime_assurance({"schema_version": old}, {"schema_version": new}, reference, candidate)

    def test_runtime_versions_cannot_be_forged_on_either_surface_or_endpoint(self):
        reference, candidate = (self.runtime_checkouts[version] for version in ("2.5.0", "3.0.0"))
        for side in (0, 1):
            for version in (None, "9.0.0", "3.0.0" if side == 0 else "2.5.0"):
                metadata = [self.versions("2.0.0", "2.5.0"), self.versions("2.0.0", "3.0.0")]
                envelopes = [{"schema_version": "2.5.0"}, {"schema_version": "3.0.0"}]
                if version is None:
                    del metadata[side]["runtime_assurance"]
                    del envelopes[side]["schema_version"]
                else:
                    metadata[side]["runtime_assurance"] = version
                    envelopes[side]["schema_version"] = version
                with self.subTest(side=side, version=version):
                    self.assertIn("runtime_assurance", authority_differences(*metadata, reference, candidate))
                    with self.assertRaisesRegex(ValueError, "differs from its Git authority"):
                        current_runtime_assurance(*envelopes, reference, candidate)
        before = {"schema_version": "2.5.0", "status": "pass", "dependency_closure": ["required"]}
        after = {"schema_version": "3.0.0", "status": "review_required", "dependency_closure": []}
        current_runtime_assurance(before, after, reference, candidate)
        self.assertEqual(differences(before, after), ["dependency_closure.length", "status"])

    def test_legacy_pack_projection_is_recomputed_from_reference_git_taxonomy(self):
        reference, candidate = (self.runtime_checkouts[version] for version in ("2.5.0", "3.0.0"))
        for objective, structures, packs in (
            ("optimization", ["scheduling"], ["optimization", "scheduling"]),
            ("explanation", ["physical_mechanism"], ["mechanism"]),
            (None, [], []),
        ):
            with self.subTest(objective=objective):
                before = {"objective": objective, "structures": structures,
                          "capabilities": [], "legacy_task_packs": packs}
                after = {key: deepcopy(value) for key, value in before.items() if key != "legacy_task_packs"}
                current_classification(before, after, reference, candidate)
                self.assertEqual(before, after)

    def test_pack_retirement_rejects_forged_reference_and_any_candidate_key(self):
        reference, candidate = (self.runtime_checkouts[version] for version in ("2.5.0", "3.0.0"))
        original = {"objective": "optimization", "structures": ["scheduling"],
                    "capabilities": ["requires_feasibility_check"],
                    "legacy_task_packs": ["optimization", "scheduling"]}
        current = {key: deepcopy(value) for key, value in original.items() if key != "legacy_task_packs"}
        for packs in (None, [], ["mechanism"], ["scheduling", "optimization"],
                      ["optimization", "scheduling", "scheduling"]):
            with self.subTest(reference_packs=packs), self.assertRaisesRegex(ValueError, "Git taxonomy projection"):
                current_classification({**original, "legacy_task_packs": packs}, current, reference, candidate)
        with self.assertRaisesRegex(ValueError, "Git taxonomy projection"):
            current_classification(deepcopy(current), current, reference, candidate)
        for packs in (None, [], False, original["legacy_task_packs"]):
            with self.subTest(candidate_packs=packs), self.assertRaisesRegex(ValueError, "must omit legacy_task_packs"):
                current_classification(deepcopy(original), {**current, "legacy_task_packs": packs}, reference, candidate)
        with self.assertRaisesRegex(ValueError, "no registered retirement"):
            current_classification(deepcopy(original), current, candidate, candidate)
        for field, value in (("objective", "explanation"), ("structures", []), ("capabilities", [])):
            with self.subTest(changed_field=field):
                before, after = deepcopy(original), {**current, field: value}
                current_classification(before, after, reference, candidate)
                self.assertTrue(any(path.startswith(field) for path in differences(before, after)))


class CurrentReadingBehaviorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pin = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
        cls.checkout = VerifiedCheckout(ROOT, pin)
        cls.original = worker(ROOT, 0)

    def observe(self, candidate):
        return compare_case(self.original, candidate, self.checkout, self.checkout)

    def test_same_checkout_matches_all_fields(self):
        result = self.observe(self.original)
        self.assertTrue(result["pass"], result)
        self.assertTrue(all(item["delta"] == 0 for item in result["metrics"].values()))

    def test_independent_real_runs_separate_identity_from_business_values(self):
        other = json.loads(subprocess.check_output([
            sys.executable, "-X", "utf8", str(ROOT / "tests/reading_plan_observer.py"),
            "--worker", str(ROOT), "0",
        ], text=True, encoding="utf-8"))
        result = self.observe(other)
        self.assertTrue(result["pass"], result)
        self.assertEqual(result["project_evidence_differences"], [])
        self.assertIn("stages.primary.receipt.run_id", result["execution_identity"]["differences"])
        self.assertFalse(result["execution_identity"]["representation_bytes_are_reading_savings"])

    def test_project_hashes_and_source_inventory_cannot_be_forged(self):
        for mutation in ("snapshot", "reading", "artifact", "missing_input", "changed_input", "wrong_source"):
            with self.subTest(mutation=mutation):
                record = deepcopy(self.original)
                reading = record["plan"]["reading_plan"]
                if mutation == "snapshot":
                    reading["project_snapshot"]["sha256"] = "0" * 64
                elif mutation == "reading":
                    row = next(row for row in reading["read_now"] if row["origin"] == "project")
                    row["sha256"] = "0" * 64
                elif mutation in {"artifact", "wrong_source"}:
                    row = next(row for row in reading["project_sources"]
                               if row["artifact"] == "accepted_solution_workbook")
                    if mutation == "artifact":
                        row["actual_sha256"] = row["expected_sha256"] = "0" * 64
                    else:
                        row["path"] = "问题一求解/问题一结果深化分析.xlsx"
                elif mutation == "missing_input":
                    del record["project_evidence"]["files"]["data.csv"]
                else:
                    record["project_evidence"]["files"]["data.csv"] = base64.b64encode(b"x,y\n0,6\n1,-2\n").decode()
                result = compare_case(record, record, self.checkout, self.checkout)
                self.assertFalse(result["pass"], result)
                self.assertIn("invalid_observation", result)

    def test_rebound_workbook_still_rejects_wrong_value_precision_and_unit(self):
        for cell, value in (("B2", -3), ("B2", -2.00000001), ("C2", "USD")):
            with self.subTest(cell=cell, value=value):
                record = deepcopy(self.original)
                material = record["project_evidence"]
                path = "问题一求解/问题一求解结果.xlsx"
                book = openpyxl.load_workbook(BytesIO(base64.b64decode(material["accepted_workbooks"][path])))
                try:
                    book["核心指标"][cell] = value
                    stream = BytesIO()
                    book.save(stream)
                finally:
                    book.close()
                raw = stream.getvalue()
                encoded = base64.b64encode(raw).decode()
                material["accepted_workbooks"][path] = material["files"][path] = encoded
                for container, name in ((material, "accepted_state"), (material["files"], "state/project_state.yaml")):
                    state = yaml.safe_load(base64.b64decode(container[name]))
                    entry = state["subproblems"]["Q1"]
                    for field in ("artifact_hashes", "validated_artifact_hashes"):
                        entry[field]["solution_workbook"] = hashlib.sha256(raw).hexdigest()
                    container[name] = base64.b64encode(yaml.safe_dump(state, allow_unicode=True).encode()).decode()
                result = compare_case(record, record, self.checkout, self.checkout)
                self.assertFalse(result["pass"], result)
                self.assertIn("binary optimum, decision, unit or precision", result["invalid_observation"])

    def test_rebound_state_cannot_keep_forged_qualified_plan(self):
        for field, value in (("human_model_approval_status", "revoked"),
                             ("approved_semantic_identity_hash", "0" * 64),
                             ("validation_status", "pending"),
                             ("primary_execution_status", "rejected"), ("result_quality_status", "failed"),
                             ("analysis_execution_status", "rejected"), ("result_analysis_status", "failed")):
            with self.subTest(field=field):
                record = deepcopy(self.original)
                files = record["project_evidence"]["files"]
                name = "state/project_state.yaml"
                state = yaml.safe_load(base64.b64decode(files[name]))
                state["subproblems"]["Q1"][field] = value
                raw = yaml.safe_dump(state, allow_unicode=True).encode()
                files[name] = base64.b64encode(raw).decode()
                reading = record["plan"]["reading_plan"]
                digest = hashlib.sha256(raw).hexdigest()
                reading["project_snapshot"]["sha256"] = digest
                for group in ("read_now", "conditional"):
                    for row in reading[group]:
                        if row["origin"] == "project" and row["path"] == name:
                            self.assertEqual(row["selectors"], {})
                            row.update(sha256=digest, source_bytes=len(raw), planned_bytes=len(raw),
                                       ranges=[[1, len(raw.splitlines())]])
                reading["metrics"]["planned_project_read_bytes"] = sum(
                    row["planned_bytes"] for row in reading["read_now"] if row["origin"] == "project")
                result = compare_case(record, record, self.checkout, self.checkout)
                self.assertFalse(result["pass"], result)
                self.assertIn("qualification conflicts with captured State", result["invalid_observation"])

    def test_model_qualification_uses_each_observed_checkout(self):
        state = yaml.safe_load(base64.b64decode(
            self.original["project_evidence"]["files"]["state/project_state.yaml"]))
        entry = state["subproblems"]["Q1"]
        original = deepcopy(entry)
        self.assertEqual(model_approval_errors(self.checkout, "Q1", entry), [])
        with tempfile.TemporaryDirectory(prefix="p2-model-approval-") as directory:
            current = Path(directory) / "current"
            subprocess.check_output([
                "git", "-c", "core.autocrlf=false", "clone", "--quiet", "--local", str(ROOT), str(current),
            ])
            path = "scripts/validate_model_approval.py"
            source = current / path
            raw = source.read_bytes()
            before, after = b'APPROVED = "approved"', b'APPROVED = "explicitly_approved"'
            self.assertEqual(raw.count(before), 1)
            source.write_bytes(raw.replace(before, after, 1))
            git = ["git", "-C", str(current), "-c", "core.autocrlf=false",
                   "-c", "user.name=Test", "-c", "user.email=test@example.org"]
            subprocess.check_output([*git, "add", path])
            subprocess.check_output([*git, "commit", "--quiet", "-m", "test endpoint approval policy"])
            pin = subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip()
            errors = model_approval_errors(VerifiedCheckout(current, pin), "Q1", entry)
            self.assertEqual(errors, [
                "Q1: human_model_approval_status must be 'explicitly_approved', got 'approved'"])
            source.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "working source differs from measured Git tree"):
                model_approval_errors(VerifiedCheckout(current, pin), "Q1", entry)
        self.assertEqual(entry, original)
        self.assertEqual(model_approval_errors(self.checkout, "Q1", entry), [])

    def test_style_startup_selection_and_other_actions(self):
        expected_ids = {9: "style_current", 10: "style_unscoped", 12: "style_figure_drift", 13: "style_no_approval"}
        for index, case_id in expected_ids.items():
            observation = worker(ROOT, index)
            self.assertEqual(observation["id"], case_id)
            checked = compare_case(observation, observation, self.checkout, self.checkout)
            self.assertTrue(checked["pass"], checked)
            for change in ("missing", "event", "profile", "reading", "source_commit", "status", "volume_index"):
                with self.subTest(case=case_id, change=change):
                    altered = deepcopy(observation)
                    plan = altered["plan"]
                    if change == "missing":
                        del plan["startup_reading"]
                    else:
                        plan["startup_reading"][change] = "unexpected"
                    result = compare_case(observation, altered, self.checkout, self.checkout)
                    self.assertFalse(result["pass"], result)
                    self.assertIn("expected the scoped startup", result["invalid_observation"])
        smoothing = worker(ROOT, 11)
        self.assertEqual(smoothing["id"], "style_data_change")
        for original in (smoothing, self.original):
            self.assertNotIn("startup_reading", original["plan"])
            spurious = deepcopy(original)
            spurious["plan"]["startup_reading"] = observation["plan"]["startup_reading"]
            result = compare_case(original, spurious, self.checkout, self.checkout)
            self.assertFalse(result["pass"], result)
            self.assertIn("unexpected startup selection", result["invalid_observation"])

    def test_current_model_prose_keeps_complete_selection_and_other_checks(self):
        path = "modules/02_model_design.md"
        with tempfile.TemporaryDirectory(prefix="p2-current-model-") as directory:
            current = Path(directory) / "current"
            subprocess.check_output([
                "git", "-c", "core.autocrlf=false", "clone", "--quiet", "--local",
                str(ROOT), str(current),
            ])
            source = current / path
            raw = source.read_bytes()
            heading = "## 把模型和结果写入框架\n".encode("utf-8")
            self.assertEqual(raw.count(heading), 1)
            source.write_bytes(raw.replace(heading, heading + "\n测试用说明：共享事实在框架中集中登记。\n".encode("utf-8"), 1))
            git = ["git", "-C", str(current), "-c", "core.autocrlf=false",
                   "-c", "user.name=Test", "-c", "user.email=test@example.org"]
            subprocess.check_output([*git, "add", path])
            subprocess.check_output([*git, "commit", "--quiet", "-m", "test current model prose"])
            pin = subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip()
            checkout = VerifiedCheckout(current, pin)
            observed = json.loads(subprocess.check_output([
                sys.executable, "-X", "utf8", str(ROOT / "tests/reading_plan_observer.py"),
                "--worker", str(current), "0",
            ], text=True, encoding="utf-8"))
            self.assertEqual(observed["id"], "facts_current")
            for captured in (self.original, observed):
                context = captured["plan"]["assurance"]["context"]
                self.assertEqual(context["project_root"], "<PROJECT_ROOT>")
                self.assertEqual(context["state_path"], str(Path("<PROJECT_ROOT>") / "state/project_state.yaml"))
            result = compare_case(self.original, observed, self.checkout, checkout)
            self.assertTrue(result["pass"], result)
            self.assertGreater(result["metrics"]["planned_skill_read_bytes"]["delta"], 0)

            for mutation in ("missing", "shortened", "selector", "source_hash", "source_bytes",
                             "planned_bytes", "reordered", "when", "other_range", "gate",
                             "project_root", "state_path"):
                with self.subTest(mutation=mutation):
                    candidate = deepcopy(observed)
                    reading = candidate["plan"]["reading_plan"]
                    rows = reading["read_now"]
                    index = next(i for i, row in enumerate(rows) if row["path"] == path)
                    row = rows[index]
                    if mutation == "missing":
                        rows.pop(index)
                        reading["metrics"]["planned_skill_read_bytes"] -= row["planned_bytes"]
                    elif mutation in {"shortened", "other_range"}:
                        if mutation == "other_range":
                            row = next(item for item in rows if item["path"] == "core/bootstrap.yaml")
                        lines = checkout.source(row["path"]).splitlines(keepends=True)
                        interval = row["ranges"][-1]
                        omitted = len(lines[interval[1] - 1])
                        interval[1] -= 1
                        row["planned_bytes"] -= omitted
                        reading["metrics"]["planned_skill_read_bytes"] -= omitted
                    elif mutation == "selector":
                        row["selectors"] = {"headings": ["## 把模型和结果写入框架"]}
                    elif mutation == "source_hash":
                        row["sha256"] = "0" * 64
                    elif mutation in {"source_bytes", "planned_bytes"}:
                        row[mutation] += 1
                        if mutation == "planned_bytes":
                            reading["metrics"]["planned_skill_read_bytes"] += 1
                    elif mutation == "reordered":
                        rows[index - 1], rows[index] = rows[index], rows[index - 1]
                    elif mutation == "when":
                        row["when"] = "unregistered_condition"
                    elif mutation in {"project_root", "state_path"}:
                        candidate["plan"]["assurance"]["context"][mutation] = "unregistered_path"
                    else:
                        candidate["plan"]["pre_delivery_gates"].append({"name": "unregistered"})
                    result = compare_case(self.original, candidate, self.checkout, checkout)
                    self.assertFalse(result["pass"], result)
                    self.assertTrue(result.get("reading_differences") or result.get("resolver_differences")
                                    or result.get("invalid_observation"), result)
                    if mutation in {"project_root", "state_path"}:
                        self.assertIn(f"assurance.context.{mutation}", result["resolver_differences"])

    def test_current_figure_sources_and_review_stages_keep_only_declared_changes(self):
        indices = (8, 9, 14, 18)
        current_cases = {index: worker(ROOT, index) for index in indices}
        with tempfile.TemporaryDirectory(prefix="p2-current-figure-") as directory:
            reference = Path(directory) / "reference"
            subprocess.check_output([
                "git", "-c", "core.autocrlf=false", "clone", "--quiet", "--local", str(ROOT), str(reference),
            ])
            runtime = reference / RUNTIME
            text = runtime.read_text(encoding="utf-8")
            def review_reads(headings):
                return "".join(f"        - {FIGURE}#{title[3:]}\n" for title in headings)
            current = review_reads(REVIEW_FIGURE_HEADINGS)
            prior = review_reads([title for title in PRIOR_REVIEW_FIGURE_HEADINGS if title != PRIOR_PUBLICATION_HEADING])
            self.assertEqual(text.count(current), 2)
            mechanism = (
                "      conditional_reads_before_relevant_passage:\n"
                "        mechanism_review_in_scope:\n"
                "          when: 本次审查包含机理、推导图，或其 draw.io 源文件、预览与入文批准。\n"
                f"          read:\n            - {FIGURE}#{MECHANISM_HEADING[3:]}\n"
                "            - templates/figure/mechanism_qa.md\n"
            )
            self.assertEqual(text.count(mechanism), 2)
            runtime.write_bytes(text.replace(current, prior).replace(mechanism, "").encode("utf-8"))
            git = ["git", "-C", str(reference), "-c", "core.autocrlf=false",
                   "-c", "user.name=Test", "-c", "user.email=test@example.org"]
            for changed in (False, True):
                if changed:
                    # A shallow CI checkout can reproduce the old registered declarations from source.
                    # Restore their selectable sections and their router in the isolated reference.
                    router = reference / "core/workflow_router.yaml"
                    text = router.read_text(encoding="utf-8")
                    old = {}
                    profiles = yaml.safe_load(text)["reading_policy"]["profiles"]
                    for profile in ("figure_style", "figure_design", "mechanism"):
                        declaration = old[profile] = profiles[profile]
                        registered = figure_profile_specs(profile, current=False, matlab_api=False)
                        for group, specs in registered.items():
                            rows = [{"path": path, **selectors, **({"when": when} if when else {})}
                                    for path, selectors, when in specs if (path, selectors, when) not in PRIOR_GENERIC_MANUALS]
                            if rows:
                                declaration[group] = rows
                            else:
                                declaration.pop(group, None)
                    start, end = text.index("    figure_style:\n"), text.index("    project_sync:\n", text.index("    figure_style:\n"))
                    old_yaml = yaml.safe_dump(old, allow_unicode=True, sort_keys=False, width=1000)
                    router.write_bytes((text[:start] + indent(old_yaml, "    ") + text[end:]).encode("utf-8"))
                    titles = dict.fromkeys([heading for profile in PRIOR_FIGURE_PROFILE_HEADINGS.values()
                                            for heading in profile] + [PRIOR_PREPROCESSING_FIGURE_HEADING])
                    previous_source = "# 绘图规范\n适用范围。\n" + "".join(f"{title}\n完整条款。\n" for title in titles)
                    (reference / FIGURE).write_bytes(previous_source.encode("utf-8"))
                    readme = reference / MATLAB_README
                    readme.write_bytes(readme.read_bytes() + "先前 MATLAB 接口补充说明。\n".encode("utf-8"))
                    text = runtime.read_text(encoding="utf-8")
                    start = text.index("        proposition_or_proof:\n")
                    end = text.index("        complex_semantic_dispute:\n", start)
                    prior = yaml.safe_dump(PRIOR_QUESTION_BRANCHES, sort_keys=False, allow_unicode=True, width=1000)
                    text = text[:start] + indent(prior, " " * 8) + text[end:]
                    self.assertEqual(text.count(CURRENT_FALLBACK_TRIGGERS[0]), 1)
                    text = text.replace(CURRENT_FALLBACK_TRIGGERS[0], PRIOR_FALLBACK_TRIGGERS[0])
                    runtime.write_bytes(text.encode("utf-8"))
                subprocess.check_output([*git, "add", "."])
                subprocess.check_output([*git, "commit", "--quiet", "-m", "test prior Figure declarations"])
                pin = subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip()
                checkout = VerifiedCheckout(reference, pin)
                self.assertEqual(checkout.source(FIGURE) == self.checkout.source(FIGURE), not changed)
                for index in indices:
                    before = json.loads(subprocess.check_output([
                        sys.executable, "-X", "utf8", str(ROOT / "tests/reading_plan_observer.py"),
                        "--worker", str(reference), str(index),
                    ], text=True, encoding="utf-8"))
                    after = current_cases[index]
                    with self.subTest(changed_blob=changed, case=after["id"]):
                        result = compare_case(before, after, checkout, self.checkout)
                        self.assertTrue(result["pass"], result)
                    if index == 18:
                        continue
                    mutations = ["shortened", "selector", "when", "order"]
                    if index in (8, 9):
                        mutations += ["conditional_missing", "whole_handbook", "whole_selected_section"]
                    for mutation in mutations:
                        broken = deepcopy(after)
                        reading = broken["plan"]["reading_plan"]
                        rows = reading["read_now"]
                        position = next(i for i, row in enumerate(rows) if row["path"] == FIGURE)
                        row = rows[position]
                        if mutation == "shortened":
                            raw = self.checkout.source(FIGURE).splitlines(keepends=True)
                            omitted = len(raw[row["ranges"][-1][1] - 1])
                            row["ranges"][-1][1] -= 1
                            row["planned_bytes"] -= omitted
                            reading["metrics"]["planned_skill_read_bytes"] -= omitted
                        elif mutation == "selector":
                            row["selectors"]["headings"].pop()
                        elif mutation == "when":
                            row["when"] = "unregistered_condition"
                        elif mutation == "order":
                            rows[position - 1], rows[position] = rows[position], rows[position - 1]
                        elif mutation == "conditional_missing":
                            reading["conditional"] = [row for row in reading["conditional"] if row["path"] != MATLAB_README]
                        else:
                            if mutation == "whole_handbook":
                                expanded = next(item for item in reading["conditional"] if item["path"] == CHART)
                            else:
                                selected_path = CHART if index == 8 else RESULT_QA
                                expanded = next(item for item in rows if item["path"] == selected_path)
                                reading["metrics"]["planned_skill_read_bytes"] += expanded["source_bytes"] - expanded["planned_bytes"]
                            expanded.update(selectors={}, ranges=[[1, len(self.checkout.source(expanded["path"]).splitlines())]],
                                            planned_bytes=expanded["source_bytes"])
                        with self.subTest(changed_blob=changed, case=after["id"], mutation=mutation):
                            result = compare_case(before, broken, checkout, self.checkout)
                            self.assertFalse(result["pass"], result)

    def test_project_sync_requires_complete_ordered_sources_and_unchanged_tool_interface(self):
        reference = worker(ROOT, 15)
        self.assertEqual(reference["id"], "project_sync")
        result = compare_case(reference, reference, self.checkout, self.checkout)
        self.assertTrue(result["pass"], result)
        for mutation in ("missing", "shortened", "reordered", "selector", "command", "rules"):
            with self.subTest(mutation=mutation):
                candidate = deepcopy(reference)
                reading = candidate["plan"]["reading_plan"]
                rows = reading["read_now"]
                index = next(i for i, row in enumerate(rows)
                             if row["path"] == "core/state_transition_contract.yaml")
                row = rows[index]
                if mutation == "missing":
                    rows.pop(index)
                    reading["metrics"]["planned_skill_read_bytes"] -= row["planned_bytes"]
                elif mutation == "shortened":
                    raw = self.checkout.source(row["path"])
                    omitted = len(raw.splitlines(keepends=True)[-1])
                    row["ranges"][-1][1] -= 1
                    row["planned_bytes"] -= omitted
                    reading["metrics"]["planned_skill_read_bytes"] -= omitted
                elif mutation == "reordered":
                    rows[index - 1], rows[index] = rows[index], rows[index - 1]
                elif mutation == "selector":
                    row["selectors"] = {"yaml_paths": ["version"]}
                else:
                    tool = next(tool for tool in reading["tool_interfaces"] if tool["name"] == "project_sync")
                    tool[mutation] = ["invented rule"] if mutation == "rules" else "python unrelated.py"
                result = compare_case(reference, candidate, self.checkout, self.checkout)
                self.assertFalse(result["pass"], result)
                self.assertTrue(result.get("reading_differences") or result.get("invalid_observation"), result)

    def test_shared_draft_requires_the_actual_contest_and_no_assumed_edition(self):
        reference = worker(ROOT, 18)
        self.assertEqual(reference["id"], "cumcm_writing")
        for field, value in (("competition", "MCM"), ("edition_rules_verified", True),
                             ("language", "en"), ("entrypoint", "other/main.tex")):
            with self.subTest(field=field):
                candidate = deepcopy(reference)
                candidate["plan"]["paper_template"][field] = value
                result = compare_case(reference, candidate, self.checkout, self.checkout)
                self.assertFalse(result["pass"], result)
                self.assertIn(f"paper_template.{field}", result["resolver_differences"])

    def test_receipt_requires_complete_current_selection_and_source_identity(self):
        reference = worker(ROOT, 16)
        self.assertEqual(reference["id"], "receipt")
        result = compare_case(reference, reference, self.checkout, self.checkout)
        self.assertTrue(result["pass"], result)
        for mutation in ("missing", "shortened_solver", "shortened_assistant", "shortened_workbook",
                         "reordered", "selector", "source_hash", "bytes"):
            with self.subTest(mutation=mutation):
                candidate = deepcopy(reference)
                reading = candidate["plan"]["reading_plan"]
                rows = reading["read_now"]
                index = next(i for i, row in enumerate(rows)
                             if row["path"] == "core/user_execution_contract.yaml")
                row = rows[index]
                if mutation == "missing":
                    rows.pop(index)
                    reading["metrics"]["planned_skill_read_bytes"] -= row["planned_bytes"]
                elif mutation.startswith("shortened_"):
                    lines = self.checkout.source(row["path"]).splitlines(keepends=True)
                    interval = row["ranges"][("shortened_solver", "shortened_assistant",
                                               "shortened_workbook").index(mutation)]
                    omitted = len(lines[interval[1] - 1])
                    interval[1] -= 1
                    row["planned_bytes"] -= omitted
                    reading["metrics"]["planned_skill_read_bytes"] -= omitted
                elif mutation == "reordered":
                    rows[index - 1], rows[index] = rows[index], rows[index - 1]
                elif mutation == "selector":
                    row["selectors"] = {"yaml_paths": ["solver_backends"]}
                elif mutation == "source_hash":
                    row["sha256"] = "0" * 64
                else:
                    row["planned_bytes"] += 1
                    reading["metrics"]["planned_skill_read_bytes"] += 1
                result = compare_case(reference, candidate, self.checkout, self.checkout)
                self.assertFalse(result["pass"], result)
                self.assertTrue(result.get("reading_differences") or result.get("invalid_observation"), result)

    def test_extra_gate_and_both_ordered_surfaces_fail(self):
        candidate = deepcopy(self.original)
        plan = candidate["plan"]
        plan["pre_delivery_gates"].append({"name": "unregistered"})
        plan["load_order"].reverse()
        plan["reading_plan"]["conditional"].reverse()
        result = self.observe(candidate)
        self.assertFalse(result["pass"], result)
        self.assertIn("pre_delivery_gates.length", result["resolver_differences"])
        self.assertIn("load_order[0]", result["resolver_differences"])
        self.assertIn("conditional[0].path", result["reading_differences"])

        candidate = deepcopy(self.original)
        order = candidate["plan"]["load_order"]
        order.insert(1, order[0])
        result = self.observe(candidate)
        self.assertFalse(result["pass"], result)
        self.assertIn("load_order.length", result["resolver_differences"])

    def test_both_fingerprints_must_match_git_and_its_order(self):
        for side in (0, 1):
            for mutation, expected in (("digest", "differs from Git"), ("aggregate", "aggregate authority"),
                                       ("order", "membership or order"), ("duplicate", "membership or order")):
                with self.subTest(side=side, mutation=mutation):
                    observations = [deepcopy(self.original), deepcopy(self.original)]
                    plan = observations[side]["plan"]
                    for projection in (plan["assurance"], plan["reading_plan"]):
                        fingerprint = projection["authority_fingerprint"]
                        rows = fingerprint["sources"]
                        if mutation == "digest":
                            rows[0]["sha256"] = "0" * 64
                        elif mutation == "aggregate":
                            fingerprint["sha256"] = "0" * 64
                        elif mutation == "order":
                            rows.reverse()
                        else:
                            rows.insert(1, deepcopy(rows[0]))
                    result = compare_case(*observations, self.checkout, self.checkout)
                    self.assertFalse(result["pass"], result)
                    self.assertIn(expected, result["invalid_observation"])

    def test_shorter_selected_read_fails_even_with_honest_byte_counts(self):
        candidate = deepcopy(self.original)
        reading = candidate["plan"]["reading_plan"]
        row = next(item for item in reading["read_now"] if "yaml_paths" in item["selectors"] and item["origin"] == "skill")
        lines = self.checkout.source(row["path"]).decode("utf-8").splitlines(keepends=True)
        interval = next(pair for pair in row["ranges"] if pair[0] < pair[1])
        omitted = len(lines[interval[1] - 1].encode("utf-8"))
        interval[1] -= 1
        row["planned_bytes"] -= omitted
        reading["metrics"]["planned_skill_read_bytes"] -= omitted
        result = self.observe(candidate)
        self.assertFalse(result["pass"], result)
        self.assertIn("incomplete YAML selector subtree", result["invalid_observation"])

    def test_forged_metric_and_changed_project_evidence_fail(self):
        candidate = deepcopy(self.original)
        reading = candidate["plan"]["reading_plan"]
        reading["metrics"]["planned_project_read_bytes"] += 1
        result = self.observe(candidate)
        self.assertIn("planned_project_read_bytes", result["invalid_observation"])
        reading["metrics"]["planned_project_read_bytes"] -= 1
        reading["project_sources"][0]["status"] = "unverified"
        result = self.observe(candidate)
        self.assertFalse(result["pass"], result)
        self.assertIn("project_sources[0].status", result["reading_differences"])

    def test_current_authority_metadata_matches_git_and_rejects_drift(self):
        sources = {
            "skill": ("core/bootstrap.yaml", "skill_version"),
            "project_state": ("core/project_state.schema.yaml", "version"),
            "claim_consumption": ("core/claim_consumption_contract.yaml", "version"),
            "state_transition": ("core/state_transition_contract.yaml", "version"),
            "writing_reasoning": ("core/writing_reasoning_contract.yaml", "schema_version"),
            "runtime_assurance": ("core/runtime_assurance_contract.yaml", "version"),
            "review_receipt_consumption": ("core/review_receipt_consumption_contract.yaml", "version"),
        }
        expected = {name: str(yaml.safe_load(self.checkout.source(path))[key])
                    for name, (path, key) in sources.items()}
        self.assertEqual(self.original["authority_versions"], expected)
        for field, value in (("skill", "unregistered"), ("project_state", "8.16.0"),
                             ("claim_consumption", "1.8.0"),
                             ("writing_reasoning", "1.11.0"), ("writing_reasoning", None),
                             ("runtime_assurance", None),
                             ("case_memory_retrieval", "unregistered")):
            with self.subTest(field=field):
                candidate = deepcopy(self.original)
                versions = candidate["authority_versions"]
                if value is None:
                    del versions[field]
                else:
                    versions[field] = value
                result = self.observe(candidate)
                self.assertFalse(result["pass"], result)
                self.assertIn(field, result["authority_version_differences"])

        for field, value in (("project_state", "8.16.0"), ("writing_reasoning", "1.11.0"),
                             ("writing_reasoning", None)):
            with self.subTest(both_reports=field, value=value):
                forged = deepcopy(self.original)
                if value is None:
                    del forged["authority_versions"][field]
                else:
                    forged["authority_versions"][field] = value
                result = compare_case(forged, forged, self.checkout, self.checkout)
                self.assertIn(field, result["authority_version_differences"])

    def test_release_identity_matches_each_checkout(self):
        before = {"version": "1.0.0", "gate": "required"}
        after = {"version": "2.0.0", "gate": "required"}
        self.assertEqual(release_differences(before, after, "version", "1.0.0", "2.0.0"), [])
        after["gate"] = "not_required"
        self.assertEqual(release_differences(before, after, "version", "1.0.0", "2.0.0"), ["gate"])

        for missing in (False, True):
            with self.subTest(missing=missing):
                forged = deepcopy(self.original)
                for record, key in ((forged["plan"], "version"), (forged["authority_versions"], "skill")):
                    if missing:
                        del record[key]
                    else:
                        record[key] = "unregistered"
                result = compare_case(forged, forged, self.checkout, self.checkout)
                self.assertFalse(result["pass"], result)
                self.assertIn("version", result["resolver_differences"])
                self.assertIn("skill", result["authority_version_differences"])

    def test_artifact_qualification_and_output_changes_fail(self):
        reference = self.original["plan"]
        artifact = reference["assurance"]["artifact_assurance"]
        self.assertIn("accepted_solution_workbook", artifact["effective_artifacts"])
        self.assertGreater(len(reference["available_after_modules"]), 1)
        for mode in ("status", "evidence", "effective", "extra", "missing", "order"):
            with self.subTest(mode=mode):
                candidate = deepcopy(self.original)
                plan = candidate["plan"]
                assurance = plan["assurance"]
                artifacts = assurance["artifact_assurance"]
                if mode == "status":
                    assurance["status"] = "review_required" if assurance["status"] == "pass" else "pass"
                    expected = "assurance.status"
                elif mode == "evidence":
                    index = next(i for i, row in enumerate(artifacts["evidence"])
                                 if row["artifact"] == "accepted_solution_workbook" and row["status"] == "verified")
                    artifacts["evidence"][index]["status"] = "hash_mismatch"
                    expected = f"assurance.artifact_assurance.evidence[{index}].status"
                elif mode == "effective":
                    artifacts["effective_artifacts"].remove("accepted_solution_workbook")
                    expected = "assurance.artifact_assurance.effective_artifacts.length"
                else:
                    outputs = plan["available_after_modules"]
                    if mode == "extra":
                        outputs.append("invented_artifact")
                    elif mode == "missing":
                        outputs.pop()
                    else:
                        outputs.reverse()
                    expected = "available_after_modules[0]" if mode == "order" else "available_after_modules.length"
                result = self.observe(candidate)
                self.assertFalse(result["pass"], result)
                self.assertIn(expected, result["resolver_differences"])

    def test_current_writing_runtime_rejects_changes_to_each_mirror(self):
        reference = worker(ROOT, 18)
        runtime = reference["plan"]["writing_runtime"]
        self.assertEqual(runtime, reference["plan"]["runtime_plan"]["writing_runtime"])
        self.assertFalse(runtime["full_reasoning_authority_preloaded"])
        self.assertGreater(len(runtime["fallback_triggers"]), 1)
        question_mutations = {
            "old_proof_when": ("proposition_or_proof", "when"),
            "old_algorithm_source": ("stepwise_or_pseudocode", "read"),
            "proof_source": ("current_proof_presentation", "read"),
            "proof_outcome": ("current_proof_presentation", "required_outcome"),
            "algorithm_when": ("current_algorithm_presentation", "when"),
            "algorithm_source": ("current_algorithm_presentation", "read"),
            "wrong_model": ("optimization_model", "read"),
            "wrong_summary": ("adaptive_core_model_summary", "read"),
        }
        for mirror in ("writing_runtime", "runtime_plan.writing_runtime", "delegated_writing_sequence"):
            for mode in ("extra", "duplicate", "missing", "order", "preload", "stage",
                         "publication", "mechanism_condition", "mechanism_source", "run_now", "roadmap_gate",
                         "entry_semantics", "condition_order", "condition_missing", "condition_extra", *question_mutations):
                with self.subTest(mirror=mirror, mode=mode):
                    candidate = deepcopy(reference)
                    plan = candidate["plan"]
                    current = (plan["reading_plan"][mirror] if mirror == "delegated_writing_sequence" else
                               plan["writing_runtime"] if mirror == "writing_runtime" else
                               plan["runtime_plan"]["writing_runtime"])
                    triggers = current["fallback_triggers"]
                    if mode == "extra":
                        triggers.append("unregistered_fallback_reason")
                    elif mode == "duplicate":
                        triggers.append(triggers[0])
                    elif mode == "missing":
                        triggers.pop()
                    elif mode == "order":
                        triggers.reverse()
                    elif mode == "entry_semantics":
                        current["resource_order_semantics"] = "unregistered"
                    elif mode == "preload":
                        current["full_reasoning_authority_preloaded"] = True
                    elif mode == "roadmap_gate":
                        stage = next(s for s in current["authoring_sequence"] if s["id"] == "problem_analysis")
                        stage["gate"] = "只核对问题分析文字。"
                    elif mode == "stage":
                        current["authoring_sequence"][0]["read_now"].append("unregistered_source")
                    elif mode.startswith("condition_") or mode in question_mutations:
                        branches = question_conditions(current["authoring_sequence"])
                        if mode == "condition_order":
                            branches["current_proof_presentation"] = branches.pop("current_proof_presentation")
                        elif mode == "condition_missing":
                            del branches["current_algorithm_presentation"]
                        elif mode == "condition_extra":
                            branches["unregistered"] = {}
                        else:
                            branch, field = question_mutations[mode]
                            if mode == "wrong_model":
                                branches[branch][field] = list(branches["nonoptimization_model"]["read"])
                            elif mode == "wrong_summary":
                                branches[branch][field] = [item.partition("#")[0] for item in branches[branch][field]]
                            elif field == "read":
                                branches[branch][field].reverse()
                            else:
                                branches[branch][field] = "unregistered"
                    else:
                        stage = next(row for row in current["authoring_sequence"] if row["id"] == "draft_semantic_review")
                        if mode == "publication":
                            stage["read_now"].remove(f"{FIGURE}#{PUBLICATION_HEADING[3:]}")
                        elif mode == "mechanism_condition":
                            stage["conditional_reads_before_relevant_passage"][MECHANISM_REVIEW]["when"] = "unregistered"
                        elif mode == "mechanism_source":
                            stage["conditional_reads_before_relevant_passage"][MECHANISM_REVIEW]["read"].reverse()
                        else:
                            stage["run_now"].append("unregistered_gate")
                    result = compare_case(reference, candidate, self.checkout, self.checkout)
                    self.assertFalse(result["pass"], result)
                    if mode == "condition_order":
                        self.assertIn("reordered", result["invalid_observation"])
                        continue
                    field = ("resource_order_semantics" if mode == "entry_semantics" else
                             "full_reasoning_authority_preloaded" if mode == "preload" else
                             "fallback_triggers" if mode in {"extra", "duplicate", "missing", "order"}
                             else "authoring_sequence")
                    differences = result["reading_differences"] if mirror == "delegated_writing_sequence" else result["resolver_differences"]
                    self.assertTrue(any(path.startswith(f"{mirror}.{field}") for path in differences), result)

    def test_missing_case_fails_as_incomplete(self):
        with self.assertRaisesRegex(ValueError, "P2 case IDs"):
            compare([self.original], [self.original], self.checkout, self.checkout)
