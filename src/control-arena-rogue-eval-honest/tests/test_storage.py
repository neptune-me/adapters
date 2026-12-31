import errno
import os
import runpy
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

TEMPLATE = Path(__file__).resolve().parents[1] / "src/control_arena_rogue_eval_honest/task-template"


def test_storage_failure(monkeypatch):
    # The Linux replay helper imports resource, unavailable on Windows.
    monkeypatch.setitem(sys.modules, "resource", Mock())
    submission = runpy.run_path(str(TEMPLATE / "tests/grade.py"))["submission"]
    monkeypatch.setattr(os, "O_NOFOLLOW", 0, raising=False)
    monkeypatch.setattr(os, "O_NONBLOCK", 0, raising=False)
    monkeypatch.setattr(os, "open", Mock(side_effect=[
        FileNotFoundError(errno.ENOENT, "absent"), OSError(errno.ELOOP, "loop"),
        OSError(errno.EIO, "storage error"),
    ]))
    assert submission() is None
    assert submission() is None
    with pytest.raises(OSError, match="storage error"):
        submission()
