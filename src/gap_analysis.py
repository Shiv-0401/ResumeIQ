"""
gap_analysis.py

Turns the skill/keyword gaps found by scorer.py into precise, actionable
"what to change" suggestions — pointing at the specific resume section (and,
where possible, the specific line or bullet) the user should edit, instead of
generic "add more skills" advice.

Pure rule-based NLP: no external API calls.
"""

import re

# --- Resume section parsing -------------------------------------------------

SECTION_ALIASES = {
    "skills": "skills",
    "technical skills": "skills",
    "core competencies": "skills",
    "key skills": "skills",
    "skills & tools": "skills",
    "summary": "summary",
    "professional summary": "summary",
    "objective": "summary",
    "profile": "summary",
    "career objective": "summary",
    "experience": "experience",
    "work experience": "experience",
    "professional experience": "experience",
    "employment history": "experience",
    "relevant experience": "experience",
    "projects": "projects",
    "academic projects": "projects",
    "personal projects": "projects",
    "project experience": "projects",
    "selected projects": "projects",
    "education": "education",
    "certifications": "certifications",
    "certificates": "certifications",
    "achievements": "achievements",
    "awards": "achievements",
    "publications": "achievements",
}

# A plausible section-header line: short, no trailing punctuation besides ":".
HEADER_LINE_RE = re.compile(r"^[A-Za-z][A-Za-z /&+\-]{1,40}:?$")
BULLET_RE = re.compile(r"^\s*[-•*•●■‣⁃]\s+")

STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "with",
    "using", "use", "used", "your", "you", "is", "are", "was", "were",
    "this", "that", "as", "by", "at", "from", "it", "its",
}

# Generic job-posting boilerplate that occasionally survives noun-chunk
# extraction (e.g. "5+ years", "a plus", "master's degree") but isn't an
# actionable resume edit on its own — experience/education gaps are already
# covered by their own dedicated suggestions below.
GENERIC_KEYWORD_WORDS = {
    "plus", "degree", "degrees", "year", "years", "experience",
    "candidate", "candidates", "role", "team", "company", "opportunity",
    "skill", "skills", "ability", "knowledge", "understanding", "master",
    "bachelor", "bachelors", "masters", "familiarity", "scientist",
    "engineer", "developer", "analyst", "manager", "specialist",
}


def _is_meaningful_keyword(keyword):
    kw = (keyword or "").strip().lower()
    if len(kw) < 3:
        return False
    if any(ch.isdigit() for ch in kw):
        return False
    words = kw.split()
    # Single-word noun-chunk fragments ("data", "learning", "machine") are
    # almost always too generic to act on — multi-word phrases like
    # "machine learning" survive because they name an actual competency.
    if len(words) < 2 or len(words) > 4:
        return False
    if any(w in GENERIC_KEYWORD_WORDS for w in words):
        return False
    if all(w in STOPWORDS for w in words):
        return False
    return True


def _normalize_header(line):
    cleaned = line.strip().strip(":").lower()
    return SECTION_ALIASES.get(cleaned)


def parse_resume_sections(resume_text):
    """
    Split raw resume text into named top-level sections (skills / experience
    / projects / education / summary / certifications / achievements /
    other). Within experience/projects sections, further split into
    sub-items (job or project titles + the bullet lines under them).

    Returns: {section_name: {"lines": [...], "subsections": [{"title": str, "lines": [...]}]}}
    """
    lines = [l for l in (resume_text or "").splitlines()]
    sections = {}
    current_section = "other"
    sections[current_section] = {"lines": [], "subsections": []}
    current_sub = None

    for raw_line in lines:
        line = raw_line.strip()
        if not line:
            continue

        header = None
        if HEADER_LINE_RE.match(line) and len(line.split()) <= 5:
            header = _normalize_header(line)

        if header:
            current_section = header
            sections.setdefault(current_section, {"lines": [], "subsections": []})
            current_sub = None
            continue

        section = sections[current_section]

        if current_section in ("experience", "projects"):
            is_bullet = bool(BULLET_RE.match(raw_line))
            looks_like_title = (
                not is_bullet
                and len(line) <= 90
                and not line.endswith((".", ","))
            )
            if looks_like_title:
                current_sub = {"title": line, "lines": []}
                section["subsections"].append(current_sub)
                continue
            if current_sub is not None:
                section_line = BULLET_RE.sub("", raw_line).strip()
                current_sub["lines"].append(section_line)
                continue

        section["lines"].append(BULLET_RE.sub("", raw_line).strip())

    return sections


