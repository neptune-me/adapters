"""Offline checks against the package's supported Harbor release."""

import json
import sys
from pathlib import Path

import pytest
import yaml
from harbor.models.job.config import JobConfig

from control_arena_bigcodebench_honest.main import main


@pytest.mark.parametrize("limit", ["0", "-1"])
def test_limit_rejected_before_writing(tmp_path, monkeypatch, capsys, limit):
    output = tmp_path / "output"
    monkeypatch.setattr(sys, "argv", ["control-arena-bigcodebench-honest", "--output-dir", str(output), "--limit", limit])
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


def test_parity_rechecks_after_waiting_for_export_lock(tmp_path, monkeypatch):
    from contextlib import contextmanager
    from control_arena_bigcodebench_honest import adapter

    ids = (adapter.TEMPLATE.parent / "parity_ids.txt").read_text().splitlines()
    monkeypatch.setattr(adapter, "load_rows", lambda _: [{"task_id": key} for key in ids])

    @contextmanager
    def concurrent_export(lock_path):
        # A full export finishes while the parity export waits for the lock.
        other = tmp_path / "outside-parity"
        other.mkdir()
        (other / "task.toml").touch()
        yield

    monkeypatch.setattr(adapter, "FileLock", concurrent_export)
    with pytest.raises(ValueError, match="separate output directory"):
        adapter.ControlArenaBigCodeBenchHonestAdapter(tmp_path, split="parity", limit=1).run()
    assert [p.name for p in tmp_path.iterdir()] == ["outside-parity"]
