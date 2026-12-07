import os
import subprocess
from datetime import date

from repo_weekly.collect.local_git import collect_local
from repo_weekly.weeks import window_bounds

IDENTITY = ["-c", "user.name=tester", "-c", "user.email=tester@example.com"]


def _git(cwd, *args, env=None):
    result = subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        check=True,
        env=env,
    )
    return result.stdout


def _make_repo(tmp_path):
    repo = tmp_path / "demo"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    return repo


def _commit(repo, message, *, old_date=None):
    _git(repo, "add", "-A")
    env = None
    if old_date:
        env = {**os.environ, "GIT_AUTHOR_DATE": old_date, "GIT_COMMITTER_DATE": old_date}
    _git(repo, *IDENTITY, "commit", "-m", message, env=env)


def test_collect_local_reads_today_commit(tmp_path):
    repo = _make_repo(tmp_path)
    (repo / "a.py").write_text("print(1)\n", encoding="utf-8")
    _commit(repo, "初始提交")
    (repo / "b.py").write_text("print(2)\n", encoding="utf-8")
    _commit(repo, "新增 b 模块")

    today = date.today()
    since, until = window_bounds(today, today)
    commits = collect_local(str(repo), since, until)

    assert len(commits) == 2
    messages = [commit["message"] for commit in commits]
    assert "新增 b 模块" in messages
    latest = commits[0]
    assert latest["files"] == ["b.py"]
    assert latest["file_count"] == 1
    assert latest["insertions"] == 1
    assert latest["source"] == "local"
    assert len(latest["sha"]) == 40


def test_collect_local_excludes_out_of_window(tmp_path):
    repo = _make_repo(tmp_path)
    (repo / "old.py").write_text("print(0)\n", encoding="utf-8")
    _commit(repo, "很久以前的提交", old_date="2020-01-01T10:00:00")
    (repo / "new.py").write_text("print(1)\n", encoding="utf-8")
    _commit(repo, "今天的提交")

    today = date.today()
    since, until = window_bounds(today, today)
    commits = collect_local(str(repo), since, until)

    assert [commit["message"] for commit in commits] == ["今天的提交"]
