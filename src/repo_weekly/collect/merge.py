def merge_commits(local: list[dict], remote: list[dict]) -> list[dict]:
    by_sha: dict[str, dict] = {}
    for commit in local:
        by_sha[commit["sha"]] = dict(commit)
    for commit in remote:
        existing = by_sha.get(commit["sha"])
        if existing is None:
            by_sha[commit["sha"]] = dict(commit)
        else:
            existing["author_login"] = commit.get("author_login")
    merged = list(by_sha.values())

    def sort_key(commit: dict) -> str:
        return commit.get("date") or ""

    merged.sort(key=sort_key)
    return merged


def recent(commits: list[dict], limit: int) -> list[dict]:
    if len(commits) <= limit:
        return commits
    return commits[-limit:]
