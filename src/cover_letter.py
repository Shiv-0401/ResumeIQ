"""
cover_letter.py

Generates a full, professional cover letter from a resume + job
description using template logic: extracts the company name and role
title, matches skills the JD wants against skills the resume has, and
pulls specific resume highlights (project/experience bullets) that back
up each matched skill. Pure template + NLP logic — no external API calls.
"""

import re

from src.gap_analysis import parse_resume_sections
from src.jd_parser import extract_company_name, extract_role_title

_NAME_LINE_RE = re.compile(r"^[A-Za-z][A-Za-z.'\-]*(\s+[A-Za-z][A-Za-z.'\-]*){0,3}$")


def _guess_candidate_name(resume_text):
    """The first non-empty line of a resume is very often the candidate's
    name — accept it only if it looks like one (short, no digits, no @)."""
    first_line = next((l.strip() for l in (resume_text or "").splitlines() if l.strip()), "")
    if not first_line or "@" in first_line or any(ch.isdigit() for ch in first_line):
        return None
    words = first_line.split()
    if 1 <= len(words) <= 4 and _NAME_LINE_RE.match(first_line):
        return first_line
    return None


def _join_with_and(items):
    items = list(items)
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return f"{items[0]} and {items[1]}"
    return ", ".join(items[:-1]) + f", and {items[-1]}"


def _find_highlights(sections, skills, limit=2):
    """Find up to `limit` resume bullets that mention a matched skill, each
    from a distinct project/role so the letter doesn't repeat itself."""
    used_titles = set()
    highlights = []
    for skill in skills:
        if len(highlights) >= limit:
            break
        pattern = re.compile(r"(?<![a-zA-Z0-9])" + re.escape(skill) + r"(?![a-zA-Z0-9])", re.IGNORECASE)
        for section_name in ("experience", "projects"):
            section = sections.get(section_name)
            if not section:
                continue
            found = False
            for sub in section["subsections"]:
                if sub["title"] in used_titles:
                    continue
                for line in sub["lines"]:
                    if pattern.search(line):
                        used_titles.add(sub["title"])
                        highlights.append({"skill": skill, "title": sub["title"], "text": line})
                        found = True
                        break
                if found:
                    break
            if found:
                break
    return highlights


def _highlight_sentence(highlight):
    text = highlight["text"].strip().rstrip(".")
    if not text:
        return None
    lowered = text[0].lower() + text[1:]
    return (
        f"While working on {highlight['title']}, I {lowered}, "
        f"directly applying my {highlight['skill']} experience."
    )


def generate_cover_letter(
    resume_text, job_description, resume_features, jd_features, resume_filename,
    company=None, job_title=None,
):
    """
    Build a full cover letter as plain text, ready to copy and paste.

    `company`/`job_title` are used verbatim when given (the main analyze
    flow collects them as required fields). The standalone /cover-letter
    page doesn't collect them, so it falls back to best-effort guesses
    parsed out of the job description text.
    """
    company = company or extract_company_name(job_description) or "your company"
    role = job_title or extract_role_title(job_description) or "this position"
    candidate_name = _guess_candidate_name(resume_text) or "[Your Name]"

    matched_skills = sorted(set(resume_features["skills"]) & set(jd_features["skills"]))
    missing_skills = sorted(set(jd_features["skills"]) - set(resume_features["skills"]))
    sections = parse_resume_sections(resume_text)
    highlights = _find_highlights(sections, matched_skills, limit=2)

    if matched_skills:
        opening_skills_clause = f"a background in {_join_with_and(matched_skills[:3])}"
    else:
        opening_skills_clause = "a strong background in software and problem solving"

    paragraphs = ["Dear Hiring Manager,"]

    paragraphs.append(
        f"I am writing to express my interest in the {role} position at {company}. "
        f"With {opening_skills_clause}, I am confident I can contribute effectively to your "
        f"team from day one."
    )

    highlight_sentences = [s for s in (_highlight_sentence(h) for h in highlights) if s]
    if highlight_sentences:
        paragraphs.append(" ".join(highlight_sentences))
    else:
        paragraphs.append(
            "In my previous roles, I have consistently delivered results by applying strong "
            "technical and analytical skills to solve real-world problems."
        )

    if matched_skills:
        skills_para = (
            f"My technical skill set includes {', '.join(matched_skills[:8])}, which directly "
            f"aligns with the requirements outlined in your job posting."
        )
        if missing_skills:
            skills_para += (
                f" I am also actively building expertise in {_join_with_and(missing_skills[:2])} "
                f"to further strengthen my contribution to this role."
            )
        paragraphs.append(skills_para)

    paragraphs.append(
        f"I would welcome the opportunity to discuss how my experience can support "
        f"{company}'s goals for this role. Thank you for your time and consideration."
    )

    paragraphs.append(f"Sincerely,\n{candidate_name}")

    return "\n\n".join(paragraphs)
