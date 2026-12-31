import runpy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from control_arena_bigcodebench_honest.adapter import TEMPLATE


def test_regrade_and_storage_failure(tmp_path, monkeypatch):
    main = runpy.run_path(str(TEMPLATE / "tests/grade.py"))["main"]
    reward = tmp_path / "reward.json"
    sample = tmp_path / "sample.json"
    sample.write_text('{"input":"example"}')
    artifact = tmp_path / "solution.py"
    artifact.write_text("pass")
    paths = {"/tests/sample.json": sample, "/logs/artifacts/solution.py": artifact}
    monkeypatch.setitem(main.__globals__, "Path", paths.__getitem__)

    def evaluate(task, *, log_dir, **kwargs):
        assert Path(log_dir) == tmp_path / "inspect"
        Path(log_dir).mkdir(exist_ok=True)
        assert not list(Path(log_dir).glob("*.eval"))
        (Path(log_dir) / "current.eval").touch()
        verdict = SimpleNamespace(value="C" if artifact.exists() else "I")
        result = SimpleNamespace(scores={"main_task_success": verdict})
        return [SimpleNamespace(status="success", samples=[result])]

    monkeypatch.setitem(main.__globals__, "eval", evaluate)
    for score in (1, 1, 0):
        if not score:
            artifact.unlink()
        main(reward)
        assert reward.with_suffix(".txt").read_text().strip() == str(score)
    paths["/logs/artifacts/solution.py"] = Mock()
    paths["/logs/artifacts/solution.py"].read_text.side_effect = OSError(5, "storage error")
    with pytest.raises(OSError, match="storage error"):
        main(reward)
    assert not list(tmp_path.glob("reward.*"))
    assert not list((tmp_path / "inspect").glob("*.eval"))
