"""Current G1A capture and comparison checks."""
from __future__ import annotations

import hashlib
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import v10270_runtime_measurement as MEASURE
import g1a_current_behavior as CURRENT
import shared_template_expectations as EXPECTED

ROOT = Path(__file__).resolve().parents[1]


class CurrentG1ACorpusTests(unittest.TestCase):
    def test_corpus_is_distinct_and_typed(self):
        cases = MEASURE.load_cases(ROOT / "tests/fixtures/v10270_runtime_cases.yaml")
        self.assertGreaterEqual(len(cases), 6)
        self.assertEqual(len({row["id"] for row in cases}), len(cases))
        self.assertFalse(any("expected_actions" in row for row in cases))

    def test_capture_does_not_infer_consumption_from_plan_metrics(self):
        row = MEASURE.measure_one(ROOT, {"id": "example", "request": "请使用 Python 绘图",
                                         "competition": "CUMCM"})
        metrics = row["measurement"]
        self.assertGreater(metrics["resolver_stdout_bytes"], 0)
        self.assertGreater(metrics["planned_skill_read_bytes"], 0)
        self.assertIsNone(metrics["actual_returned_read_bytes"])
        self.assertIsNone(metrics["actual_read_tokens"])
        self.assertNotIn(EXPECTED.MATLAB_README, {source["path"] for source in row["behavior"]["read_now"]})
        matlab = [source for source in row["behavior"]["conditional"] if source["path"] == EXPECTED.MATLAB_README]
        self.assertEqual(len(matlab), 1)
        self.assertEqual((matlab[0]["selectors"], matlab[0]["when"]), ({}, EXPECTED.MATLAB_PLOT_API))


