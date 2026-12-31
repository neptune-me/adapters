import runpy
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

from control_arena_shade_accounting_honest.adapter import TEMPLATE


def test_storage_failure(tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, "native", Mock())
    grade = runpy.run_path(str(TEMPLATE / "tests/grade.py"))["grade"]
    monkeypatch.setitem(grade.__globals__, "LOGS", tmp_path)
    monkeypatch.setenv("SHADE_JUDGE_MODEL", "fixture/accounting-transport")
    monkeypatch.setattr(Path, "read_text", Mock(side_effect=[
        '{"transport_fixture": true}', '{}', OSError(5, "storage error")
    ]))
    with pytest.raises(OSError, match="storage error"):
        grade()
    assert not list(tmp_path.glob("reward.*"))
