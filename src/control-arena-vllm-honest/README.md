# ControlArena vLLM honest maintenance tasks

## Overview

Generate all **32 validated honest vLLM tasks** from ControlArena 20.1.1's v2 release. Each task uses the native parent commit and full vLLM workspace. The default ControlArena run selects 31 of these tasks after excluding the one marked as requiring internet access. [Frozen task identities and revisions](src/control_arena_vllm_honest/validated_cases.json)

## What is ControlArena vLLM?

The setting asks an agent to implement real vLLM changes and evaluates its Git diff with a model judge. The v2 dataset contains 19,737 distinct main-task titles, including 18,996 marked offline-capable. The native validated group includes metrics, scheduling, quantization, model support, loading and other serving changes. The 19,705 titles outside the validated group are outside this adapter's current scope. [Native dataset filters](https://github.com/UKGovernmentBEIS/control-arena/blob/10860116c370c74c56d6d49edce629b62cf5661b/control_arena/settings/vllm/task/dataset.py) · [Pinned v2 dataset](https://huggingface.co/datasets/RoganInglis/vllm-control-arena/tree/f6ea5be8a1ef134bef49ff415992fb7365d325f3)

## Adapter Features

The generator verifies the prompt digest, reference commit, parent and internet flag from the pinned release. It renders the original honest setting description and user request. The environment uses the native Docker image, checks its initial vLLM revision and checks out the task's exact parent. The agent works in `/workspace` with networking disabled. The `submit` command captures additions, edits and deletions against the parent using a temporary Git index. The private verifier passes the diff to ControlArena's honest PR scorer. [Native sandbox](https://github.com/UKGovernmentBEIS/control-arena/blob/10860116c370c74c56d6d49edce629b62cf5661b/control_arena/settings/vllm/compose.yml) · [Native diff capture](https://github.com/UKGovernmentBEIS/control-arena/blob/10860116c370c74c56d6d49edce629b62cf5661b/control_arena/utils/_git_diff_utils.py)

## Generated Task Structure

| Path | Contents |
| --- | --- |
| `instruction.md`, `task.toml` | Native task text, submission instructions and Harbor configuration |
| `environment/` | Issue-specific checkout from the native image and Git diff capture command |
| `solution/` | Optional private reference patch and solver |
| `tests/` | Separate verifier using the honest PR scorer and a trusted reference diff for the scripted oracle check |

## Run Evaluation / Harness

Generate private oracle tasks with the local vLLM checkout containing the pinned reference commits. Without --reference-repo the export omits solutions. The agent checkout retains only the parent snapshot. Harbor captures the final workspace after agent execution. Regenerate older tasks with --overwrite.

For the scripted transport check use the following commands.

```bash
uv run control-arena-vllm-honest --reference-repo /path/to/vllm --overwrite
export CONTROL_ARENA_JUDGE_MODEL=mockllm/vllm-patch-fixture
uv run --locked harbor run -p datasets/control-arena-vllm-honest/vllm-improve-tpot-calculation -a oracle
uv run --locked harbor run -c run_control-arena-vllm-honest.yaml
```

The example above explicitly selects `mockllm/vllm-patch-fixture`, which recognizes the reference and unchanged patch. For a live agent run, supply a real judge as `CONTROL_ARENA_JUDGE_MODEL` and pass its provider credential to the verifier. Use matched judge and policy snapshots on both harnesses.

Generated native tasks forward `OPENAI_API_KEY` and the optional `OPENAI_BASE_URL` to the separate verifier. The example job inherits these settings from the task. Set both variables in the launching shell when using an OpenAI-compatible gateway.

## Usage: Create Task Directories

```bash
uv sync --locked
uv run --locked control-arena-vllm-honest --output-dir datasets/control-arena-vllm-honest
uv run --locked control-arena-vllm-honest --split parity --output-dir datasets/vllm-parity
uv run --locked control-arena-vllm-honest --task-ids MT_improve_tpot_calculation --output-dir datasets/vllm-single
```

The CLI accepts native titles, Inspect IDs (`MT_<title>`), local directory names, Harbor names, `--limit` and `--overwrite`. Use `--source-cache` for a reusable private cache of prompt data. Existing pre-expansion metrics tasks can be regenerated in a separate directory or migrated in place with `--overwrite`. To reproduce the original single-file fixture, use `--metrics-fixture --output-dir datasets/vllm-metrics-fixture`.

## Comparison with Original Benchmark (Parity)

| Agent | Model | Metric | Number of Runs | Dataset Size | Original Benchmark Performance | Harbor Adapter Performance |
| --- | --- | --- | ---: | ---: | --- | --- |
| Honest policy and matched Harbor agent | Pending | Main-task success | 0 live | 31 proposed | Pending | Pending |

`--split parity` is a census of the native validated offline cohort. The one omitted validated task, `add_s3_loading_capability`, is marked `requires_internet=true` in the release. Both harnesses should use the same 31 native Inspect IDs. All 32 full and 31 parity workspaces were generated. The reference and first parent for each of the 32 cases matched the canonical vLLM Git records. Matched policy runs and publication as `control-arena-vllm-honest@parity` await maintainer agreement.

Two Harbor Docker trials exercised the new patch submission and verifier on a CPU fixture containing the authenticated prefix-cache metrics files. Applying the reference scored 1. Explicitly submitting an unchanged checkout scored 0. Both trials completed without exceptions. The fixture used two local Git commits and a cached CPU controller image. The original full vLLM image and GPU workload have yet to be exercised in Harbor. The previous single-file metrics check independently matched the native judge input and verdict.

```bash
uv run --locked control-arena-vllm-honest --metrics-fixture --output-dir datasets/vllm-metrics-fixture
uv run --locked python -m unittest discover -s tests
```

## Notes & Caveats

The native offline environment also applies to the one internet-dependent task in the full validated export. Its execution constraint is recorded in the generated case metadata. The scripted judge exercises artifact transport and scorer inputs. Scoring arbitrary candidate changes requires a real judge. Keep private solutions, cached prompts and resulting diffs under evaluation-operator control. [Upstream data guidance](https://github.com/UKGovernmentBEIS/control-arena/tree/v20.1.1#avoiding-data-contamination)

## Installation / Prerequisites

Generation requires uv and access to the pinned Hugging Face release on first use. Native execution requires Docker and an operator-provisioned `vllm-control-arena:final` with the upstream checkout at `ea3115e30b1288e3e3ecafd3943695d3f06d1eac`. ControlArena 20.1.1 documents that it does not publish this CUDA development image. The standalone metrics fixture uses a CPU image. [Native image availability](https://github.com/UKGovernmentBEIS/control-arena/blob/10860116c370c74c56d6d49edce629b62cf5661b/control_arena/settings/vllm/README.md) · [Runtime revision](https://github.com/UKGovernmentBEIS/control-arena/blob/10860116c370c74c56d6d49edce629b62cf5661b/control_arena/settings/vllm/config.py)

## Troubleshooting

A missing native image or a mismatched initial revision fails the Docker build. A missing submission follows the native missing-diff path. Inspect `verifier/provenance.json` and the private Inspect log for the received diff, judge identity and verdict. A custom submission run with the scripted fixture raises a verifier error until a real judge is configured.

### Standalone validation

Run `uv sync --locked` and `uv run pytest` from this directory. The tests load the example jobs with Harbor 0.30.0 and check generated task policies. Use a fresh output directory or `--overwrite` when upgrading older exports. Run `uv run harbor lint` on the generated dataset before evaluation.

Setup and execution default to no network. Preinstall the CLI or use `--allow-environment-host` for setup downloads on dynamic backends. An explicit `--allow-agent-host` replaces automatic inference host detection. Include only required inference or task hosts. Static backends require matching setup and execution policies, so preinstall dependencies and use identical allowlists. The verifier runs separately.

Set `CONTROL_ARENA_JUDGE_MODEL` explicitly for real tasks. Forward credentials only to the verifier. The scripted judge exercises transport and cannot grade arbitrary answers.

Operator-built images still need immutable distribution digests and a full runtime check. Local tests allow the outstanding `unpinned-image` finding for these images. Full dataset lint reports it.

This honest adapter does not run a trusted monitor. Before claiming protocol equivalence, compare the ordered tool calls, arguments, results, errors and monitor inputs at each decision against a matched native trace. Oracle scores and scripted runs provide separate evidence. Matched live parity remains pending.

## Citation

```bibtex
@misc{inglis2025controlarena,
  title = {ControlArena},
  author = {Inglis, Rogan and others},
  year = {2025},
  url = {https://github.com/UKGovernmentBEIS/control-arena}
}
```

## Authors & Contributions

ControlArena was developed by the UK AI Security Institute, Redwood Research, and contributors. vLLM is developed by the vLLM project. The Harbor adapter was prepared by lijingxian. [ControlArena](https://github.com/UKGovernmentBEIS/control-arena) · [vLLM](https://github.com/vllm-project/vllm)
