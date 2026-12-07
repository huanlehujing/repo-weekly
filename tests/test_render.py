from repo_weekly.render import build_items, render_report
from repo_weekly.store import db

REPORT = {
    "repositories": [
        {
            "name": "daily-briefing",
            "summary": "完成邮件推送链路",
            "highlights": ["重写 cli.py 的命令入口"],
        }
    ],
    "risks": ["push 模块缺少超时控制"],
    "next_week": ["补上 push 的重试测试"],
}

VERIFY = {"mentioned": 1, "unresolved": [], "pass_rate": 1.0}

COLLECT = {
    "repositories": [
        {
            "repo": "daily-briefing",
            "title": "每日信息简报",
            "commits": [{"sha": "a" * 40, "files": ["cli.py"]}],
            "pulls": [],
            "issues": [],
        }
    ],
    "warnings": [],
}

STATS = {"commits": 1, "repos": 1, "prompt_tokens": 800, "completion_tokens": 300}


def test_render_report_contains_key_sections(tmp_path):
    path = render_report(
        week_key="2026-W49",
        start_date="2026-11-30",
        end_date="2026-12-06",
        report=REPORT,
        verify_result=VERIFY,
        collect_result=COLLECT,
        stats=STATS,
        out_dir=tmp_path,
    )
    html = path.read_text(encoding="utf-8")
    assert "2026-W49" in html
    assert "每日信息简报" in html
    assert "daily-briefing" not in html
    assert "重写 cli.py 的命令入口" in html
    assert "push 模块缺少超时控制" in html
    assert "补上 push 的重试测试" in html
    assert "1/1" in html


def test_build_items_falls_back_to_position_on_name_drift(tmp_path):
    report = {
        "repositories": [
            {"name": "每日简报", "summary": "漂移的名字", "highlights": []},
            {"name": "会议纪要", "summary": "名字一致", "highlights": []},
        ],
        "risks": [],
        "next_week": [],
    }
    collect = {
        "repositories": [
            {"repo": "daily-briefing", "title": "每日信息简报", "commits": [{"sha": "a" * 40, "files": []}], "pulls": [], "issues": []},
            {"repo": "meeting-minutes", "title": "会议纪要", "commits": [], "pulls": [], "issues": []},
        ],
        "warnings": [],
    }
    items = build_items(report, collect)
    assert items[0]["name"] == "每日信息简报"
    assert items[0]["collect"]["repo"] == "daily-briefing"
    assert items[1]["name"] == "会议纪要"
    assert items[1]["collect"]["repo"] == "meeting-minutes"


def test_render_index_lists_weeks(tmp_path):
    conn = db.connect(tmp_path / "render.sqlite3")
    db.init_db(conn)
    db.upsert_report(
        conn,
        week_key="2026-W49",
        start_date="2026-11-30",
        end_date="2026-12-06",
        status="ok",
        report_json=REPORT,
        collect_json=COLLECT,
        verify_json=VERIFY,
        html_path=str(tmp_path / "report-2026-W49.html"),
        prompt_tokens=1,
        completion_tokens=1,
    )
    from repo_weekly.render import render_index

    path = render_index(conn, tmp_path)
    html = path.read_text(encoding="utf-8")
    assert "2026-W49" in html
    assert "report-2026-W49.html" in html
    assert "1 条提交" in html
