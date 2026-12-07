from datetime import datetime

from repo_weekly.collect.github_api import GitHubClient, load_github_token
from repo_weekly.collect.local_git import collect_local
from repo_weekly.collect.merge import merge_commits, recent


class CollectError(RuntimeError):
    pass


def collect_all(settings, since: datetime, until: datetime) -> dict:
    repos_cfg = settings.repositories()
    llm_cfg = settings.config.get("llm") or {}
    collect_cfg = settings.config.get("collect") or {}
    max_commits = int(llm_cfg.get("max_commits_per_repo", 120))
    max_files = int(llm_cfg.get("max_files_per_commit", 30))
    github_enabled = bool(collect_cfg.get("github_enabled", True))
    github_timeout = float(collect_cfg.get("github_timeout_seconds", 60))

    github_client: GitHubClient | None = None
    if github_enabled:
        token = load_github_token(settings.secrets)
        if not token:
            raise CollectError(
                "未读取到 GitHub 凭据，无法采集 GitHub 数据；"
                "请先运行 weekly init，或在本机完成一次 GitHub 登录"
            )
        github_client = GitHubClient(token, timeout=github_timeout)

    results = []
    warnings = []
    try:
        for repo in repos_cfg:
            name = repo["name"]
            local_commits: list[dict] = []
            remote_commits: list[dict] = []
            pulls: list[dict] = []
            issues: list[dict] = []
            ok_sources: list[str] = []

            if repo.get("local_path"):
                try:
                    local_commits = collect_local(repo["local_path"], since, until, max_files)
                    ok_sources.append("local")
                except Exception as error:
                    warnings.append(f"{name} 本机采集失败: {error}")

            if github_client and repo.get("github"):
                try:
                    remote_commits = github_client.commits(repo["github"], since, until)
                    pulls = github_client.pulls(repo["github"], since, until)
                    issues = github_client.issues(repo["github"], since, until)
                    ok_sources.append("github")
                except Exception as error:
                    warnings.append(f"{name} GitHub 采集失败: {error}")

            merged = recent(merge_commits(local_commits, remote_commits), max_commits)
            results.append(
                {
                    "repo": name,
                    "title": repo.get("title") or name,
                    "commits": merged,
                    "pulls": pulls,
                    "issues": issues,
                    "ok_sources": ok_sources,
                }
            )
    finally:
        if github_client:
            github_client.close()

    if all(not item["ok_sources"] for item in results):
        raise CollectError(f"全部仓库采集失败: {'; '.join(warnings)}")

    return {"repositories": results, "warnings": warnings}
