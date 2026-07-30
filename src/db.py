"""
db.py

SQLite persistence for ResumeIQ analysis history. Every /analyze run is
saved here so it can be listed on /history and revisited later — the gap
analysis, ATS score, and every other results-page feature all read the
same stored resume/job text back out instead of re-extracting it.

Resume version tracking: analyses that share the same (normalized) job
description are grouped by `job_description_hash` and numbered by
`version`, so uploading a revised resume against the same job posting
automatically becomes "version 2", "version 3", etc. for that posting.
"""

import hashlib
import json
import os
import sqlite3
from contextlib import contextmanager

DB_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "data", "resumeiq.db")
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS analyses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    resume_filename TEXT NOT NULL,
    job_description TEXT NOT NULL,
    resume_text TEXT NOT NULL,
    overall_score REAL NOT NULL,
    skills_score REAL NOT NULL,
    experience_score REAL NOT NULL,
    keyword_score REAL NOT NULL,
    education_score REAL NOT NULL,
    missing_items TEXT NOT NULL,
    resume_skills TEXT NOT NULL,
    jd_skills TEXT NOT NULL,
    job_description_hash TEXT NOT NULL DEFAULT '',
    version INTEGER NOT NULL DEFAULT 1
);
"""


@contextmanager
def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def _hash_jd(job_description):
    normalized = " ".join((job_description or "").split()).lower()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _migrate_schema(conn):
    """Add version-tracking columns to a pre-existing database, and
    backfill job_description_hash/version for any rows created before
    those columns existed. No-op on a fresh database (already has them)."""
    cols = {row["name"] for row in conn.execute("PRAGMA table_info(analyses)").fetchall()}
    added_hash = False

    if "version" not in cols:
        conn.execute("ALTER TABLE analyses ADD COLUMN version INTEGER NOT NULL DEFAULT 1")
    if "job_description_hash" not in cols:
        conn.execute("ALTER TABLE analyses ADD COLUMN job_description_hash TEXT NOT NULL DEFAULT ''")
        added_hash = True
    conn.commit()

    if added_hash:
        rows = conn.execute("SELECT id, job_description FROM analyses ORDER BY id ASC").fetchall()
        version_counts = {}
        for row in rows:
            jd_hash = _hash_jd(row["job_description"])
            version_counts[jd_hash] = version_counts.get(jd_hash, 0) + 1
            conn.execute(
                "UPDATE analyses SET job_description_hash = ?, version = ? WHERE id = ?",
                (jd_hash, version_counts[jd_hash], row["id"]),
            )
        conn.commit()


def init_db():
    """Create the database file/table if needed, and migrate an older schema."""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with get_connection() as conn:
        conn.execute(SCHEMA)
        conn.commit()
        _migrate_schema(conn)


def save_analysis(
    *,
    resume_filename,
    job_description,
    resume_text,
    results,
    resume_skills,
    jd_skills,
):
    """
    Persist one analysis run. If a prior analysis exists for the same
    (normalized) job description, this becomes the next version number
    for that job. Returns the new row's id.
    """
    jd_hash = _hash_jd(job_description)
    with get_connection() as conn:
        existing = conn.execute(
            "SELECT COUNT(*) AS cnt FROM analyses WHERE job_description_hash = ?", (jd_hash,)
        ).fetchone()
        version = existing["cnt"] + 1

        cursor = conn.execute(
            """
            INSERT INTO analyses (
                created_at, resume_filename, job_description, resume_text,
                overall_score, skills_score, experience_score, keyword_score,
                education_score, missing_items, resume_skills, jd_skills,
                job_description_hash, version
            ) VALUES (datetime('now'), ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                resume_filename,
                job_description,
                resume_text,
                results["overall_score"],
                results["skills_score"],
                results["experience_score"],
                results["keyword_score"],
                results["education_score"],
                json.dumps(results["missing_items"]),
                json.dumps(resume_skills),
                json.dumps(jd_skills),
                jd_hash,
                version,
            ),
        )
        conn.commit()
        return cursor.lastrowid


def list_analyses():
    """Return summary rows for the history table, most recent first."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, created_at, resume_filename, overall_score, skills_score,
                   experience_score, keyword_score, education_score,
                   job_description_hash, version
            FROM analyses
            ORDER BY id DESC
            """
        ).fetchall()
        return [dict(row) for row in rows]


def get_analysis(analysis_id):
    """Return one full analysis record, or None if it doesn't exist."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM analyses WHERE id = ?", (analysis_id,)
        ).fetchone()
        if row is None:
            return None
        record = dict(row)
        record["missing_items"] = json.loads(record["missing_items"])
        record["resume_skills"] = json.loads(record["resume_skills"])
        record["jd_skills"] = json.loads(record["jd_skills"])
        return record


def list_versions_for_hash(job_description_hash):
    """Return every analysis that shares a job description, oldest first —
    the raw data behind the history page's version comparison view."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, created_at, resume_filename, overall_score, skills_score,
                   experience_score, keyword_score, education_score, version
            FROM analyses
            WHERE job_description_hash = ?
            ORDER BY version ASC
            """,
            (job_description_hash,),
        ).fetchall()
        return [dict(row) for row in rows]
