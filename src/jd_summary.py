"""
jd_summary.py

Pulls the most critical requirements out of a job description using
rule-based NLP: signal phrases ("required", "must have", "experience
with", ...), recognized skill mentions, and years-of-experience/education
cues are used to rank candidate lines/sentences. No external API calls.
"""

import re

from src.extractor import EDUCATION_LEVELS, EXPERIENCE_PATTERN, SKILLS_VOCAB, nlp

SIGNAL_PHRASES = [
    "required", "must have", "must", "minimum", "at least",
    "experience with", "experience in", "proficiency in", "proficient in",
    "strong understanding", "strong knowledge", "responsible for",
    "expertise in", "hands-on experience", "demonstrated experience",
    "working knowledge", "solid understanding", "in-depth knowledge",
]

_BULLET_PREFIX_RE = re.compile(r"^[\-*•●■‣⁃\d]+[.)]?\s*")


def _candidate_lines(jd_text):
    """
    Split JD text into candidate requirement-sized chunks: short lines are
    used as-is, long paragraph-like lines are split into sentences.
    """
    candidates = []
    for raw_line in (jd_text or "").splitlines():
        line = _BULLET_PREFIX_RE.sub("", raw_line.strip()).strip()
        if not line:
            continue
        if len(line.split()) > 40:
            doc = nlp(line)
            for sent in doc.sents:
                text = sent.text.strip()
                if text:
                    candidates.append(text)
        else:
            candidates.append(line)
    return candidates


def _score_line(text_lower, word_count):
    score = 0.0

    for phrase in SIGNAL_PHRASES:
        if phrase in text_lower:
            score += 2

    skill_hits = 0
    for skill in SKILLS_VOCAB:
        pattern = r"(?<![a-zA-Z0-9])" + re.escape(skill) + r"(?![a-zA-Z0-9])"
        if re.search(pattern, text_lower):
            skill_hits += 1
    score += min(skill_hits, 3) * 3

    if EXPERIENCE_PATTERN.search(text_lower):
        score += 3

    if any(edu in text_lower for edu in EDUCATION_LEVELS):
        score += 2

    if word_count < 4 or word_count > 45:
        score -= 5

    return score


def extract_key_requirements(jd_text, top_n=5):
    """
    Return up to `top_n` of the most critical-sounding requirement lines
    from the job description, ranked by a rule-based score.
    """
    seen = set()
    scored = []

    for text in _candidate_lines(jd_text):
        normalized = re.sub(r"\s+", " ", text).strip().rstrip(".,;:")
        key = normalized.lower()
        if not normalized or len(normalized) < 8 or key in seen:
            continue
        seen.add(key)
        word_count = len(normalized.split())
        score = _score_line(key, word_count)
        scored.append((score, normalized))

    scored.sort(key=lambda item: item[0], reverse=True)

    top = [text for score, text in scored if score > 0][:top_n]
    if len(top) < top_n:
        backfill = [text for _, text in scored if text not in top]
        top.extend(backfill[: top_n - len(top)])

    return [t if t.endswith((".", "!", "?")) else t + "." for t in top]