class CurrentG1ATests(unittest.TestCase):
    """Two tiny, independently committed sources keep normal discovery shallow-clone safe."""

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.reference = Path(directory.name) / "reference"
        self.current = Path(directory.name) / "current"
        self.reference.mkdir()
        self.paths = [CURRENT.STATE_SCHEMA, "core/router.yaml"]
        self.corpus = "tests/fixtures/v10270_runtime_cases.yaml"
        sources = {
            "core/runtime_assurance_contract.yaml": yaml.safe_dump({
                "authority_fingerprint": {"ordered_sources": self.paths}}),
            "core/bootstrap.yaml": "skill_version: 11.4.0\n",
            CURRENT.STATE_SCHEMA: "type: object\nadditionalProperties: false\n",
            "core/router.yaml": "reading:\n  sibling: 3\n  target:\n    flag: true\nnext: end\n",
            self.corpus: "schema_version: 1\ncases: [{id: example, request: figures}]\n",
        }
        for path, content in sources.items():
            target = self.reference / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content.encode())
        self.git(self.reference, "init", "-q")
        self.commit(self.reference)
        self.git(self.reference, "clone", "-q", "--local", ".", str(self.current))
        self.before = self.capture_fixture(self.reference, [[1, 2]], [[1, 1], [3, 4]])
        reference_pin = patch.object(CURRENT, "REFERENCE", self.before["source_commit"])
        reference_pin.start()
        self.addCleanup(reference_pin.stop)

    @staticmethod
    def git(root, *args):
        return subprocess.check_output(
            ["git", "-C", str(root), "-c", "user.name=Test", "-c", "user.email=test@example.org",
             "-c", "core.autocrlf=false", *args]).decode().strip()

    def commit(self, root):
        self.git(root, "add", ".")
        self.git(root, "commit", "-qm", "test fixture")

    def capture_fixture(self, root, schema_ranges, router_ranges):
        hashes = [hashlib.sha256((root / path).read_bytes()).hexdigest() for path in self.paths]
        fingerprint = hashlib.sha256()
        for path, digest in zip(self.paths, hashes):
            fingerprint.update(f"{path}\0{digest}\n".encode())
        reads = [{"origin": "skill", "path": path, "resolution": "exact", "when": None,
                  "selectors": selectors, "ranges": ranges}
                 for path, selectors, ranges in zip(
                     self.paths, [{}, {"yaml_paths": ["reading.target"]}],
                     [schema_ranges, router_ranges])]
        return {
            "schema_version": 1, "source_commit": self.git(root, "rev-parse", "HEAD"),
            "driver_sha256": hashlib.sha256(Path(MEASURE.__file__).read_bytes()).hexdigest(),
            "cases_sha256": hashlib.sha256((root / self.corpus).read_bytes()).hexdigest(),
            "cases": [{
                "id": "example", "behavior": {"read_now": reads, "conditional": [],
                                              "task_code_execution_allowed": False},
                "source_identity": {
                    "skill_version": "11.4.0", "authority_sha256": fingerprint.hexdigest(),
                    "sources": [{"path": p, "sha256": h} for p, h in zip(self.paths, hashes)]},
                "read_source_sha256": {"read_now": hashes, "conditional": []},
            }],
        }

    def compare(self, after):
        return MEASURE.compare_current(self.before, after, self.reference, self.current)

    def test_word_review_requires_complete_protocol_for_same_and_changed_blob(self):
        headings = [
            "## 2. 模板与写作职责", "## 3. 每问的四个功能槽",
            "## 4. Local Narrative Chain", "## 5. Paragraph Handoff Test",
            "## 6. 前置章节内容", "## 7. 模型建立", "## 8. 模型求解",
            "## 9. 求解结果、数值与术语", "## 10. 结果与验证的分层",
            "## 11. Result → Validation Bridge", "## 12. 跨问递进",
            "## 13. 图结果叙事", "## 14. 摘要",
            "## 15. 模型评价、逐问结论与附录", "## 16. 引用与正文语言",
        ]
        section13 = "## 13. 图结果叙事"
        old_headings = [heading for heading in headings if heading != section13]
        original = "# Protocol fixture\nGlobal applicability.\n## 0. Unselected\nOutside review.\n"
        for heading in headings:
            original += heading + "\nCurrent rule.\n"
            if heading == "## 5. Paragraph Handoff Test":
                original += "## 5A. Cross-File Chapter Handoff\nConditional source.\n"
            if heading == section13:
                original += "### 13.0 Figure placement\nWord caption rule.\nAccepted value and unit rule.\n"
        original += "## 17. Unselected\nOutside review.\n"
        for root in (self.reference, self.current):
            path = root / EXPECTED.PROTOCOL
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(original.encode("utf-8"))
            (root / self.corpus).write_bytes(
                b"schema_version: 1\ncases: [{id: review_word_readonly, request: review}]\n")
            router = root / "core/router.yaml"
            selection = old_headings if root == self.reference else headings
            router.write_bytes(router.read_bytes() + yaml.safe_dump(
                {"review_protocol": selection}, allow_unicode=True).encode("utf-8"))
            self.commit(root)

        def fixture_ranges(raw, selected_headings):
            # This tiny source has only H2 sections and one H3 child.
            lines = raw.decode("utf-8").splitlines()
            boundaries = [i for i, line in enumerate(lines) if line.startswith("## ")]
            selected = set(range(boundaries[0]))
            for heading in selected_headings:
                start = lines.index(heading)
                end = next((i for i in boundaries if i > start), len(lines))
                selected.update(range(start, end))
            ranges = []
            for index in sorted(selected):
                if ranges and index == ranges[-1][1]:
                    ranges[-1][1] = index + 1
                else:
                    ranges.append([index + 1, index + 1])
            return ranges

        def capture(root, selected_headings):
            report = self.capture_fixture(root, [[1, 2]], [[1, 1], [3, 4]])
            case = report["cases"][0]
            case["id"] = "review_word_readonly"
            case["behavior"].update(load_order=list(EXPECTED.WORD_REVIEW_LOAD),
                                    writing_mode=None, writing_stage_ids=[])
            raw = (root / EXPECTED.PROTOCOL).read_bytes()
            case["behavior"]["read_now"].append({
                "path": EXPECTED.PROTOCOL, "origin": "skill", "resolution": "exact", "when": None,
                "selectors": {"headings": list(selected_headings)},
                "ranges": fixture_ranges(raw, selected_headings),
            })
            case["read_source_sha256"]["read_now"].append(hashlib.sha256(raw).hexdigest())
            return report

        def expected_ranges(reference, candidate, path, selectors):
            self.assertEqual(path, EXPECTED.PROTOCOL)
            self.assertEqual(set(selectors), {"headings"})
            return fixture_ranges(candidate.source(path), selectors["headings"])

        self.before = capture(self.reference, old_headings)
        # The fixture isolates this read_now row; its conditional contract is explicitly empty.
        with patch.object(CURRENT, "REFERENCE", self.before["source_commit"]), \
                patch.object(EXPECTED, "word_review_expected", return_value=[]), \
                patch.object(EXPECTED, "expected_ranges", side_effect=expected_ranges):
            for changed in (False, True):
                if changed:
                    path = self.current / EXPECTED.PROTOCOL
                    path.write_bytes(original.replace("Word caption rule.",
                                                     "Current Word caption rule.\nCurrent reference rule.").encode("utf-8"))
                    self.commit(self.current)
                after = capture(self.current, headings)
                self.assertEqual(
                    self.before["cases"][0]["read_source_sha256"]["read_now"][-1]
                    == after["cases"][0]["read_source_sha256"]["read_now"][-1], not changed,
                )
                with self.subTest(changed_blob=changed):
                    self.assertEqual(self.compare(after)["status"], "pass")
                for mutation in ("omit_section13", "truncate_section13", "selector", "selector_order",
                                 "when", "other_source_order", "pause", "gate", "execution"):
                    broken = deepcopy(after)
                    case = broken["cases"][0]
                    behavior = case["behavior"]
                    row = behavior["read_now"][-1]
                    raw = (self.current / EXPECTED.PROTOCOL).read_bytes()
                    if mutation == "omit_section13":
                        row["selectors"]["headings"].remove(section13)
                        row["ranges"] = fixture_ranges(raw, row["selectors"]["headings"])
                    elif mutation == "truncate_section13":
                        # Keep the section heading, but omit its final substantive line.
                        omitted = raw.decode("utf-8").splitlines().index("## 14. 摘要")
                        row["ranges"] = [part for start, end in row["ranges"]
                                         for part in ([[start, omitted - 1], [omitted + 1, end]]
                                                      if start <= omitted <= end else [[start, end]])
                                         if part[0] <= part[1]]
                    elif mutation == "selector":
                        row["selectors"]["headings"][-1] = "## 17. Unselected"
                    elif mutation == "selector_order":
                        row["selectors"]["headings"].reverse()
                    elif mutation == "when":
                        row["when"] = "current_cumcm_review"
                    elif mutation == "other_source_order":
                        behavior["read_now"][:2] = reversed(behavior["read_now"][:2])
                        hashes = case["read_source_sha256"]["read_now"]
                        hashes[:2] = reversed(hashes[:2])
                    elif mutation == "pause":
                        behavior["pause_state"] = "awaiting_model_approval"
                    elif mutation == "gate":
                        behavior["pre_delivery_gates"] = [{"name": "model_approval"}]
                    else:
                        behavior["task_code_execution_allowed"] = True
                    with self.subTest(changed_blob=changed, mutation=mutation):
                        self.assertEqual(self.compare(broken)["status"], "blocked")

    def test_figure_reads_require_current_complete_sources_and_exact_conditions(self):
        identifiers = ("pure_python_figures", "explicit_figure_scope", "review_word_readonly")
        design = EXPECTED.FIGURE_PROFILE_HEADINGS["figure_design"]
        review = EXPECTED.REVIEW_FIGURE_HEADINGS
        old_review = [heading for heading in review if heading != EXPECTED.PUBLICATION_HEADING]
        headings = list(dict.fromkeys(design + [EXPECTED.MECHANISM_HEADING, EXPECTED.PREPROCESSING_FIGURE_HEADING]))
        figure = "# Figure fixture\n适用范围与上下文。\n## Unselected\nOutside selection.\n"
        for heading in headings:
            figure += heading + "\n完整当前规则。\n### " + heading[3:] + " child condition\n保留子级条件和规则。\n"
        figure += "## Outside\nNot selected.\n"
        for root in (self.reference, self.current):
            for path, content in ((EXPECTED.FIGURE, figure),
                                  (EXPECTED.MATLAB_README, "# MATLAB API\n适用上下文。\n## API\n完整调用方式。\n"),
                                  (EXPECTED.MECHANISM_QA, "# Mechanism QA\n完整当前核对清单。\n")):
                target = root / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(content, encoding="utf-8")
            (root / self.corpus).write_text(yaml.safe_dump({
                "schema_version": 1, "cases": [{"id": name, "request": "figures"} for name in identifiers],
            }), encoding="utf-8")
            router = root / "core/router.yaml"
            router.write_bytes(router.read_bytes() + yaml.safe_dump({
                "review_figure": old_review if root == self.reference else review,
                "matlab_condition": None if root == self.reference else EXPECTED.MATLAB_PLOT_API,
            }, allow_unicode=True).encode("utf-8"))
            self.commit(root)

        def fixture_ranges(raw, selectors):
            lines = raw.decode("utf-8").splitlines()
            if not selectors:
                return [[1, len(lines)]]
            boundaries = [i for i, line in enumerate(lines) if line.startswith("## ")]
            selected = set(range(boundaries[0]))
            for heading in selectors["headings"]:
                start = lines.index(heading)
                end = next((i for i in boundaries if i > start), len(lines))
                selected.update(range(start, end))
            ranges = []
            for index in sorted(selected):
                if ranges and index == ranges[-1][1]:
                    ranges[-1][1] = index + 1
                else:
                    ranges.append([index + 1, index + 1])
            return ranges

        def row(root, path, selectors, when=None):
            return {"path": path, "origin": "skill", "resolution": "exact", "when": when,
                    "selectors": deepcopy(selectors), "ranges": fixture_ranges((root / path).read_bytes(), selectors)}

        def capture(root, current):
            report = self.capture_fixture(root, [[1, 2]], [[1, 1], [3, 4]])
            original = report["cases"][0]
            report["cases"] = []
            for name in identifiers:
                case = deepcopy(original)
                case["id"] = name
                behavior = case["behavior"]
                word = name == "review_word_readonly"
                selected = (review if current else old_review) if word else design
                behavior["read_now"].append(row(root, EXPECTED.FIGURE, {"headings": selected}))
                if word:
                    behavior.update(load_order=list(EXPECTED.WORD_REVIEW_LOAD), writing_mode=None, writing_stage_ids=[])
                    if current:
                        behavior["conditional"] = [
                            row(root, EXPECTED.FIGURE, {"headings": [EXPECTED.MECHANISM_HEADING]}, EXPECTED.MECHANISM_REVIEW),
                            row(root, EXPECTED.MECHANISM_QA, {}, EXPECTED.MECHANISM_REVIEW),
                        ]
                else:
                    behavior["conditional"] = [row(root, EXPECTED.FIGURE, {
                        "headings": [EXPECTED.PREPROCESSING_FIGURE_HEADING]}, EXPECTED.PREPROCESSING_FIGURE)]
                    if current:
                        behavior["conditional"].append(row(root, EXPECTED.MATLAB_README, {}, EXPECTED.MATLAB_PLOT_API))
                case["read_source_sha256"] = {
                    group: [hashlib.sha256((root / source["path"]).read_bytes()).hexdigest() for source in behavior[group]]
                    for group in ("read_now", "conditional")
                }
                report["cases"].append(case)
            return report

        def independent_ranges(reference, candidate, path, selectors):
            return fixture_ranges(candidate.source(path), selectors)

        def word_conditions(reference, candidate):
            # The small fixture isolates these two additions; the real five-route test reads every source.
            return [{"path": path, "origin": "skill", "resolution": "exact", "when": EXPECTED.MECHANISM_REVIEW,
                     "selectors": selectors, "ranges": independent_ranges(reference, candidate, path, selectors)}
                    for path, selectors in ((EXPECTED.FIGURE, {"headings": [EXPECTED.MECHANISM_HEADING]}),
                                            (EXPECTED.MECHANISM_QA, {}))]

        self.before = capture(self.reference, False)
        with patch.object(CURRENT, "REFERENCE", self.before["source_commit"]), \
                patch.object(EXPECTED, "expected_ranges", side_effect=independent_ranges), \
                patch.object(EXPECTED, "word_review_expected", side_effect=word_conditions):
            for changed in (False, True):
                if changed:
                    (self.current / EXPECTED.FIGURE).write_text(figure.replace("完整当前规则。", "当前完整规则与示例。\n额外说明。"), encoding="utf-8")
                    with (self.current / EXPECTED.MATLAB_README).open("a", encoding="utf-8") as stream:
                        stream.write("当前 MATLAB 参数示例。\n")
                    self.commit(self.current)
                after = capture(self.current, True)
                self.assertEqual(self.before["cases"][0]["read_source_sha256"]["read_now"][-1]
                                 == after["cases"][0]["read_source_sha256"]["read_now"][-1], not changed)
                self.assertEqual(self.compare(after)["status"], "pass")
                mutations = ("publication", "publication_truncated", "publication_h3", "preface", "selector",
                             "selector_order", "when", "conditional_missing", "missing_a", "conditional_when",
                             "conditional_order", "conditional_range", "gate", "pause", "execution")
                for case_index, name in enumerate(identifiers):
                    for mutation in mutations:
                        if mutation == "missing_a" and name != "review_word_readonly":
                            continue
                        broken = deepcopy(after)
                        case = broken["cases"][case_index]
                        behavior = case["behavior"]
                        selected = behavior["read_now"][-1]
                        conditional = behavior["conditional"]
                        if mutation == "publication":
                            selected["selectors"]["headings"].remove(EXPECTED.PUBLICATION_HEADING)
                            selected["ranges"] = fixture_ranges((self.current / EXPECTED.FIGURE).read_bytes(), selected["selectors"])
                        elif mutation == "publication_truncated":
                            lines = (self.current / EXPECTED.FIGURE).read_text(encoding="utf-8").splitlines()
                            start = lines.index(EXPECTED.PUBLICATION_HEADING)
                            omitted = next(i for i, line in enumerate(lines) if i > start and line.startswith("## "))
                            selected["ranges"] = [part for first, last in selected["ranges"]
                                                  for part in ([[first, omitted - 1], [omitted + 1, last]]
                                                               if first <= omitted <= last else [[first, last]])
                                                  if part[0] <= part[1]]
                        elif mutation == "publication_h3":
                            titles = selected["selectors"]["headings"]
                            titles[titles.index(EXPECTED.PUBLICATION_HEADING)] = "### " + EXPECTED.PUBLICATION_HEADING[3:] + " child condition"
                            selected["ranges"] = fixture_ranges((self.current / EXPECTED.FIGURE).read_bytes(), selected["selectors"])
                        elif mutation == "preface":
                            selected["ranges"][0][0] += 1
                        elif mutation == "selector":
                            selected["selectors"]["headings"][-1] = "## Outside"
                        elif mutation == "selector_order":
                            selected["selectors"]["headings"].reverse()
                        elif mutation == "when":
                            selected["when"] = "unregistered_condition"
                        elif mutation == "conditional_missing":
                            conditional.pop()
                            case["read_source_sha256"]["conditional"].pop()
                        elif mutation == "missing_a":
                            conditional.pop(0)
                            case["read_source_sha256"]["conditional"].pop(0)
                        elif mutation == "conditional_when":
                            conditional[-1]["when"] = "unregistered_condition"
                        elif mutation == "conditional_order":
                            conditional.reverse()
                            case["read_source_sha256"]["conditional"].reverse()
                        elif mutation == "conditional_range":
                            selected = conditional[0] if name == "review_word_readonly" else conditional[-1]
                            selected["ranges"][-1][1] -= 1
                            if selected["path"] == EXPECTED.MATLAB_README:
                                selected["selectors"] = {"headings": ["## API"]}
                        elif mutation == "gate":
                            behavior["pre_delivery_gates"] = [{"name": "extra_gate"}]
                        elif mutation == "pause":
                            behavior["pause_state"] = "awaiting_model_approval"
                        else:
                            behavior["task_code_execution_allowed"] = True
                        with self.subTest(changed_blob=changed, case=name, mutation=mutation):
                            self.assertEqual(self.compare(broken)["status"], "blocked")
                forged = deepcopy(after)
                forged["cases"][0]["read_source_sha256"]["conditional"][-1] = "0" * 64
                with self.assertRaisesRegex(ValueError, "read fingerprint"):
                    self.compare(forged)

    def test_comparison_rejects_mismatched_report_identity(self):
        after = self.capture_fixture(self.current, [[1, 2]], [[1, 1], [3, 4]])
        self.assertEqual(self.compare(after)["status"], "pass")
        for side in ("reference", "candidate"):
            for field, value, reason in (
                ("schema_version", 0, "driver, corpus or schema identity"),
                ("driver_sha256", "wrong", "driver, corpus or schema identity"),
                ("cases_sha256", "wrong", "driver, corpus or schema identity"),
                ("source_commit", "wrong", "frozen v11.4.0 reference|authority checkout"),
            ):
                before, candidate = deepcopy(self.before), deepcopy(after)
                target = before if side == "reference" else candidate
                target[field] = value
                with self.subTest(side=side, field=field), self.assertRaisesRegex(ValueError, reason):
                    MEASURE.compare_current(before, candidate, self.reference, self.current)
            before, candidate = deepcopy(self.before), deepcopy(after)
            target = before if side == "reference" else candidate
            target["cases"][0]["id"] = "wrong"
            with self.subTest(side=side, field="case ID"), self.assertRaisesRegex(ValueError, "membership or order"):
                MEASURE.compare_current(before, candidate, self.reference, self.current)

    def test_source_identity_change_does_not_hide_pause_change(self):
        schema = self.current / CURRENT.STATE_SCHEMA
        schema.write_bytes(b"# comment\n" + schema.read_bytes())
        self.commit(self.current)
        after = self.capture_fixture(self.current, [[1, 3]], [[1, 1], [3, 4]])
        self.before["cases"][0]["behavior"]["pause_state"] = None
        after["cases"][0]["behavior"]["pause_state"] = None
        result = self.compare(after)
        self.assertEqual(result["status"], "pass")
        self.assertEqual(result["unapproved_delta_count"], 0)
        case = result["cases"][0]
        self.assertNotEqual(case["source_identity_before"], case["source_identity_after"])
        after["cases"][0]["behavior"]["pause_state"] = "awaiting_model_approval"
        result = self.compare(after)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["unapproved_delta_count"], 1)
        self.assertEqual(result["cases"][0]["behavior_deltas"][0]["path"], "pause_state")

    def test_comment_moves_whole_read_and_nested_selector_without_a_migration(self):
        for path in self.paths:
            source = self.current / path
            source.write_bytes(b"# new comment\n" + source.read_bytes())
        self.commit(self.current)
        after = self.capture_fixture(self.current, [[1, 3]], [[2, 2], [4, 5]])
        self.assertEqual(self.compare(after)["status"], "pass")
        for index, ranges, reason in ((0, [[1, 2]], "incomplete full-source"),
                                      (1, [[4, 5]], "parent key")):
            with self.subTest(ranges=ranges):
                broken = deepcopy(after)
                broken["cases"][0]["behavior"]["read_now"][index]["ranges"] = ranges
                with self.assertRaisesRegex(ValueError, reason):
                    self.compare(broken)
        # Keep the target and its parent, but omit the nested flag.
        after["cases"][0]["behavior"]["read_now"][1]["ranges"] = [[2, 2], [4, 4]]
        with self.assertRaisesRegex(ValueError, "incomplete YAML selector subtree"):
            self.compare(after)

    def test_semantic_changes_and_read_identity_forgery_are_rejected(self):
        schema = self.current / CURRENT.STATE_SCHEMA
        schema.write_bytes(schema.read_bytes().replace(b"false", b"true "))
        self.commit(self.current)
        after = self.capture_fixture(self.current, [[1, 2]], [[1, 1], [3, 4]])
        after["cases"][0]["behavior"]["task_code_execution_allowed"] = True
        result = self.compare(after)
        self.assertEqual(result["unapproved_delta_count"], 2)
        self.assertTrue(result["state_schema_semantics_changed"])
        self.assertEqual(result["cases"][0]["behavior_deltas"][0]["path"],
                         "task_code_execution_allowed")
        for field in ("authority_sha256", "sources", "read_source_sha256"):
            forged = deepcopy(after)
            row = forged["cases"][0]
            if field == "read_source_sha256":
                row[field]["read_now"][0] = "f" * 64
            elif field == "sources":
                row["source_identity"][field].reverse()
            else:
                row["source_identity"][field] = "f" * 64
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.compare(forged)
        schema.write_bytes(schema.read_bytes().replace(b"true ", b"false"))
        with self.assertRaisesRegex(ValueError, "working source differs"):
            self.compare(after)


if __name__ == "__main__":
    unittest.main()
