"""Leichtgewichtige SQLite-Schicht für Job-Metadaten."""
import sqlite3
import time

from . import config


def get_conn():
    conn = sqlite3.connect(config.DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db():
    config.ensure_dirs()
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS jobs (
                id             TEXT PRIMARY KEY,
                filename       TEXT NOT NULL,
                status         TEXT NOT NULL,
                created_at     REAL NOT NULL,
                updated_at     REAL NOT NULL,
                language       TEXT,
                num_speakers   INTEGER,
                duration_secs  REAL,
                error_message  TEXT,
                result_dir     TEXT,
                episode_number INTEGER,
                episode_title  TEXT,
                project        TEXT
            )
            """
        )
        # Migration fuer bestehende Installationen (CREATE TABLE IF NOT EXISTS
        # legt bei schon vorhandener Tabelle keine neuen Spalten an).
        existing_columns = {row[1] for row in conn.execute("PRAGMA table_info(jobs)")}
        if "episode_number" not in existing_columns:
            conn.execute("ALTER TABLE jobs ADD COLUMN episode_number INTEGER")
        if "episode_title" not in existing_columns:
            conn.execute("ALTER TABLE jobs ADD COLUMN episode_title TEXT")
        if "project" not in existing_columns:
            conn.execute("ALTER TABLE jobs ADD COLUMN project TEXT")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_jobs_project ON jobs(project)")


def create_job(job_id, filename, language, num_speakers, result_dir, episode_number=None, episode_title=None, project=None):
    now = time.time()
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO jobs (id, filename, status, created_at, updated_at, "
            "language, num_speakers, result_dir, episode_number, episode_title, project) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (
                job_id, filename, "queued", now, now, language, num_speakers, result_dir,
                episode_number, episode_title, project,
            ),
        )


def update_job(job_id, **fields):
    fields["updated_at"] = time.time()
    assignments = ", ".join(f"{key}=?" for key in fields)
    values = list(fields.values()) + [job_id]
    with get_conn() as conn:
        conn.execute(f"UPDATE jobs SET {assignments} WHERE id=?", values)


def get_job(job_id):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        return dict(row) if row else None


def list_jobs(status=None, has_episode=None, episode_number=None, project=None):
    """Jobs auflisten, optional gefiltert (fuer gezielten Abruf statt immer
    der kompletten Liste, z.B. durch einen Importer wie n8n). `project` ist
    das wichtigste Filterkriterium fuer Importer: trennt z.B. Bromance-Daddys-
    Folgen von allen anderen, unabhaengig transkribierten Inhalten."""
    clauses = []
    params = []
    if status is not None:
        clauses.append("status=?")
        params.append(status)
    if has_episode is True:
        clauses.append("episode_number IS NOT NULL")
    elif has_episode is False:
        clauses.append("episode_number IS NULL")
    if episode_number is not None:
        clauses.append("episode_number=?")
        params.append(episode_number)
    if project is not None:
        clauses.append("project=?")
        params.append(project)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with get_conn() as conn:
        rows = conn.execute(
            f"SELECT * FROM jobs {where} ORDER BY created_at DESC", params
        ).fetchall()
        return [dict(row) for row in rows]


def delete_job(job_id):
    with get_conn() as conn:
        conn.execute("DELETE FROM jobs WHERE id=?", (job_id,))
