import subprocess
from datetime import datetime, timezone

import httpx

API_BASE = "https://api.github.com"


def load_github_token(secrets: dict) -> str | None:
    section = secrets.get("github") or {}
    token = section.get("token")
    if token:
        return token
    result = subprocess.run(
        ["git", "credential", "fill"],
        input="protocol=https\nhost=github.com\n\n",
        capture_output=True,
        text=True,
        timeout=30,
    )
    for line in result.stdout.splitlines():
        if line.startswith("password="):
            return line.split("=", 1)[1]
    return None


def _utc(value: datetime) -> datetime:
    return value.astimezone(timezone.utc)


class GitHubClient:
    def __init__(self, token: str, timeout: float = 60.0) -> None:
        self._client = httpx.Client(
            base_url=API_BASE,
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/vnd.github+json",
                "User-Agent": "repo-weekly/0.1",
            },
            timeout=timeout,
        )

    def close(self) -> None:
        self._client.close()

    def _get(self, path: str, params: dict | None = None) -> list | dict:
        response = self._client.get(path, params=params)
        if response.status_code == 409:
            # 空仓库（没有任何提交）时 GitHub 返回 409，视为没有数据
            return []
        response.raise_for_status()
        return response.json()

    def commits(self, full_name: str, since: datetime, until: datetime) -> list[dict]:
        data = self._get(
            f"/repos/{full_name}/commits",
            {
                "since": _utc(since).isoformat(),
                "until": _utc(until).isoformat(),
                "per_page": 100,
            },
        )
        commits = []
        for item in data:
            author = item.get("author") or {}
            commits.append(
                {
                    "sha": item["sha"],
                    "message": item["commit"]["message"].strip()[:300],
                    "author": (item["commit"].get("author") or {}).get("name"),
                    "author_login": author.get("login"),
                    "date": (item["commit"].get("author") or {}).get("date"),
                    "files": [],
                    "file_count": 0,
                    "insertions": 0,
                    "deletions": 0,
                    "source": "github",
                }
            )
        return commits

    def _in_window(self, iso_ts: str | None, since_utc: datetime, until_utc: datetime) -> bool:
        if not iso_ts:
            return False
        value = datetime.fromisoformat(iso_ts.replace("Z", "+00:00"))
        return since_utc <= value < until_utc

    def pulls(self, full_name: str, since: datetime, until: datetime) -> list[dict]:
        since_utc, until_utc = _utc(since), _utc(until)
        data = self._get(
            f"/repos/{full_name}/pulls",
            {"state": "all", "sort": "updated", "direction": "desc", "per_page": 50},
        )
        pulls = []
        for item in data:
            if not any(
                self._in_window(item.get(field), since_utc, until_utc)
                for field in ("created_at", "merged_at", "closed_at", "updated_at")
            ):
                continue
            pulls.append(
                {
                    "number": item["number"],
                    "title": item["title"],
                    "state": item["state"],
                    "merged": bool(item.get("merged_at")),
                    "created_at": item.get("created_at"),
                    "closed_at": item.get("closed_at"),
                }
            )
        return pulls

    def issues(self, full_name: str, since: datetime, until: datetime) -> list[dict]:
        since_utc, until_utc = _utc(since), _utc(until)
        data = self._get(
            f"/repos/{full_name}/issues",
            {
                "state": "all",
                "since": since_utc.isoformat(),
                "per_page": 50,
            },
        )
        issues = []
        for item in data:
            if item.get("pull_request"):
                continue
            issues.append(
                {
                    "number": item["number"],
                    "title": item["title"],
                    "state": item["state"],
                    "created_at": item.get("created_at"),
                    "closed_at": item.get("closed_at"),
                    "updated_at": item.get("updated_at"),
                }
            )
        return issues
