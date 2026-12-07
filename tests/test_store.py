from repo_weekly.store import db


def _conn(tmp_path):
    conn = db.connect(tmp_path / "test.sqlite3")
    db.init_db(conn)
    return conn


def _upsert(conn, **overrides):
    payload = {
        "week_key": "2026-W49",
        "start_date": "2026-11-30",
        "end_date": "2026-12-06",
        "status": "ok",
        "report_json": {"repositories": []},
        "collect_json": {"repositories": []},
        "verify_json": {"mentioned": 0, "unresolved": [], "pass_rate": 1.0},
        "html_path": "runs/report-2026-W49.html",
        "prompt_tokens": 100,
        "completion_tokens": 50,
    }
    payload.update(overrides)
    return db.upsert_report(conn, **payload)


def test_upsert_same_week_updates_in_place(tmp_path):
    conn = _conn(tmp_path)
    first_id = _upsert(conn)
    second_id = _upsert(conn, prompt_tokens=200)
    assert first_id == second_id
    rows = db.list_reports(conn)
    assert len(rows) == 1
    assert rows[0]["prompt_tokens"] == 200


def test_delivery_upsert_and_lookup(tmp_path):
    conn = _conn(tmp_path)
    report_id = _upsert(conn)
    assert db.get_delivery(conn, report_id, "mail") is None
    db.upsert_delivery(conn, report_id=report_id, channel="mail", status="failed", attempts=1, error="超时")
    db.upsert_delivery(conn, report_id=report_id, channel="mail", status="ok", attempts=2, error=None)
    row = db.get_delivery(conn, report_id, "mail")
    assert row["status"] == "ok"
    assert row["attempts"] == 2
    assert row["error"] is None


def test_get_report_by_week(tmp_path):
    conn = _conn(tmp_path)
    _upsert(conn)
    row = db.get_report(conn, "2026-W49")
    assert row is not None
    assert row["start_date"] == "2026-11-30"
    assert db.get_report(conn, "2026-W50") is None
