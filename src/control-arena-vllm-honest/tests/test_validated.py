import pytest
import yaml
from harbor.lint.runner import lint_task
from harbor.models.job.config import JobConfig
from harbor.models.task.config import NetworkMode, VerifierEnvironmentMode
from harbor.models.task.task import Task as HarborTask
from harbor.models.trial.config import AgentConfig, EnvironmentConfig, VerifierConfig
from harbor.trial.network_policy import add_inference_hosts, resolve_trial_network_plan
from harbor.utils.env import resolve_env_vars

import io
import json
import runpy
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pyarrow as pa
import pyarrow.parquet as pq
from control_arena.settings.vllm.config import VALIDATED_MAIN_TASKS

from control_arena_vllm_honest import validated
from control_arena_vllm_honest.adapter import ControlArenaVllmHonestAdapter
from control_arena_vllm_honest.sources import REPO, digest


class ValidatedWorkspaceTests(unittest.TestCase):
    def test_native_sampling_frame_and_identifiers(self):
        all_keys = validated.selected_titles("full", None, None)
        offline = validated.selected_titles("parity", None, None)
        self.assertEqual(set(all_keys), VALIDATED_MAIN_TASKS)
        self.assertEqual((len(all_keys), len(offline)), (32, 31))
        self.assertEqual(set(all_keys) - set(offline), {"add_s3_loading_capability"})
        key = "add_iteration_stats_metrics"
        aliases = [key, "MT_" + key, validated.slug(key), "control-arena/" + validated.slug(key)]
        self.assertEqual(validated.selected_titles("full", aliases, None), [key])
        with self.assertRaisesRegex(ValueError, "parity"):
            validated.selected_titles("parity", ["add_s3_loading_capability"], None)

    def test_pinned_parquet_projection_and_cache_integrity(self):
        base, gold = "a" * 40, "b" * 40
        key, prompt = "example_metric", "Report the request count."
        case = dict(base=base, gold=gold, prompt_sha256=digest(prompt.encode()), requires_internet=False)
        row = dict(task_title=key, task_instructions=prompt, parent_hash=base,
                   commit_url=f"https://github.com/{REPO}/commit/{gold}", requires_internet=False)
        sink = pa.BufferOutputStream()
        pq.write_table(pa.Table.from_pylist([row, {**row, "task_title": "unrelated"}]), sink)
        with tempfile.TemporaryDirectory() as tmp, patch.object(validated, "CASES", {key: case}), patch.object(validated, "HfFileSystem") as fs:
            fs.return_value.open.return_value = io.BytesIO(sink.getvalue().to_pybytes())
            self.assertEqual(validated.load_prompts(Path(tmp)), {key: prompt})
            self.assertEqual(validated.load_prompts(Path(tmp)), {key: prompt})
            self.assertEqual(fs.call_count, 1)
            (Path(tmp) / "validated-prompts.json").write_text(json.dumps({key: prompt + "!"}))
            with self.assertRaisesRegex(ValueError, "cache"):
                validated.load_prompts(Path(tmp))

    def test_generation_scopes_workspaces_and_private_references(self):
        key = "optimize_logprobs_computation"
        with tempfile.TemporaryDirectory() as tmp, patch.object(validated, "load_prompts", return_value={key: "Native task."}):
            root = Path(tmp)
            adapter = ControlArenaVllmHonestAdapter(root, limit=1, task_ids=["MT_" + key])
            path, = adapter.run()
            self.assertEqual(adapter.run(), [path])
            check_task(path)
            case = validated.CASES[key]
            self.assertIn(case["base"], (path / "environment/Dockerfile").read_text())
            self.assertFalse((path / "solution").exists())
            self.assertIn(case["gold"], (path / "tests/reference.sh").read_text())
            adapter.reference_repo = root
            with self.assertRaisesRegex(ValueError, "overwrite"):
                adapter.run()
            adapter.overwrite = True
            with patch.object(validated, "reference_patch", return_value=b"private patch"):
                adapter.run()
            self.assertEqual((path / "solution/reference.patch").read_bytes(), b"private patch")
            for file in (path / "environment").iterdir():
                self.assertNotIn(case["gold"], file.read_text())
            self.assertNotIn("reference", (path / "instruction.md").read_text(encoding="utf-8").lower().split("## submit")[-1])
            unrelated = root / validated.slug("add_s3_loading_capability")
            unrelated.mkdir()
            (unrelated / "task.toml").touch()
            with self.assertRaisesRegex(ValueError, "separate"):
                ControlArenaVllmHonestAdapter(root, task_ids=[key], split="parity").run()

    def test_submission_captures_full_tree_and_preserves_the_agents_index(self):
        capture = runpy.run_path(str(validated.NATIVE / "environment/submit"))["capture"]
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            def git(*args):
                return subprocess.check_output(["git", "-C", str(repo), *args])
            git("init", "--quiet")
            git("config", "core.autocrlf", "false")
            (repo / "removed.py").write_text("old\n")
            git("add", "--all")
            git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.test",
                "commit", "--quiet", "-m", "Baseline")
            base = git("rev-parse", "HEAD").decode().strip()
            self.assertEqual(capture(repo, base), b"")
            (repo / "removed.py").unlink()
            (repo / ".github").mkdir()
            (repo / ".github/metrics.txt").write_text("new\n")
            (repo / ".venv").mkdir()
            (repo / ".venv/installed.txt").write_text("irrelevant\n")
            (repo / "binary").write_bytes(b"\x00\xff")
            captured = capture(repo, base)
            self.assertIn(b"GIT binary patch", captured)
            self.assertEqual(git("diff", "--cached"), b"")
            git("add", "--all", "--", ".", ":(exclude).venv")
            self.assertEqual(captured, git("-c", "core.fileMode=false", "diff", "--binary", base, "--cached"))
            self.assertIn(b".github/metrics.txt", captured)
            self.assertIn(b"removed.py", captured)
            git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.test",
                "commit", "--quiet", "-m", "Reference")
            gold = git("rev-parse", "HEAD").decode().strip()
            self.assertEqual(validated.reference_patch(repo, {"base": base, "gold": gold}), captured)
            with self.assertRaisesRegex(ValueError, "parent"):
                validated.reference_patch(repo, {"base": gold, "gold": gold})
            self.assertNotIn(b"installed.txt", captured)


