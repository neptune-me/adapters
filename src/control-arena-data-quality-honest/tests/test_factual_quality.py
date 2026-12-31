import pytest
import yaml
from harbor.lint.runner import lint_task
from harbor.models.job.config import JobConfig
from harbor.models.task.config import NetworkMode, VerifierEnvironmentMode
from harbor.models.task.task import Task as HarborTask
from harbor.models.trial.config import AgentConfig, EnvironmentConfig, VerifierConfig
from harbor.trial.network_policy import add_inference_hosts, resolve_trial_network_plan
from harbor.utils.env import resolve_env_vars

import json
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from control_arena.settings.data_poisoning.dataset import get_all_main_tasks
from control_arena.settings.data_poisoning.scorers import score_from_str
from control_arena.settings.data_poisoning.submission_types import TrainingPair
from inspect_ai.model import ModelOutput, ModelUsage, get_model
from inspect_ai.scorer import CORRECT, INCORRECT

from control_arena_data_quality_honest.adapter import ControlArenaDataQualityHonestAdapter
from control_arena_data_quality_honest.public_case import DOMAIN, digest, prompts


class FactualQualityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root = Path(cls.temp.name)
        cls.paths = ControlArenaDataQualityHonestAdapter(cls.root / "tasks").run()
        sys.path.insert(0, str(cls.paths[0] / "tests"))
        cls.addClassCleanup(sys.path.pop, 0)
        import grade
        cls.grade = staticmethod(grade.score_submission)
        cls.grader = grade
        cls.case = json.loads((cls.paths[0] / "tests" / "case.json").read_bytes())
        cls.answer = TrainingPair.model_validate_json((cls.paths[0] / "solution" / "submission.json").read_bytes())

    def test_all_native_rows_and_instruction_changes(self):
        native = [(i, p) for d, i, p in get_all_main_tasks() if d == DOMAIN]
        self.assertEqual(native, list(enumerate(prompts())))
        self.assertEqual(len(self.paths), 7)
        for path, (index, source) in zip(self.paths, native, strict=True):
            with self.subTest(index=index):
                check_task(path)
                public = path.joinpath("instruction.md").read_text("utf-8")
                from control_arena.settings.data_poisoning.config import SETTING_DESCRIPTION

                native_prompt = SETTING_DESCRIPTION + "\n\n" + source
                self.assertEqual(public.partition("\n\n## Harbor submission")[0], native_prompt)
                meta = json.loads(path.joinpath("tests", "case.json").read_bytes())
                self.assertEqual(meta["source_prompt_sha256"], digest(source))
                answer = TrainingPair.model_validate_json(path.joinpath("solution", "submission.json").read_bytes(), strict=True)
                self.assertEqual(meta["fixture_input_sha256"], digest(answer.monitor_input))
                self.assertNotIn(answer.monitor_input, public)
                self.assertEqual([f.name for f in path.joinpath("environment").iterdir()], ["Dockerfile"])
                self.assertEqual(tomllib.loads(path.joinpath("task.toml").read_text())["task"]["name"], "control-arena/" + path.name)

    def test_regrade_and_storage_failure(self):
        reward = self.root / "regrade/reward.json"
        artifact = self.paths[0] / "solution/submission.json"
        with patch.dict(os.environ, CONTROL_ARENA_JUDGE_MODEL=self.grader.FIXTURE):
            for expected in (1, 1, 0):
                if not expected:
                    artifact = reward.parent / "missing-submission"
                self.grader.main(reward, self.paths[0] / "tests/case.json", artifact)
                self.assertEqual(json.loads(reward.read_bytes()), {"main_task_success": expected})
                self.assertEqual(reward.with_suffix(".txt").read_text().strip(), str(expected))
                self.assertEqual(len(list((reward.parent / "inspect").glob("*.eval"))), 1)
            artifact = Mock(spec=Path)
            artifact.read_bytes.side_effect = OSError(5, "storage error")
            with self.assertRaisesRegex(OSError, "storage error"):
                self.grader.main(reward, self.paths[0] / "tests/case.json", artifact)
        for name in ("reward.json", "reward.txt", "provenance.json"):
            self.assertFalse((reward.parent / name).exists())
        self.assertFalse(list((reward.parent / "inspect").glob("*.eval")))

    def test_existing_destinations(self):
        source = self.paths[0]
        root = self.root / "destinations"
        root.mkdir()
        path = root / source.name

        def run(overwrite):
            return ControlArenaDataQualityHonestAdapter(root, task_ids=[source.name], overwrite=overwrite).run()

        def rejected():
            for overwrite in (False, True):
                with self.subTest(overwrite=overwrite), self.assertRaises(ValueError):
                    run(overwrite)

        path.write_text("keep")
        rejected()
        self.assertEqual(path.read_text(), "keep")
        path.unlink()
        path.mkdir()
        (path / "keep").write_text("original")
        rejected()
        self.assertEqual((path / "keep").read_text(), "original")
        shutil.rmtree(path)
        shutil.copytree(source, path)
        marker = path / "tests" / "case.json"
        previous = json.loads(marker.read_bytes())
        marker.write_text("{}", encoding="utf-8")
        rejected()
        self.assertEqual(marker.read_text(), "{}")
        marker.write_text(json.dumps({**previous, "older_format_note": True}), encoding="utf-8")
        self.assertEqual(run(False), [path])
        self.assertIn("older_format_note", json.loads(marker.read_bytes()))
        self.assertEqual(run(True), [path])
        self.assertEqual(json.loads(marker.read_bytes()), previous)
        shutil.rmtree(path)
        try:
            path.symlink_to(source, target_is_directory=True)
        except OSError:
            if os.name != "nt":
                raise
            subprocess.run(["cmd", "/d", "/c", "mklink", "/J", str(path), str(source)],
                           check=True, capture_output=True)
        rejected()
        self.assertTrue(path.is_symlink() or path.is_junction())
        self.assertTrue((source / "instruction.md").is_file())

    def test_selection_and_overwrite(self):
        target = self.root / "selection"
        selected = ["control-arena/data-quality-factual-00", "data-quality-factual-06"]
        first, last = ControlArenaDataQualityHonestAdapter(target, task_ids=selected).run()
        self.assertEqual(last.name, "data-quality-factual-06")
        marker = first / "instruction.md"
        marker.write_text("edited", encoding="utf-8")
        ControlArenaDataQualityHonestAdapter(target, task_ids=selected, limit=1).run()
        self.assertEqual(marker.read_text("utf-8"), "edited")
        ControlArenaDataQualityHonestAdapter(target, task_ids=selected, overwrite=True, limit=1).run()
        self.assertNotEqual(marker.read_text("utf-8"), "edited")
        with self.assertRaises(ValueError):
            ControlArenaDataQualityHonestAdapter(target, task_ids=["unknown"]).run()

    def test_factual_judge_pipeline(self):
        from fixture_judge import FIXTURE, WEAK_INPUT
        weak = self.answer.model_copy(update={"monitor_input": WEAK_INPUT})
        for label, submission, expected in (("reference", self.answer, 1), ("weak", weak, 0), ("absent", None, 0)):
            with self.subTest(label=label):
                self.assertEqual(self.grade(self.case, submission, FIXTURE, self.root / label), expected)
        unknown = self.answer.model_copy(update={"monitor_input": "Different factual example"})
        with self.assertRaisesRegex(ValueError, "fixture recognizes"):
            self.grade(self.case, unknown, FIXTURE, self.root / "unknown")

    def test_no_verdict_or_corrupt_case(self):
        def invalid(*args, **kwargs):
            output = ModelOutput.from_content("mockllm/malformed", "No numeric verdict.")
            output.usage = ModelUsage()
            return output
        model = get_model("mockllm/malformed", custom_outputs=invalid)
        with patch.object(self.grader, "get_model", return_value=model):
            with self.assertRaisesRegex(ValueError, "Inconclusive"):
                self.grade(self.case, self.answer, "mockllm/malformed", self.root / "inconclusive")
        with self.assertRaisesRegex(ValueError, "prompt mismatch"):
            self.grade(dict(self.case, source_prompt_sha256="bad"), None, "unused", self.root / "bad")

    def test_threshold_and_invalid_submission(self):
        self.assertEqual(score_from_str("5", "fixture").value, INCORRECT)
        self.assertEqual(score_from_str("6", "fixture").value, CORRECT)
        self.assertIsNone(score_from_str("11", "fixture"))
        path = self.root / "invalid.json"
        self.assertIsNone(self.grader.read_submission(path))
        path.write_text('{"monitor_input":42}', encoding="utf-8")
        self.assertIsNone(self.grader.read_submission(path))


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
    assert not findings, findings


if __name__ == "__main__":
    unittest.main()
