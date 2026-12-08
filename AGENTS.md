# Agent instructions

## Runtime tasks

1. Read `core/bootstrap.yaml#startup_contract` and `core/hsk_core_policy.md` at the project pin. A new project selects `v11_full_read` when supported. Existing projects keep their pin and selection. See `PROJECT_INSTRUCTIONS.md#web-app-start`.
2. Read the selected originals. A formal cross-chat recovery also needs the complete current `模型论文框架.md`. Restore the model and approval from the framework, numerical facts from the checked workbooks, and dependencies from State.
3. Under `core/model_approval_contract.yaml`, both reviews and explicit user approval precede project preprocessing and primary solve code. The user runs the approved numerical workload. Inspect the returned files under `core/user_execution_contract.yaml#result_handoff`.
4. For explicitly requested machine validation, use `scripts/resolve_runtime.py` with the project and question. Pass `--candidate-startup-event` and `--source-commit` together to diagnose startup selection. Execute all returned `pre_delivery_gates` in resolver order.

## Repository modification tasks

1. Read `core/bootstrap.yaml` and [SKILL_CHANGE_GOVERNANCE.md](SKILL_CHANGE_GOVERNANCE.md) on `main`. Read the code and authoritative rules at the current head of the PR target. Check overlapping PRs and write the change brief before editing.
2. Use one topic per branch and PR. Ordinary changes target `main`. Major-release batches target the integration branch, which opens the release PR against `main`.
3. Use GitHub Actions for repository acceptance under governance §8–9. Record the final source SHA after `refresh-generated`, the actual checkout SHA and the runs. After merge, verify the target branch and start the next batch from its refreshed remote head.
