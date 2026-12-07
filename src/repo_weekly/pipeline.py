import json
import webbrowser
from datetime import date
from pathlib import Path

from repo_weekly.collect import collect_all
from repo_weekly.ima import archive_to_ima, report_to_markdown
from repo_weekly.mail import send_email
from repo_weekly.paths import RUNS_DIR
from repo_weekly.render import build_items, render_index, render_report
from repo_weekly.store import db
from repo_weekly.summarize import LLMClient, summarize
from repo_weekly.verify import known_files_of, verify_report
from repo_weekly.weeks import parse_date, parse_week_key, prev_week, week_key, window_bounds


def resolve_range(
    week: str | None,
    since: str | None,
    until: str | None,
) -> tuple[date, date]:
    if week and (since or until):
        raise ValueError("--week 与 --since/--until 不能同时使用")
    if week:
        return parse_week_key(week)
    if since or until:
        if not (since and until):
            raise ValueError("--since 与 --until 需要成对提供")
        return parse_date(since), parse_date(until)
    return prev_week(date.today())


def run_weekly(
    settings,
    *,
    week: str | None = None,
    since: str | None = None,
    until: str | None = None,
    skip_mail: bool = False,
    skip_ima: bool = False,
    no_open: bool = False,
    force_mail: bool = False,
    force_ima: bool = False,
) -> dict:
    start, end = resolve_range(week, since, until)
    key = week_key(start)
    label = f"{key}（{start} ~ {end}）"

    since_dt, until_dt = window_bounds(start, end)
    collect_result = collect_all(settings, since_dt, until_dt)

    llm_cfg = settings.section("llm")
    api_key = settings.secret("llm")["api_key"]
    model = llm_cfg.get("model", "deepseek-v4-flash")
    timeout = float(llm_cfg.get("timeout_seconds", 120))
    client = LLMClient(llm_cfg["base_url"], api_key, timeout=timeout)
    report, prompt_tokens, completion_tokens = summarize(client, model, label, collect_result)

    verify_result = verify_report(report, known_files_of(collect_result))

    total_commits = sum(len(item["commits"]) for item in collect_result["repositories"])
    stats = {
        "week": key,
        "start": str(start),
        "end": str(end),
        "repos": len(collect_result["repositories"]),
        "commits": total_commits,
        "warnings": collect_result["warnings"],
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "verify": verify_result,
    }

    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    html_path = render_report(
        week_key=key,
        start_date=str(start),
        end_date=str(end),
        report=report,
        verify_result=verify_result,
        collect_result=collect_result,
        stats=stats,
        out_dir=RUNS_DIR,
    )
    stats["html"] = str(html_path)

    conn = db.connect()
    db.init_db(conn)
    report_id = db.upsert_report(
        conn,
        week_key=key,
        start_date=str(start),
        end_date=str(end),
        status="ok",
        report_json=report,
        collect_json=collect_result,
        verify_json=verify_result,
        html_path=str(html_path),
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
    )

    if skip_mail:
        stats["mail"] = "skipped"
    else:
        existing = db.get_delivery(conn, report_id, "mail")
        if existing and existing["status"] == "ok" and not force_mail:
            stats["mail"] = "already_sent"
        else:
            attempts = send_email(
                settings.secrets,
                f"[开发周报] {key} · {start} ~ {end}",
                html_path.read_text(encoding="utf-8"),
            )
            db.upsert_delivery(
                conn, report_id=report_id, channel="mail", status="ok", attempts=attempts, error=None
            )
            stats["mail"] = f"sent({attempts})"

    if skip_ima:
        stats["ima"] = "skipped"
    else:
        existing = db.get_delivery(conn, report_id, "ima")
        if existing and existing["status"] == "ok" and not force_ima:
            stats["ima"] = "already_archived"
        else:
            ima_cfg = settings.config.get("ima") or {}
            knowledge_base_name = ima_cfg.get("knowledge_base_name", "")
            if not knowledge_base_name:
                raise KeyError("config.yaml 缺少 ima.knowledge_base_name")
            markdown = report_to_markdown(
                key,
                str(start),
                str(end),
                build_items(report, collect_result),
                report.get("risks") or [],
                report.get("next_week") or [],
            )
            media_id = archive_to_ima(
                settings.secrets, knowledge_base_name, f"开发周报 {key}", markdown
            )
            db.upsert_delivery(
                conn,
                report_id=report_id,
                channel="ima",
                status="ok",
                attempts=1,
                error=None,
            )
            stats["ima"] = f"archived({media_id})" if media_id else "archived"

    index_path = render_index(conn, RUNS_DIR)
    stats["index"] = str(index_path)
    conn.close()

    if not no_open:
        webbrowser.open(index_path.as_uri())

    return stats


def report_latest() -> dict:
    conn = db.connect()
    db.init_db(conn)
    row = conn.execute("SELECT * FROM reports ORDER BY id DESC LIMIT 1").fetchone()
    conn.close()
    if row is None:
        return {}
    return {
        "week": row["week_key"],
        "start": row["start_date"],
        "end": row["end_date"],
        "updated_at": row["updated_at"],
        "html": row["html_path"],
        "prompt_tokens": row["prompt_tokens"],
        "completion_tokens": row["completion_tokens"],
        "verify": json.loads(row["verify_json"] or "{}"),
    }
