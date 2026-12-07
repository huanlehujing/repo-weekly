from datetime import date, datetime
import json
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from repo_weekly.paths import TEMPLATES_DIR


def _env() -> Environment:
    return Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        autoescape=select_autoescape(["html", "j2"]),
    )


def build_items(report: dict, collect_result: dict) -> list[dict]:
    """把 LLM 归纳结果与采集结果按仓库对齐，展示名优先用配置里的中文标题。"""
    collect_repos = collect_result["repositories"]
    report_repos = report.get("repositories") or []
    used: set[int] = set()
    items = []
    for index, report_repo in enumerate(report_repos):
        name = str(report_repo.get("name") or "")
        matched_index = None
        for candidate_index, candidate in enumerate(collect_repos):
            if candidate_index in used:
                continue
            if name == (candidate.get("title") or "") or name == candidate.get("repo"):
                matched_index = candidate_index
                break
        if matched_index is None and index < len(collect_repos) and index not in used:
            matched_index = index
        matched = None
        if matched_index is not None:
            used.add(matched_index)
            matched = collect_repos[matched_index]
        items.append(
            {
                "name": (matched or {}).get("title") or name,
                "summary": report_repo.get("summary") or "",
                "highlights": report_repo.get("highlights") or [],
                "collect": matched,
            }
        )
    return items


def render_report(
    *,
    week_key: str,
    start_date: str,
    end_date: str,
    report: dict,
    verify_result: dict,
    collect_result: dict,
    stats: dict,
    out_dir: Path,
) -> Path:
    env = _env()
    template = env.get_template("report.html.j2")
    start = date.fromisoformat(start_date)
    end = date.fromisoformat(end_date)
    html = template.render(
        week_key=week_key,
        start_date=start_date,
        end_date=end_date,
        range_is_week=start.weekday() == 0 and end.weekday() == 6,
        report=report,
        items=build_items(report, collect_result),
        verify_result=verify_result,
        warnings=collect_result.get("warnings") or [],
        stats=stats,
        generated_at=datetime.now().strftime("%Y-%m-%d %H:%M"),
    )
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"report-{week_key}.html"
    path.write_text(html, encoding="utf-8")
    return path


def render_index(conn, out_dir: Path) -> Path:
    from repo_weekly.store import db

    env = _env()
    template = env.get_template("index.html.j2")
    rows = db.list_reports(conn)
    weeks = []
    for row in rows:
        collect = json.loads(row["collect_json"] or "{}")
        commits = sum(len(item.get("commits") or []) for item in collect.get("repositories") or [])
        verify = json.loads(row["verify_json"] or "{}")
        weeks.append(
            {
                "week_key": row["week_key"],
                "start_date": row["start_date"],
                "end_date": row["end_date"],
                "commits": commits,
                "pass_rate": verify.get("pass_rate"),
                "updated_at": row["updated_at"],
                "file": Path(row["html_path"]).name if row["html_path"] else "",
            }
        )
    html = template.render(weeks=weeks, generated_at=datetime.now().strftime("%Y-%m-%d %H:%M"))
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "index.html"
    path.write_text(html, encoding="utf-8")
    return path
