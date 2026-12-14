"""
heatmap.py

Renders the raw job description text as safe HTML with matched and missing
skill terms wrapped in <mark> tags, so the results page can show a
keyword heatmap. The look lives in app/static/css/style.css and runs
from white to red pen: unmarked text stays plain on the white resume
sheet, matched terms (jd-hit) get a yellow highlighter stroke, and missing
terms (jd-miss) get a red-pen wash with a red underline. The two marks
differ in shape as well as color, so they read apart without color.
"""

import re

from markupsafe import escape


def build_keyword_heatmap(text, matched_terms, missing_terms):
    """
    Return an HTML-safe string of `text` with every occurrence of a term in
    `matched_terms` wrapped in <mark class="jd-hit"> and every occurrence of
    a term in `missing_terms` wrapped in <mark class="jd-miss">.

    All other text is HTML-escaped. Longer terms are matched first so a
    phrase like "machine learning" isn't partially shadowed by "machine".
    """
    text = text or ""

    term_class = {}
    for term in missing_terms:
        term_class[term.lower()] = "jd-miss"
    for term in matched_terms:
        term_class[term.lower()] = "jd-hit"

    if not term_class:
        return str(escape(text))

    terms_sorted = sorted(term_class.keys(), key=len, reverse=True)
    pattern = re.compile(
        r"(?<![a-zA-Z0-9])(" + "|".join(re.escape(t) for t in terms_sorted) + r")(?![a-zA-Z0-9])",
        re.IGNORECASE,
    )

    chunks = []
    last_end = 0
    for match in pattern.finditer(text):
        chunks.append(str(escape(text[last_end:match.start()])))
        matched_text = match.group(0)
        css_class = term_class.get(matched_text.lower(), "jd-hit")
        chunks.append(f'<mark class="{css_class}">{escape(matched_text)}</mark>')
        last_end = match.end()
    chunks.append(str(escape(text[last_end:])))

    return "".join(chunks)
