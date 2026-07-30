"""
jd_parser.py

Lightweight, rule-based extraction of a company name and job title from
raw job description text — used by the cover letter generator and the
interview question predictor. Best-effort heuristics only; both functions
return None when nothing confident can be found, and callers fall back to
generic phrasing.
"""

import re

_ROLE_LABEL_RE = re.compile(r"(?:job title|position|role)\s*[:\-]\s*(.+)", re.IGNORECASE)
_ROLE_LOOKING_FOR_RE = re.compile(
    r"(?:looking for|seeking|hiring)\s+(?:an?|the)\s+"
    r"([A-Z][A-Za-z0-9/&+\-, ]{2,60}?)"
    r"(?:\s+(?:to|who|that|with|for)\b|[.,\n]|$)"
)
_COMPANY_AT_RE = re.compile(
    r"\b(?:at|join)\s+([A-Z][A-Za-z0-9&.,'\- ]{1,40}?)"
    r"(?:[,.\n]|\s+is\b|\s+are\b|\s+seeks?\b|\s+we\b|$)"
)
_COMPANY_ABOUT_RE = re.compile(r"\babout\s+([A-Z][A-Za-z0-9&.,'\- ]{1,40})\b")


def extract_role_title(jd_text):
    """Best-effort guess at the job title this JD is for, or None."""
    text = jd_text or ""

    match = _ROLE_LABEL_RE.search(text)
    if match:
        candidate = match.group(1).strip().splitlines()[0].strip(" .")
        if candidate and 1 <= len(candidate.split()) <= 8:
            return candidate

    match = _ROLE_LOOKING_FOR_RE.search(text)
    if match:
        candidate = match.group(1).strip(" .")
        if candidate and 1 <= len(candidate.split()) <= 8:
            return candidate

    first_line = next((l.strip() for l in text.splitlines() if l.strip()), "")
    words = first_line.split()
    if first_line and 1 <= len(words) <= 6 and not first_line.endswith((".", "!", "?")):
        return first_line.strip(" -:")

    return None


def extract_company_name(jd_text):
    """Best-effort guess at the hiring company's name, or None."""
    text = jd_text or ""

    match = _COMPANY_ABOUT_RE.search(text)
    if match:
        candidate = match.group(1).strip(" .")
        if candidate and 1 <= len(candidate.split()) <= 6:
            return candidate

    match = _COMPANY_AT_RE.search(text)
    if match:
        candidate = match.group(1).strip(" .")
        if candidate and 1 <= len(candidate.split()) <= 6:
            return candidate

    return None
