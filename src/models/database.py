import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Optional
from src.config import DATABASE_URL


def get_db_path() -> str:
    """Extract path from DATABASE_URL like 'sqlite:///ctae.db'"""
    return DATABASE_URL.replace("sqlite:///", "")


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: Optional[str] = None) -> None:
    """Create all tables if not exists."""
    if db_path:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
    else:
        conn = get_connection()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS jobs (
            id TEXT PRIMARY KEY,
            status TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            audio_path TEXT,
            original_filename TEXT,
            original_format TEXT,
            transcript_json TEXT,
            analysis_json TEXT,
            error_message TEXT
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status)")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS actions (
            id TEXT PRIMARY KEY,
            job_id TEXT NOT NULL,
            type TEXT NOT NULL,
            description TEXT NOT NULL,
            assignee TEXT NOT NULL,
            recipient TEXT,
            subject TEXT,
            body TEXT,
            deadline TEXT,
            reminder_date TEXT,
            status TEXT DEFAULT 'pending',
            inferred_from TEXT,
            created_at TEXT NOT NULL,
            decided_at TEXT,
            decided_by TEXT,
            FOREIGN KEY (job_id) REFERENCES jobs(id)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_actions_job_id ON actions(job_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_actions_status ON actions(status)")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS decision_logs (
            id TEXT PRIMARY KEY,
            action_id TEXT NOT NULL,
            job_id TEXT NOT NULL,
            decision TEXT NOT NULL,
            rule_created BOOLEAN DEFAULT FALSE,
            rule_pattern TEXT,
            timestamp TEXT NOT NULL,
            FOREIGN KEY (action_id) REFERENCES actions(id),
            FOREIGN KEY (job_id) REFERENCES jobs(id)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_decision_logs_action_id ON decision_logs(action_id)")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS rules (
            id TEXT PRIMARY KEY,
            pattern TEXT NOT NULL,
            action_type TEXT,
            assignee TEXT,
            decision TEXT NOT NULL,
            hit_count INTEGER DEFAULT 0,
            created_at TEXT NOT NULL
        )
    """)

    conn.commit()

    # Pipeline runs table for stage metadata
    conn.execute("""
        CREATE TABLE IF NOT EXISTS pipeline_runs (
            id TEXT PRIMARY KEY,
            job_id TEXT NOT NULL,
            stage_name TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending',
            model_version TEXT,
            prompt_id TEXT,
            prompt_content TEXT,
            started_at TEXT,
            completed_at TEXT,
            duration_ms INTEGER,
            output_hash TEXT,
            error_message TEXT,
            FOREIGN KEY (job_id) REFERENCES jobs(id)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_pipeline_runs_job ON pipeline_runs(job_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_pipeline_runs_stage ON pipeline_runs(stage_name)")

    # Participants table for speaker resolution
    conn.execute("""
        CREATE TABLE IF NOT EXISTS participants (
            id TEXT PRIMARY KEY,
            job_id TEXT NOT NULL,
            speaker_label TEXT NOT NULL,
            resolved_name TEXT,
            confidence REAL,
            method TEXT,
            FOREIGN KEY (job_id) REFERENCES jobs(id)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_participants_job ON participants(job_id)")

    conn.close()


def create_job(original_filename: str, original_format: str, job_id: Optional[str] = None, db_path: Optional[str] = None) -> dict:
    if job_id is None:
        job_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    if db_path:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
    else:
        conn = get_connection()
    conn.execute(
        "INSERT INTO jobs (id, status, created_at, updated_at, original_filename, original_format) VALUES (?, ?, ?, ?, ?, ?)",
        (job_id, "queued", now, now, original_filename, original_format)
    )
    conn.commit()
    conn.close()
    return {"id": job_id, "status": "queued", "created_at": now, "updated_at": now, "original_filename": original_filename}


def get_job(job_id: str, db_path: Optional[str] = None) -> Optional[dict]:
    if db_path:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
    else:
        conn = get_connection()
    cursor = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,))
    row = cursor.fetchone()
    conn.close()
    if row:
        return {key: row[key] for key in row.keys()}
    return None


def update_job_status(job_id: str, status: str, error_message: Optional[str] = None, db_path: Optional[str] = None) -> None:
    now = datetime.now(timezone.utc).isoformat()
    if db_path:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
    else:
        conn = get_connection()
    if error_message:
        conn.execute(
            "UPDATE jobs SET status = ?, updated_at = ?, error_message = ? WHERE id = ?",
            (status, now, error_message, job_id)
        )
    else:
        conn.execute(
            "UPDATE jobs SET status = ?, updated_at = ? WHERE id = ?",
            (status, now, job_id)
        )
    conn.commit()
    conn.close()


def update_job_result(job_id: str, transcript_json: str, analysis_json: str, db_path: Optional[str] = None) -> None:
    now = datetime.now(timezone.utc).isoformat()
    if db_path:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
    else:
        conn = get_connection()
    conn.execute(
        "UPDATE jobs SET status = ?, updated_at = ?, transcript_json = ?, analysis_json = ? WHERE id = ?",
        ("completed", now, transcript_json, analysis_json, job_id)
    )
    conn.commit()
    conn.close()


def update_job_audio_path(job_id: str, audio_path: str, db_path: Optional[str] = None) -> None:
    now = datetime.now(timezone.utc).isoformat()
    if db_path:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
    else:
        conn = get_connection()
    conn.execute(
        "UPDATE jobs SET audio_path = ?, updated_at = ? WHERE id = ?",
        (audio_path, now, job_id)
    )
    conn.commit()
    conn.close()


def list_jobs(db_path: Optional[str] = None) -> list[dict]:
    if db_path:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
    else:
        conn = get_connection()
    cursor = conn.execute("SELECT * FROM jobs ORDER BY created_at DESC")
    rows = cursor.fetchall()
    conn.close()
    return [{key: row[key] for key in row.keys()} for row in rows]


# ---- Action CRUD ----

def create_action(
    job_id: str,
    action_type: str,
    description: str,
    assignee: str,
    recipient: Optional[str] = None,
    subject: Optional[str] = None,
    body: Optional[str] = None,
    deadline: Optional[str] = None,
    reminder_date: Optional[str] = None,
    inferred_from: Optional[str] = None,
    db_path: Optional[str] = None,
) -> dict:
    action_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    if db_path:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
    else:
        conn = get_connection()
    conn.execute(
        """INSERT INTO actions
           (id, job_id, type, description, assignee, recipient, subject, body,
            deadline, reminder_date, status, inferred_from, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (action_id, job_id, action_type, description, assignee, recipient, subject,
         body, deadline, reminder_date, "pending", inferred_from, now),
    )
    conn.commit()
    conn.close()
    return {"id": action_id, "job_id": job_id, "type": action_type, "description": description,
            "assignee": assignee, "status": "pending", "created_at": now}


def get_actions_for_job(job_id: str, db_path: Optional[str] = None) -> list[dict]:
    if db_path:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
    else:
        conn = get_connection()
    cursor = conn.execute("SELECT * FROM actions WHERE job_id = ? ORDER BY created_at", (job_id,))
    rows = cursor.fetchall()
    conn.close()
    return [{key: row[key] for key in row.keys()} for row in rows]


def get_action(action_id: str, db_path: Optional[str] = None) -> Optional[dict]:
    if db_path:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
    else:
        conn = get_connection()
    cursor = conn.execute("SELECT * FROM actions WHERE id = ?", (action_id,))
    row = cursor.fetchone()
    conn.close()
    if row:
        return {key: row[key] for key in row.keys()}
    return None


def update_action_decision(
    action_id: str,
    decision: str,
    decided_by: str = "user",
    db_path: Optional[str] = None,
) -> None:
    now = datetime.now(timezone.utc).isoformat()
    if db_path:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
    else:
        conn = get_connection()
    conn.execute(
        "UPDATE actions SET status = ?, decided_at = ?, decided_by = ? WHERE id = ?",
        (decision, now, decided_by, action_id),
    )
    conn.commit()
    conn.close()


def create_decision_log(
    action_id: str,
    job_id: str,
    decision: str,
    rule_created: bool = False,
    rule_pattern: Optional[str] = None,
    db_path: Optional[str] = None,
) -> dict:
    log_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    if db_path:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
    else:
        conn = get_connection()
    conn.execute(
        """INSERT INTO decision_logs
           (id, action_id, job_id, decision, rule_created, rule_pattern, timestamp)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (log_id, action_id, job_id, decision, rule_created, rule_pattern, now),
    )
    conn.commit()
    conn.close()
    return {"id": log_id, "action_id": action_id, "job_id": job_id, "decision": decision,
            "timestamp": now}


def get_decisions_for_job(job_id: str, db_path: Optional[str] = None) -> list[dict]:
    if db_path:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
    else:
        conn = get_connection()
    cursor = conn.execute(
        "SELECT * FROM decision_logs WHERE job_id = ? ORDER BY timestamp", (job_id,))
    rows = cursor.fetchall()
    conn.close()
    return [{key: row[key] for key in row.keys()} for row in rows]


def create_rule(
    pattern: str,
    decision: str,
    action_type: Optional[str] = None,
    assignee: Optional[str] = None,
    db_path: Optional[str] = None,
) -> dict:
    rule_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    if db_path:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
    else:
        conn = get_connection()
    conn.execute(
        """INSERT INTO rules (id, pattern, action_type, assignee, decision, hit_count, created_at)
           VALUES (?, ?, ?, ?, ?, 0, ?)""",
        (rule_id, pattern, action_type, assignee, decision, now),
    )
    conn.commit()
    conn.close()
    return {"id": rule_id, "pattern": pattern, "decision": decision, "created_at": now}


def get_rules(db_path: Optional[str] = None) -> list[dict]:
    if db_path:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
    else:
        conn = get_connection()
    cursor = conn.execute("SELECT * FROM rules ORDER BY created_at DESC")
    rows = cursor.fetchall()
    conn.close()
    return [{key: row[key] for key in row.keys()} for row in rows]


def delete_rule(rule_id: str, db_path: Optional[str] = None) -> bool:
    if db_path:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
    else:
        conn = get_connection()
    conn.execute("DELETE FROM rules WHERE id = ?", (rule_id,))
    conn.commit()
    deleted = conn.total_changes > 0
    conn.close()
    return deleted


# ---- Pipeline Run CRUD ----

def create_pipeline_run(job_id: str, stage_name: str, db_path: Optional[str] = None) -> str:
    run_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    conn = get_connection() if db_path is None else _connect(db_path)
    conn.execute(
        "INSERT INTO pipeline_runs (id, job_id, stage_name, status, started_at) VALUES (?, ?, ?, 'running', ?)",
        (run_id, job_id, stage_name, now),
    )
    conn.commit()
    conn.close()
    return run_id


def complete_pipeline_run(run_id: str, status: str, duration_ms: int, output_hash: Optional[str] = None, error_message: Optional[str] = None, model_version: Optional[str] = None, prompt_content: Optional[str] = None, db_path: Optional[str] = None) -> None:
    now = datetime.now(timezone.utc).isoformat()
    conn = get_connection() if db_path is None else _connect(db_path)
    conn.execute(
        """UPDATE pipeline_runs SET status = ?, completed_at = ?, duration_ms = ?,
           output_hash = ?, error_message = ?, model_version = ?, prompt_content = ?
           WHERE id = ?""",
        (status, now, duration_ms, output_hash, error_message, model_version, prompt_content, run_id),
    )
    conn.commit()
    conn.close()


def get_pipeline_runs(job_id: str, db_path: Optional[str] = None) -> list[dict]:
    conn = get_connection() if db_path is None else _connect(db_path)
    cursor = conn.execute("SELECT * FROM pipeline_runs WHERE job_id = ? ORDER BY started_at", (job_id,))
    rows = cursor.fetchall()
    conn.close()
    return [{key: row[key] for key in row.keys()} for row in rows]


def get_pipeline_run(job_id: str, stage_name: str, db_path: Optional[str] = None) -> Optional[dict]:
    conn = get_connection() if db_path is None else _connect(db_path)
    cursor = conn.execute(
        "SELECT * FROM pipeline_runs WHERE job_id = ? AND stage_name = ? ORDER BY started_at DESC LIMIT 1",
        (job_id, stage_name),
    )
    row = cursor.fetchone()
    conn.close()
    if row:
        return {key: row[key] for key in row.keys()}
    return None


# ---- Participant CRUD ----

def create_participant(job_id: str, speaker_label: str, resolved_name: Optional[str] = None, confidence: Optional[float] = None, method: Optional[str] = None, db_path: Optional[str] = None) -> dict:
    pid = str(uuid.uuid4())
    conn = get_connection() if db_path is None else _connect(db_path)
    conn.execute(
        "INSERT INTO participants (id, job_id, speaker_label, resolved_name, confidence, method) VALUES (?, ?, ?, ?, ?, ?)",
        (pid, job_id, speaker_label, resolved_name, confidence, method),
    )
    conn.commit()
    conn.close()
    return {"id": pid, "speaker_label": speaker_label, "resolved_name": resolved_name}


def get_participants(job_id: str, db_path: Optional[str] = None) -> list[dict]:
    conn = get_connection() if db_path is None else _connect(db_path)
    cursor = conn.execute("SELECT * FROM participants WHERE job_id = ?", (job_id,))
    rows = cursor.fetchall()
    conn.close()
    return [{key: row[key] for key in row.keys()} for row in rows]


def _connect(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def extract_and_store_actions(job_id: str, analysis_json: str, db_path: Optional[str] = None) -> list[dict]:
    """
    Parse action_items from analysis JSON and store as actions in DB.
    Called after job completes. Returns list of created action dicts.
    """
    import json
    try:
        data = json.loads(analysis_json)
    except Exception:
        return []

    created = []
    action_items = data.get("action_items", [])
    calendar_events = data.get("calendar_events", [])

    for item in action_items:
        action = create_action(
            job_id=job_id,
            action_type="task",
            description=item.get("description", ""),
            assignee=item.get("assignee", "PRIMARY_USER"),
            deadline=item.get("deadline"),
        )
        created.append(action)

    for event in calendar_events:
        action = create_action(
            job_id=job_id,
            action_type="calendar",
            description=event.get("title", ""),
            assignee="PRIMARY_USER",
            deadline=event.get("date"),
            body=str(event.get("duration_minutes", "")),
        )
        created.append(action)

    return created