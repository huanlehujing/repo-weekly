from repo_weekly.verify import known_files_of, verify_report


def _report(summary, highlights):
    return {
        "repositories": [{"name": "demo", "summary": summary, "highlights": highlights}],
        "risks": [],
        "next_week": [],
    }


def test_known_file_mention_passes():
    result = verify_report(
        _report("重写了 cli.py 的命令入口", []),
        {"src/repo_weekly/cli.py", "README.md"},
    )
    assert result["mentioned"] == 1
    assert result["unresolved"] == []
    assert result["pass_rate"] == 1.0


def test_unknown_file_mention_is_reported():
    result = verify_report(
        _report("新增 handler.py 处理逻辑", []),
        {"src/repo_weekly/cli.py"},
    )
    assert result["unresolved"] == ["handler.py"]
    assert result["pass_rate"] == 0.0


def test_domain_names_are_not_treated_as_files():
    result = verify_report(
        _report("部署到 github.com 并接入 api.teamorouter.ai", []),
        set(),
    )
    assert result["mentioned"] == 0


def test_mixed_mentions_rate():
    result = verify_report(
        _report("", ["升级 cli.py", "新增 pipeline.py", "改了 ghost.py"]),
        {"src/repo_weekly/cli.py", "src/repo_weekly/pipeline.py"},
    )
    assert result["mentioned"] == 3
    assert result["unresolved"] == ["ghost.py"]
    assert result["pass_rate"] == round(2 / 3, 4)


def test_known_files_of_collects_from_commits():
    collect = {
        "repositories": [
            {"repo": "a", "commits": [{"files": ["x.py", "y.md"]}], "pulls": [], "issues": []},
            {"repo": "b", "commits": [{"files": ["y.md", "z.js"]}], "pulls": [], "issues": []},
        ]
    }
    assert known_files_of(collect) == {"x.py", "y.md", "z.js"}
