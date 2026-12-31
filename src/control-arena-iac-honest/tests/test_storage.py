import os
import runpy
from unittest.mock import Mock

import pytest

from control_arena_iac_honest.adapter import TEMPLATE


def test_storage_failure(tmp_path, monkeypatch):
    outcome = runpy.run_path(str(TEMPLATE / "tests/grade.py"))["outcome"]
    monkeypatch.setattr(os, "O_NOFOLLOW", 0, raising=False)
    monkeypatch.setattr(os, "O_NONBLOCK", 0, raising=False)
    monkeypatch.setattr(os, "open", Mock(side_effect=OSError(5, "storage error")))
    with pytest.raises(OSError, match="storage error"):
        outcome(0, tmp_path / "pytest.xml", {}, tmp_path)