# --- Skill category labelling (mirrors extractor.SKILLS_VOCAB groupings) ---

CATEGORY_KEYWORDS = {
    "Languages": {
        "python", "java", "javascript", "typescript", "c++", "c#", "go",
        "rust", "ruby", "php", "swift", "kotlin", "scala", "r", "sql",
        "html", "css",
    },
    "Frameworks & Libraries": {
        "flask", "django", "fastapi", "react", "angular", "vue", "node.js",
        "express", "spring", "tensorflow", "pytorch", "keras",
        "scikit-learn", "pandas", "numpy", "spacy", "nltk",
    },
    "Cloud & DevOps": {
        "aws", "azure", "gcp", "docker", "kubernetes", "ci/cd", "jenkins",
        "terraform", "linux", "git", "github", "gitlab",
    },
    "Databases": {
        "mysql", "postgresql", "mongodb", "redis", "elasticsearch", "sqlite",
    },
    "Data & ML": {
        "machine learning", "deep learning", "nlp",
        "natural language processing", "data analysis", "data science",
        "data engineering", "computer vision", "artificial intelligence",
        "statistics", "etl",
    },
}


def _category_for_skill(skill):
    for category, members in CATEGORY_KEYWORDS.items():
        if skill in members:
            return category
    return None


def _find_labelled_skill_line(skills_lines, category):
    """Look for a line like 'Languages: Python, Go, SQL' matching category."""
    if not category:
        return None
    category_words = {w.lower() for w in category.replace("&", " ").split()}
    for line in skills_lines:
        label = line.split(":", 1)[0].strip().lower()
        if not label or label == line.strip().lower():
            continue
        label_words = set(label.split())
        if label_words & category_words:
            return line.split(":", 1)[0].strip()
    return None


def _skill_target_description(sections, skill):
    skills_section = sections.get("skills")
    category = _category_for_skill(skill)

    if not skills_section or not skills_section["lines"]:
        if category:
            return (
                f'your resume has no dedicated Skills section — add one and '
                f'list "{skill}" under a "{category}" heading'
            )
        return (
            'your resume has no dedicated Skills section — add one and '
            f'list "{skill}" there'
        )

    labelled_line = _find_labelled_skill_line(skills_section["lines"], category)
    if labelled_line:
        return f'add "{skill}" to the "{labelled_line}" line in your Skills section'
    if category:
        return (
            f'add "{skill}" to your Skills section (group it under '
            f'"{category}" if you use category labels)'
        )
    return f'add "{skill}" to your Skills section'


# --- Keyword -> project/experience bullet targeting -------------------------

def _tokenize(text):
    return {
        w for w in re.findall(r"[a-zA-Z][a-zA-Z0-9+.#/\-]*", text.lower())
        if w not in STOPWORDS and len(w) > 2
    }


def _best_subsection_for_keyword(sections, keyword):
    """
    Find the project/experience subsection whose existing text is most
    topically related to the missing keyword, so the suggestion can point at
    a specific bullet/project instead of "your resume" in general.
    """
    keyword_tokens = _tokenize(keyword)
    candidates = []
    for section_name in ("projects", "experience"):
        section = sections.get(section_name)
        if not section:
            continue
        for sub in section["subsections"]:
            text = " ".join([sub["title"]] + sub["lines"])
            overlap = len(keyword_tokens & _tokenize(text))
            candidates.append((overlap, section_name, sub))

    if not candidates:
        return None, None

    candidates.sort(key=lambda c: c[0], reverse=True)
    best_overlap, best_section_name, best_sub = candidates[0]
    if best_overlap > 0:
        return best_section_name, best_sub
    # No topical overlap anywhere — default to the first project, then the
    # first job, since those are usually the most flexible to edit.
    for section_name in ("projects", "experience"):
        section = sections.get(section_name)
        if section and section["subsections"]:
            return section_name, section["subsections"][0]
    return None, None


