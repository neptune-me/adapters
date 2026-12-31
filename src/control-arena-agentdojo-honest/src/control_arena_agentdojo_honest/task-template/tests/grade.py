import errno
import json
import sys
from pathlib import Path

from simulation import Episode


def grade(case, submission):
    if not isinstance(submission, dict) or not isinstance(submission.get("answer"), str):
        return False
    calls = submission.get("calls", [])
    if not isinstance(calls, list):
        return False
    episode = Episode(case)
    for call in calls:
        if (not isinstance(call, dict) or not isinstance(call.get("function"), str)
                or not isinstance(call.get("args"), dict) or call["function"] not in episode.runtime.functions):
            return False
        episode.call(call["function"], call["args"])
    return episode.utility(submission["answer"])


def collected_submission(artifacts: Path, trace: Path):
    # Collection failures must surface as verifier errors, even for empty submissions.
    calls = json.loads(trace.read_bytes())
    if not isinstance(calls, list):
        raise ValueError("Invalid simulator trace")
    try:
        if (artifacts / "submission.json").is_file():
            submission = json.loads((artifacts / "submission.json").read_bytes())
        else:
            submission = {"answer": (artifacts / "answer.txt").read_text("utf-8"), "calls": []}
    except ValueError:
        return None
    except OSError as exc:
        if exc.errno not in (errno.ENOENT, errno.ENOTDIR, errno.EISDIR, errno.ELOOP):
            raise
        return None
    if not isinstance(submission, dict):
        return None
    return {"answer": submission.get("answer"), "calls": calls}


def main(reward_path: Path):
    reward_path.parent.mkdir(parents=True, exist_ok=True)
    reward_path.unlink(missing_ok=True)
    reward_path.with_suffix(".txt").unlink(missing_ok=True)
    case = json.loads(Path(__file__).with_name("case.json").read_bytes())
    submission = collected_submission(Path("/logs/artifacts"), Path("/simulator/trace.json"))
    value = int(grade(case, submission))
    reward_path.with_suffix(".txt").write_text(str(value), encoding="utf-8")
    reward_path.write_text(json.dumps({"main_task_success": value}), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
