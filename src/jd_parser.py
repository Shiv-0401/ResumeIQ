"""
jd_parser.py

Lightweight, rule-based extraction of a company name and job title from
raw job description text — used to auto-populate those fields when a job
description is submitted for analysis, and as a fallback by the cover
letter generator and interview question predictor. Looks for explicit
labels ("Job Title:", "Position:", "Role:", "Company:", "Employer:"),
"About <Company>" / "at <Company>" phrasing, a "looking for a <Title>"
phrasing, and finally the first line of the text (often the role name).
Best-effort heuristics only; both functions return None when nothing can
be confidently extracted, and callers must handle that case explicitly.
"""

import re

_ROLE_LABEL_RE = re.compile(r"(?:job title|position|role)\s*[:\-]\s*(.+)", re.IGNORECASE)
_ROLE_LOOKING_FOR_RE = re.compile(
    r"(?:looking for|seeking|hiring)\s+(?:an?|the)\s+"
    r"([A-Z][A-Za-z0-9/&+\-, ]{2,60}?)"
    r"(?:\s+(?:to|who|that|with|for)\b|[.,\n]|$)"
)
_COMPANY_LABEL_RE = re.compile(r"(?:company|employer|organization)\s*[:\-]\s*(.+)", re.IGNORECASE)
# The keyword itself ("at"/"join"/"about") is matched case-insensitively via
# a scoped inline flag, but the captured name still has to start with a
# capital letter — that's what keeps this from matching random lowercase
# phrases like "at least five years" as a company name.
_COMPANY_AT_RE = re.compile(
    r"\b(?i:at|join)\s+([A-Z][A-Za-z0-9&.,'\- ]{1,40}?)"
    r"(?:[,.\n]|\s+is\b|\s+are\b|\s+seeks?\b|\s+we\b|$)"
)
_COMPANY_ABOUT_RE = re.compile(
    r"\b(?i:about)\s+([A-Z][A-Za-z0-9&.,'\- ]{1,40}?)"
    r"(?:[:,.\n]|\s+is\b|\s+are\b|\s+we\b|\s+which\b|$)"
)

# Labels that mean "this line is naming something other than the job
# title" — used to stop extract_role_title's first-line fallback from
# mistaking a "Company:" / "Employer:" line for the role name.
_NON_ROLE_LABEL_RE = re.compile(r"^(?:company|employer|organization)\s*[:\-]", re.IGNORECASE)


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

    # Fall back to the first substantial line, skipping past any leading
    # "Company:" / "Employer:" label line rather than mistaking it for the
    # role title. Stops at the first line that looks like real prose
    # (long or sentence-punctuated) rather than a short title line.
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if _NON_ROLE_LABEL_RE.match(line):
            continue
        words = line.split()
        if 1 <= len(words) <= 6 and not line.endswith((".", "!", "?")):
            return line.strip(" -:")
        break

    return None


def extract_company_name(jd_text):
    """Best-effort guess at the hiring company's name, or None."""
    text = jd_text or ""

    match = _COMPANY_LABEL_RE.search(text)
    if match:
        candidate = match.group(1).strip().splitlines()[0].strip(" .")
        if candidate and 1 <= len(candidate.split()) <= 6:
            return candidate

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