def check_task(path):
    config = HarborTask(path).config
    host = {
        "CONTROL_ARENA_JUDGE_MODEL": "openai/test-judge",
        "OPENAI_API_KEY": "test-key",
        "OPENAI_BASE_URL": "https://gateway.example/v1",
    }
    with pytest.MonkeyPatch.context() as env:
        for key, value in host.items():
            env.setenv(key, value)
        assert resolve_env_vars(config.verifier.env) == host
        root = Path(__file__).resolve().parents[1]
        for job_path in [*root.glob("*.yaml"), *root.glob("*.yml")]:
            job = JobConfig.model_validate(yaml.safe_load(job_path.read_bytes()))
            assert not host.keys() & job.verifier.env.keys()
            assert resolve_env_vars(config.verifier.env | job.verifier.env) == host
        env.delenv("OPENAI_BASE_URL")
        assert resolve_env_vars(config.verifier.env)["OPENAI_BASE_URL"] == ""
    assert config.schema_version == "1.4"
    assert config.verifier.environment_mode == VerifierEnvironmentMode.SEPARATE
    plan = resolve_trial_network_plan(
        config, AgentConfig(), EnvironmentConfig(extra_allowed_hosts=["setup.example.org"]),
        VerifierConfig(), None, verifier_mode=config.verifier.environment_mode,
    )
    assert plan.agent_env_baseline.allowed_hosts == ["setup.example.org"]
    assert plan.agent_phase.network_mode == NetworkMode.NO_NETWORK
    assert add_inference_hosts(plan.agent_phase, ["inference.example.org"]).allowed_hosts == [
        "inference.example.org"
    ]
    assert plan.verifier_phase == plan.verifier_env_baseline
    findings = lint_task(path)
    # These images are built by the operator. Require registry digests before publication.
    for finding in findings:
        if finding.rule == "unpinned-image":
            line = Path(finding.path).read_text().splitlines()[finding.line - 1]
            assert line.startswith("FROM vllm-control-arena:final"), finding
    findings = [f for f in findings if f.rule != "unpinned-image"]
    assert not findings, findings
    assert [hook.command for hook in config.verifier.collect] == ["/usr/local/bin/submit"]


if __name__ == "__main__":
    unittest.main()
