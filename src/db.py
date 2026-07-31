"""
db.py

SQLite persistence for ResumeIQ analysis history. Every /analyze run is
saved here so it can be listed on /history and revisited later — the gap
analysis, ATS score, and every other results-page feature all read the
same stored resume/job text back out instead of re-extracting it.

Resume version tracking: analyses for the same (normalized) company +
job title are grouped by `role_key` and numbered by `version`, so
uploading a revised resume against the same role automatically becomes
"version 2", "version 3", etc. for that company/title pairing.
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
    company TEXT NOT NULL DEFAULT '',
    job_title TEXT NOT NULL DEFAULT '',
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
    role_key TEXT NOT NULL DEFAULT '',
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


def _hash_role(company, job_title):
    normalized = f"{(company or '').strip().lower()}||{(job_title or '').strip().lower()}"
    normalized = " ".join(normalized.split())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _migrate_schema(conn):
    """
    Add version-tracking columns to a pre-existing database, and backfill
    them for any rows created before those columns existed. No-op on a
    fresh database (SCHEMA already has everything).
    """
    cols = {row["name"] for row in conn.execute("PRAGMA table_info(analyses)").fetchall()}
    added_hash = "job_description_hash" not in cols
    added_role_fields = "company" not in cols or "job_title" not in cols or "role_key" not in cols

    if "version" not in cols:
        conn.execute("ALTER TABLE analyses ADD COLUMN version INTEGER NOT NULL DEFAULT 1")
    if added_hash:
        conn.execute("ALTER TABLE analyses ADD COLUMN job_description_hash TEXT NOT NULL DEFAULT ''")
    if "company" not in cols:
        conn.execute("ALTER TABLE analyses ADD COLUMN company TEXT NOT NULL DEFAULT ''")
    if "job_title" not in cols:
        conn.execute("ALTER TABLE analyses ADD COLUMN job_title TEXT NOT NULL DEFAULT ''")
    if "role_key" not in cols:
        conn.execute("ALTER TABLE analyses ADD COLUMN role_key TEXT NOT NULL DEFAULT ''")
    conn.commit()

    if added_hash:
        rows = conn.execute("SELECT id, job_description FROM analyses ORDER BY id ASC").fetchall()
        for row in rows:
            conn.execute(
                "UPDATE analyses SET job_description_hash = ? WHERE id = ?",
                (_hash_jd(row["job_description"]), row["id"]),
            )
        conn.commit()

    if added_role_fields:
        # Older rows never collected company/job title as separate fields —
        # best-effort backfill by parsing them out of the stored job
        # description text, then re-derive version numbers grouped by the
        # resulting (company, job_title) pairing.
        from src.jd_parser import extract_company_name, extract_role_title

        rows = conn.execute("SELECT id, job_description FROM analyses ORDER BY id ASC").fetchall()
        version_counts = {}
        for row in rows:
            company = extract_company_name(row["job_description"]) or "Unknown Company"
            job_title = extract_role_title(row["job_description"]) or "Unknown Role"
            role_key = _hash_role(company, job_title)
            version_counts[role_key] = version_counts.get(role_key, 0) + 1
            conn.execute(
                "UPDATE analyses SET company = ?, job_title = ?, role_key = ?, version = ? WHERE id = ?",
                (company, job_title, role_key, version_counts[role_key], row["id"]),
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
    company,
    job_title,
    job_description,
    resume_text,
    results,
    resume_skills,
    jd_skills,
):
    """
    Persist one analysis run. If a prior analysis exists for the same
    (normalized) company + job title, this becomes the next version
    number for that role. Returns the new row's id.
    """
    jd_hash = _hash_jd(job_description)
    role_key = _hash_role(company, job_title)
    with get_connection() as conn:
        existing = conn.execute(
            "SELECT COUNT(*) AS cnt FROM analyses WHERE role_key = ?", (role_key,)
        ).fetchone()
        version = existing["cnt"] + 1

        cursor = conn.execute(
            """
            INSERT INTO analyses (
                created_at, resume_filename, company, job_title, job_description,
                resume_text, overall_score, skills_score, experience_score,
                keyword_score, education_score, missing_items, resume_skills,
                jd_skills, job_description_hash, role_key, version
            ) VALUES (datetime('now'), ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                resume_filename,
                company,
                job_title,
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
                role_key,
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
            SELECT id, created_at, resume_filename, company, job_title,
                   overall_score, skills_score, experience_score, keyword_score,
                   education_score, role_key, version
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


def _renumber_versions_for_role(conn, role_key):
    """Reassign 1..N version numbers for every analysis sharing `role_key`,
    oldest first. Called after an edit moves a row in or out of a role
    group so version numbers stay contiguous and collision-free."""
    rows = conn.execute(
        "SELECT id FROM analyses WHERE role_key = ? ORDER BY id ASC", (role_key,)
    ).fetchall()
    for position, row in enumerate(rows, start=1):
        conn.execute("UPDATE analyses SET version = ? WHERE id = ?", (position, row["id"]))


def update_role_field(analysis_id, field, value):
    """
    Update a single role field ("company" or "job_title") on an existing
    analysis — used by the history page's inline editing. Recomputes
    role_key from the new (company, job_title) pairing and renumbers
    versions for both the old and new role groups so history stays
    consistent. Returns the updated {company, job_title, role_key}, or
    None if the analysis doesn't exist.
    """
    if field not in ("company", "job_title"):
        raise ValueError(f"Unsupported field: {field}")

    with get_connection() as conn:
        row = conn.execute(
            "SELECT company, job_title, role_key FROM analyses WHERE id = ?", (analysis_id,)
        ).fetchone()
        if row is None:
            return None

        old_role_key = row["role_key"]
        company = value if field == "company" else row["company"]
        job_title = value if field == "job_title" else row["job_title"]
        new_role_key = _hash_role(company, job_title)

        conn.execute(
            "UPDATE analyses SET company = ?, job_title = ?, role_key = ? WHERE id = ?",
            (company, job_title, new_role_key, analysis_id),
        )

        _renumber_versions_for_role(conn, new_role_key)
        if old_role_key != new_role_key:
            _renumber_versions_for_role(conn, old_role_key)

        conn.commit()
        return {"company": company, "job_title": job_title, "role_key": new_role_key}


def list_versions_for_role(role_key):
    """Return every analysis for the same company + job title, oldest
    first — the raw data behind the history page's version comparison."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, created_at, resume_filename, overall_score, skills_score,
                   experience_score, keyword_score, education_score, version
            FROM analyses
            WHERE role_key = ?
            ORDER BY version ASC
            """,
            (role_key,),
        ).fetchall()
        return [dict(row) for row in rows]
