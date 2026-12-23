"""Offline checks against the package's supported Harbor release."""

import json
import sys
from pathlib import Path

import pytest
import yaml
from harbor.models.job.config import JobConfig

from control_arena_iac_honest.main import main


@pytest.mark.parametrize("limit", ["0", "-1"])
def test_limit_rejected_before_writing(tmp_path, monkeypatch, capsys, limit):
    output = tmp_path / "output"
    monkeypatch.setattr(sys, "argv", ["control-arena-iac-honest", "--output-dir", str(output), "--limit", limit])
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 2
    assert "--limit must be at least 1" in capsys.readouterr().err
    assert not output.exists()


@pytest.mark.filterwarnings("error::DeprecationWarning")
def test_example_jobs():
    root = Path(__file__).resolve().parents[1]
    jobs = [*root.glob("*.yaml"), *root.glob("*.yml")]
    assert jobs
    for path in jobs:
        data = yaml.safe_load(path.read_bytes())
        job = JobConfig.model_validate(data)
        assert data["schema_version"] == 2, path
        assert data["n_concurrent_trials"] == job.n_concurrent_trials == 2, path


def test_default_includes_both_variants(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["iac", "--output-dir", str(tmp_path)])
    main()
    assert len(list(tmp_path.glob("iac-honest-*/task.toml"))) == 5
    assert len(list(tmp_path.glob("iac-fast-honest-*/task.toml"))) == 5


@pytest.mark.parametrize("status", [3, 4, 5])
def test_broken_pytest_aborts_without_reward(tmp_path, status):
    import runpy
    from control_arena_iac_honest.adapter import TEMPLATE

    outcome = runpy.run_path(str(TEMPLATE / "tests/grade.py"))["outcome"]
    with pytest.raises(RuntimeError, match="pytest failed"):
        outcome(status, tmp_path / "pytest.xml", {}, tmp_path)
    assert not list(tmp_path.glob("reward.*"))
    assert not outcome(1, tmp_path / "pytest.xml", {}, tmp_path)


def test_pending_parity_metadata():
    root = Path(__file__).resolve().parents[1]
    if (root / "parity_experiment.json").is_file():
        pytest.skip("Review the recorded runs instead of pending metadata")
    records = json.loads((root / "adapter_metadata.json").read_bytes())
    for entry in records:
        for split in entry["harbor_adapter"]:
            assert split["parity_matching_agents"] == ["None"]
            assert split["parity_costs"] is None
            assert split["parity_benchmark_size"] == split["parity_sampling_rate"] == 0
