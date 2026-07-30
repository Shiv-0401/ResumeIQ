"""
ats.py

Simulates how an Applicant Tracking System (ATS) might score and parse a
resume — entirely separate from the resume/job-description match score.
Checks four dimensions: keyword density against the job description,
formatting red flags ATS parsers commonly choke on, whether standard
resume sections are clearly labeled, and file type compatibility.

Pure rule-based checks — no external API calls.
"""

import re

from src.gap_analysis import parse_resume_sections

# --- Formatting red flags ---------------------------------------------------

TABLE_CHAR_RE = re.compile(
    "[│┃┆┇┊┋┌┍┎┏"
    "┐┑┒┓└┕┖┗┘┙"
    "┚┛├┝┞┟┠┡┢┣"
    "┤┥┦┧┨┩┪┫┬┭"
    "┮┯┰┱┲┳┴┵┶┷"
    "┸┹┺┻┼┽┾┿╀╁"
    "╂╃╄╅╆╇╈╉╊╋]"
)
PIPE_TABLE_RE = re.compile(r"\|.*\|.*\|")
TAB_RE = re.compile(r"\t")
EMOJI_RE = re.compile(
    "[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F1E6-\U0001F1FF]"
)
FANCY_BULLET_RE = re.compile(r"[►▶➤➢◆◇➔→✓✔★☆]")

REQUIRED_SECTIONS = [
    ("experience", "Experience"),
    ("education", "Education"),
    ("skills", "Skills"),
]


def _detect_formatting_flags(resume_text):
    flags = []

    if TABLE_CHAR_RE.search(resume_text):
        flags.append("Avoid using tables in your resume — ATS parsers often scramble or drop table content.")

    if any(PIPE_TABLE_RE.search(line) for line in resume_text.splitlines()):
        flags.append("Avoid pipe-delimited (|) table layouts — many ATS systems can't reconstruct column data.")

    if TAB_RE.search(resume_text):
        flags.append("Avoid tab characters for alignment — use a simple single-column layout instead.")

    if EMOJI_RE.search(resume_text):
        flags.append("Remove emoji — ATS text parsers frequently render them as garbled characters or drop nearby text.")

    if FANCY_BULLET_RE.search(resume_text):
        flags.append("Replace decorative bullet symbols (►, ★, ✓, etc.) with a plain dash or standard bullet (•).")

    if len(resume_text.strip()) < 200:
        flags.append(
            "Very little text could be extracted from this file — it may rely heavily on images, "
            "graphics, or a multi-column layout that ATS text parsers can't read."
        )

    return flags


def _detect_section_flags(sections):
    found, missing = [], []
    for key, label in REQUIRED_SECTIONS:
        section = sections.get(key)
        has_content = bool(section and (section["lines"] or section["subsections"]))
        (found if has_content else missing).append(label)
    return found, missing


def _file_type_check(resume_filename):
    name = (resume_filename or "").lower()
    if name.endswith(".txt"):
        return 10.0, []
    if name.endswith(".pdf"):
        return 8.0, [
            "PDF resumes are generally ATS-safe, but complex layouts (columns, text boxes, images) "
            "can still confuse older ATS parsers — a simple single-column PDF is safest."
        ]
    return 0.0, ["Unrecognized file type — stick to a standard .pdf or .txt resume for maximum ATS compatibility."]


def analyze_ats(resume_text, resume_filename, resume_features, jd_features, missing_skills):
    """
    Return an ATS-compatibility score (0-100) plus specific warnings —
    entirely separate from the resume/JD match score shown elsewhere.
    """
    resume_text = resume_text or ""
    warnings = []

    # 1. Keyword density (40 pts)
    jd_skills = jd_features["skills"]
    if jd_skills:
        matched = len(jd_skills) - len(missing_skills)
        keyword_score = round((matched / len(jd_skills)) * 40, 1)
    else:
        keyword_score = 40.0

    for skill in missing_skills[:8]:
        warnings.append(f"Missing keyword: {skill}")
    if len(missing_skills) > 8:
        warnings.append(
            f'+{len(missing_skills) - 8} more missing keyword(s) — see "What To Change" below for the full list.'
        )

    # 2. Section detection (25 pts)
    sections = parse_resume_sections(resume_text)
    found_sections, missing_sections = _detect_section_flags(sections)
    section_score = round((len(found_sections) / len(REQUIRED_SECTIONS)) * 25, 1)
    for label in missing_sections:
        warnings.append(
            f'Missing a clearly labeled "{label}" section — ATS systems rely on standard '
            f"section headers to parse your resume correctly."
        )

    # 3. Formatting (25 pts)
    formatting_flags = _detect_formatting_flags(resume_text)
    formatting_score = max(0.0, 25.0 - len(formatting_flags) * 6)
    warnings.extend(formatting_flags)

    # 4. File type compatibility (10 pts)
    file_type_score, file_type_flags = _file_type_check(resume_filename)
    warnings.extend(file_type_flags)

    total = round(keyword_score + section_score + formatting_score + file_type_score, 1)
    total = max(0.0, min(100.0, total))

    if not warnings:
        warnings.append("No ATS red flags detected — this resume should parse cleanly.")

    return {
        "score": total,
        "keyword_score": keyword_score,
        "keyword_max": 40,
        "section_score": section_score,
        "section_max": 25,
        "formatting_score": formatting_score,
        "formatting_max": 25,
        "file_type_score": file_type_score,
        "file_type_max": 10,
        "found_sections": found_sections,
        "missing_sections": missing_sections,
        "warnings": warnings[:15],
    }
