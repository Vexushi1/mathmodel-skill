from __future__ import annotations

import copy
import importlib.util
import itertools
import sys
import unittest
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))


def load_resolver():
    spec = importlib.util.spec_from_file_location(
        "workflow_plan_v931_budget", SCRIPTS / "workflow_plan.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class TaskPackBudgetClosureV931Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.resolver = load_resolver()
        cls.router = yaml.safe_load(
            (ROOT / "core/workflow_router.yaml").read_text(encoding="utf-8")
        )
        cls.taxonomy = yaml.safe_load(
            (ROOT / "core/task_taxonomy.yaml").read_text(encoding="utf-8")
        )

    def test_router_budget_covers_every_taxonomy_valid_unique_pack_combination(self):
        max_structures = int(
            self.taxonomy["classification_contract"]["structures_max_items"]
        )
        structure_names = list(self.taxonomy["structures"])
        maximum = 0
        witness = None

        for objective, objective_spec in self.taxonomy["objectives"].items():
            for size in range(max_structures + 1):
                for structures in itertools.combinations(structure_names, size):
                    packs = {
                        objective_spec["legacy_pack"],
                        *(
                            self.taxonomy["structures"][name]["supplemental_pack"]
                            for name in structures
                        ),
                    }
                    if len(packs) > maximum:
                        maximum = len(packs)
                        witness = (objective, structures, sorted(packs))

        budget = int(self.router["classification_contract"]["task_pack_budget"])
        self.assertGreaterEqual(
            budget,
            maximum,
            f"Router task_pack_budget={budget} cannot represent legal classification {witness}",
        )
        self.assertEqual(maximum, 4)

    def test_valid_objective_plus_three_structures_resolves_all_four_unique_packs(self):
        plan = self.resolver.build_plan(
            "model_selection",
            objective="optimization",
            structures=["spatial", "network", "stochastic"],
        )

        expected = [
            "packs/task/optimization.md",
            "packs/task/spatial.md",
            "packs/task/graph_network.md",
            "packs/task/simulation.md",
        ]
        for path in expected:
            self.assertIn(path, plan["packs"])
        positions = [plan["packs"].index(path) for path in expected]
        self.assertEqual(positions, sorted(positions))
        self.assertNotIn("legacy_task_packs", plan["classification"])
        self.assertEqual(plan["classification"]["objective"], "optimization")
        self.assertEqual(plan["classification"]["structures"], ["spatial", "network", "stochastic"])

        self.assertIn("modules/02_model_design.md", plan["modules"])
        self.assertTrue(plan["pause_for_model_approval"])
        self.assertEqual(plan["pause_state"], "awaiting_model_approval")
        self.assertEqual(
            [item["name"] for item in plan["pre_delivery_gates"]],
            ["semantic_governance"],
        )

    def test_full_runtime_builds_reading_plan_for_four_pack_classification(self):
        from resolve_runtime import resolve_runtime

        plan = resolve_runtime(
            "model_selection",
            objective="optimization",
            structures=["spatial", "network", "stochastic"],
        )
        paths = {row["path"] for row in plan["reading_plan"]["read_now"]}
        for path in (
            "packs/task/optimization.md",
            "packs/task/spatial.md",
            "packs/task/graph_network.md",
            "packs/task/simulation.md",
        ):
            self.assertIn(path, paths)
        self.assertIn("modules/02_model_design.md", paths)
        self.assertEqual(plan["reading_plan"]["profile"], "full")
        self.assertEqual(plan["pause_state"], "awaiting_model_approval")

    def test_duplicate_pack_mappings_are_deduplicated_before_budget_check(self):
        plan = self.resolver.build_plan(
            "model_selection",
            objective="simulation",
            structures=["stochastic", "spatial", "network"],
        )
        self.assertEqual(plan["packs"].count("packs/task/simulation.md"), 1)
        self.assertIn("packs/task/spatial.md", plan["packs"])
        self.assertIn("packs/task/graph_network.md", plan["packs"])
        self.assertLessEqual(
            len([path for path in plan["packs"] if path.startswith("packs/task/")]),
            self.router["classification_contract"]["task_pack_budget"],
        )

    def test_current_state_omits_the_derived_pack_alias(self):
        schema = yaml.safe_load(
            (ROOT / "core/project_state.schema.yaml").read_text(encoding="utf-8")
        )
        self.assertNotIn("legacy_task_packs", schema["$defs"]["classification"]["properties"])

        audit = (ROOT / "modules/01_problem_audit.md").read_text(encoding="utf-8")
        self.assertIn("core/task_taxonomy.yaml", audit)
        self.assertIn("一个任务目标和至多三个", audit)
        self.assertNotIn("legacy_task_packs", audit)

    def test_project_state_accepts_four_packs_from_axes_and_rejects_any_old_alias(self):
        schema = yaml.safe_load(
            (ROOT / "core/project_state.schema.yaml").read_text(encoding="utf-8")
        )
        example = yaml.safe_load(
            (ROOT / "state/project_state.example.yaml").read_text(encoding="utf-8")
        )
        candidate = copy.deepcopy(example)
        classification = candidate["subproblems"]["Q1"]["classification"]
        classification["objective"] = "optimization"
        classification["structures"] = ["spatial", "network", "stochastic"]
        errors = list(Draft202012Validator(schema).iter_errors(candidate))
        self.assertEqual(errors, [])
        for retired in (None, [], ["optimization", "spatial", "graph_network", "simulation"]):
            classification["legacy_task_packs"] = retired
            with self.subTest(alias=retired):
                errors = list(Draft202012Validator(schema).iter_errors(candidate))
                self.assertTrue(any(error.validator == "additionalProperties" and
                                    "legacy_task_packs" in error.message for error in errors))

    def test_structure_count_above_taxonomy_limit_still_fails_closed(self):
        with self.assertRaisesRegex(ValueError, "at most 3 structures are allowed"):
            self.resolver.build_plan(
                "model_selection",
                objective="optimization",
                structures=["spatial", "network", "stochastic", "scheduling"],
            )

    def test_resolver_budget_is_router_authoritative_and_required(self):
        self.assertEqual(self.resolver.classification_task_pack_budget(self.router), 4)
        with self.assertRaisesRegex(ValueError, "task_pack_budget"):
            self.resolver.classification_task_pack_budget({})
        with self.assertRaisesRegex(ValueError, "positive integer"):
            self.resolver.classification_task_pack_budget(
                {"classification_contract": {"task_pack_budget": True}}
            )


if __name__ == "__main__":
    unittest.main()