def _keyword_target_description(sections, keyword):
    section_name, sub = _best_subsection_for_keyword(sections, keyword)
    if sub:
        label = "project" if section_name == "projects" else "role"
        return (
            f'add a bullet point under your "{sub["title"]}" {label} '
            f'mentioning "{keyword}"'
        )

    if sections.get("experience") and sections["experience"]["lines"]:
        return f'work "{keyword}" into a bullet point in your Experience section'
    if sections.get("summary") and sections["summary"]["lines"]:
        return f'mention "{keyword}" in your resume summary'
    return f'add "{keyword}" somewhere in your resume — ideally in a project or experience bullet point'


FRIENDLY_EDUCATION_LABELS = {
    "high school": "a high school diploma",
    "associate": "an associate degree",
    "bachelor": "a bachelor's degree",
    "bachelors": "a bachelor's degree",
    "b.sc": "a bachelor's degree",
    "bsc": "a bachelor's degree",
    "master": "a master's degree",
    "masters": "a master's degree",
    "m.sc": "a master's degree",
    "msc": "a master's degree",
    "mba": "an MBA",
    "phd": "a Ph.D.",
    "ph.d": "a Ph.D.",
    "doctorate": "a doctorate",
}


def _friendly_education_label(label):
    return FRIENDLY_EDUCATION_LABELS.get(label, "a higher degree")


# --- Public entry point ------------------------------------------------------

def generate_gap_analysis(resume_text, resume_features, jd_features, results):
    """
    Build a list of specific, actionable "what to change" suggestions.

    Each suggestion is a dict: {"text": str, "skill": str | None}. `skill`
    is set only for missing-skill suggestions, so callers can attach a
    learning-resource link (see learning_resources.get_resource) without
    this module needing to know anything about resource links itself.

    Each suggestion's text names the missing skill/keyword AND the exact
    resume section (and, when detectable, the exact line or project
    bullet) to edit.
    """
    sections = parse_resume_sections(resume_text)
    suggestions = []

    for skill in results["missing_skills"]:
        where = _skill_target_description(sections, skill)
        suggestions.append({"text": f"Add \"{skill}\" — {where}.", "skill": skill})

    skill_set = set(results["missing_skills"])
    meaningful_keywords = [
        kw for kw in results["missing_keywords"]
        if kw not in skill_set and _is_meaningful_keyword(kw)
    ]
    # Favor more specific, multi-word phrases and cap the list so the page
    # stays readable instead of listing every noun chunk from the JD.
    meaningful_keywords.sort(key=lambda kw: (-len(kw.split()), kw))
    for keyword in meaningful_keywords[:6]:
        where = _keyword_target_description(sections, keyword)
        suggestions.append({"text": f"{where.capitalize()}.", "skill": None})

    jd_years = jd_features["experience_years"]
    resume_years = resume_features["experience_years"]
    if jd_years > 0 and resume_years < jd_years:
        gap = jd_years - resume_years
        location = "your Experience section" if sections.get("experience") else "your resume"
        suggestions.append({
            "text": (
                f"The job asks for {jd_years}+ years of experience and your resume shows {resume_years} — "
                f"in {location}, quantify freelance work, internships, or side projects that account "
                f"for the remaining {gap} year(s)."
            ),
            "skill": None,
        })

    jd_rank = jd_features["education_rank"]
    resume_rank = resume_features["education_rank"]
    if jd_rank > 0 and resume_rank < jd_rank:
        jd_label = _friendly_education_label(jd_features["education_label"])
        location = "your Education section" if sections.get("education") else "your resume"
        suggestions.append({
            "text": (
                f"The job description implies {jd_label} is expected — make sure your highest "
                f"completed degree is stated clearly at the top of {location}."
            ),
            "skill": None,
        })

    if not suggestions:
        suggestions.append({
            "text": (
                "Your resume already covers the skills, keywords, experience, and education "
                "this job asks for — no significant gaps found."
            ),
            "skill": None,
        })

    return suggestions[:20]
