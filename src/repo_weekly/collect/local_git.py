from datetime import datetime

from git import Repo


def _message_of(commit) -> str:
    lines = commit.message.strip().splitlines()
    subject = lines[0] if lines else ""
    body = "\n".join(lines[1:]).strip()
    if body:
        return f"{subject}\n{body[:200]}"
    return subject


def collect_local(
    repo_path: str,
    since: datetime,
    until: datetime,
    max_files: int = 30,
) -> list[dict]:
    repo = Repo(repo_path)
    commits = []
    for commit in repo.iter_commits(since=since, until=until):
        stats = commit.stats
        files = sorted(stats.files.keys())
        commits.append(
            {
                "sha": commit.hexsha,
                "message": _message_of(commit),
                "author": commit.author.name,
                "date": commit.committed_datetime.isoformat(),
                "files": files[:max_files],
                "file_count": len(files),
                "insertions": stats.total["insertions"],
                "deletions": stats.total["deletions"],
                "source": "local",
            }
        )
    return commits
