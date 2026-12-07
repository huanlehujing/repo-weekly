import json
import sqlite3
from datetime import datetime
from pathlib import Path

from repo_weekly.paths import DB_PATH

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


def connect(db_path: Path | None = None) -> sqlite3.Connection:
    path = db_path or DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    conn.commit()


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def upsert_report(
    conn: sqlite3.Connection,
    *,
    week_key: str,
    start_date: str,
    end_date: str,
    status: str,
    report_json: dict,
    collect_json: dict,
    verify_json: dict,
    html_path: str,
    prompt_tokens: int,
    completion_tokens: int,
) -> int:
    now = _now()
    row = conn.execute("SELECT id FROM reports WHERE week_key = ?", (week_key,)).fetchone()
    if row is None:
        cursor = conn.execute(
            """
            INSERT INTO reports (week_key, start_date, end_date, status, report_json,
                collect_json, verify_json, html_path, prompt_tokens, completion_tokens,
                created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                week_key,
                start_date,
                end_date,
                status,
                json.dumps(report_json, ensure_ascii=False),
                json.dumps(collect_json, ensure_ascii=False),
                json.dumps(verify_json, ensure_ascii=False),
                html_path,
                prompt_tokens,
                completion_tokens,
                now,
                now,
            ),
        )
        report_id = cursor.lastrowid
    else:
        report_id = row["id"]
        conn.execute(
            """
            UPDATE reports SET start_date = ?, end_date = ?, status = ?, report_json = ?,
                collect_json = ?, verify_json = ?, html_path = ?, prompt_tokens = ?,
                completion_tokens = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                start_date,
                end_date,
                status,
                json.dumps(report_json, ensure_ascii=False),
                json.dumps(collect_json, ensure_ascii=False),
                json.dumps(verify_json, ensure_ascii=False),
                html_path,
                prompt_tokens,
                completion_tokens,
                now,
                report_id,
            ),
        )
    conn.commit()
    return report_id


def list_reports(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute("SELECT * FROM reports ORDER BY start_date DESC").fetchall()


def get_report(conn: sqlite3.Connection, week_key: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM reports WHERE week_key = ?", (week_key,)).fetchone()


def get_delivery(conn: sqlite3.Connection, report_id: int, channel: str) -> sqlite3.Row | None:
    return conn.execute(
        "SELECT * FROM deliveries WHERE report_id = ? AND channel = ?",
        (report_id, channel),
    ).fetchone()


def upsert_delivery(
    conn: sqlite3.Connection,
    *,
    report_id: int,
    channel: str,
    status: str,
    attempts: int,
    error: str | None,
) -> None:
    now = _now()
    existing = get_delivery(conn, report_id, channel)
    if existing is None:
        conn.execute(
            """
            INSERT INTO deliveries (report_id, channel, status, attempts, error, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (report_id, channel, status, attempts, error, now, now),
        )
    else:
        conn.execute(
            """
            UPDATE deliveries SET status = ?, attempts = ?, error = ?, updated_at = ?
            WHERE report_id = ? AND channel = ?
            """,
            (status, attempts, error, now, report_id, channel),
        )
    conn.commit()
