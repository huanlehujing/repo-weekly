from repo_weekly.collect.merge import merge_commits, recent


def _local(sha, date):
    return {
        "sha": sha,
        "message": "本地版本",
        "date": date,
        "files": ["src/a.py"],
        "file_count": 1,
        "source": "local",
    }


def _remote(sha, date, login="huanlehujing"):
    return {
        "sha": sha,
        "message": "远端版本",
        "date": date,
        "author_login": login,
        "files": [],
        "file_count": 0,
        "source": "github",
    }


def test_same_sha_merges_with_local_fields():
    local = [_local("aaa", "2026-12-01T10:00:00+08:00")]
    remote = [_remote("aaa", "2026-12-01T02:00:00Z")]
    merged = merge_commits(local, remote)
    assert len(merged) == 1
    assert merged[0]["source"] == "local"
    assert merged[0]["files"] == ["src/a.py"]
    assert merged[0]["author_login"] == "huanlehujing"


def test_remote_only_commit_is_kept():
    merged = merge_commits([], [_remote("bbb", "2026-12-02T10:00:00Z")])
    assert len(merged) == 1
    assert merged[0]["sha"] == "bbb"


def test_merge_is_sorted_by_date():
    local = [_local("ccc", "2026-12-03T10:00:00+08:00")]
    remote = [_remote("ddd", "2026-12-01T10:00:00Z")]
    merged = merge_commits(local, remote)
    assert [commit["sha"] for commit in merged] == ["ddd", "ccc"]


def test_recent_keeps_tail():
    commits = [{"sha": str(i), "date": f"2026-12-0{i}"} for i in range(1, 6)]
    kept = recent(commits, 3)
    assert [commit["sha"] for commit in kept] == ["3", "4", "5"]
