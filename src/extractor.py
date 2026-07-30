"""
extractor.py

Uses spaCy (en_core_web_sm) to pull structured features out of raw resume
and job description text: skills, years of experience, education level,
and general keywords. These features feed into scorer.py for matching.
"""

import re
import spacy

# Load the spaCy model once at import time so it isn't reloaded per request.
nlp = spacy.load("en_core_web_sm")

# A curated skills vocabulary. In a production system this would come from
# a database or an external taxonomy (e.g. ESCO, LinkedIn Skills API), but a
# static list keeps this project self-contained and dependency-free.
SKILLS_VOCAB = [
    # Programming languages
    "python", "java", "javascript", "typescript", "c++", "c#", "go", "rust",
    "ruby", "php", "swift", "kotlin", "scala", "r", "sql", "html", "css",
    # Frameworks / libraries
    "flask", "django", "fastapi", "react", "angular", "vue", "node.js",
    "express", "spring", "tensorflow", "pytorch", "keras", "scikit-learn",
    "pandas", "numpy", "spacy", "nltk",
    # Data / ML
    "machine learning", "deep learning", "nlp", "natural language processing",
    "data analysis", "data science", "data engineering", "computer vision",
    "artificial intelligence", "statistics", "etl",
    # Cloud / DevOps
    "aws", "azure", "gcp", "docker", "kubernetes", "ci/cd", "jenkins",
    "terraform", "linux", "git", "github", "gitlab",
    # Databases
    "mysql", "postgresql", "mongodb", "redis", "elasticsearch", "sqlite",
    # Soft / general
    "project management", "agile", "scrum", "communication", "leadership",
    "problem solving", "teamwork",
]

# Education levels ranked lowest to highest for comparison purposes.
EDUCATION_LEVELS = {
    "high school": 1,
    "associate": 2,
    "bachelor": 3,
    "bachelors": 3,
    "b.sc": 3,
    "bsc": 3,
    "master": 4,
    "masters": 4,
    "m.sc": 4,
    "msc": 4,
    "mba": 4,
    "phd": 5,
    "ph.d": 5,
    "doctorate": 5,
}

# Matches phrases like "5 years of experience" or "3+ years"
EXPERIENCE_PATTERN = re.compile(
    r"(\d+)\+?\s*(?:-\s*\d+\s*)?years?\s*(?:of)?\s*(?:relevant\s*)?experience",
    re.IGNORECASE,
)


def _extract_skills(text_lower):
    """Return the set of known skills found in the given lowercased text."""
    found = set()
    for skill in SKILLS_VOCAB:
        # Word-boundary match so "r" doesn't match inside "your", etc.
        pattern = r"(?<![a-zA-Z0-9])" + re.escape(skill) + r"(?![a-zA-Z0-9])"
        if re.search(pattern, text_lower):
            found.add(skill)
    return found


def _extract_experience_years(text):
    """Return the maximum number of years of experience mentioned, or 0."""
    matches = EXPERIENCE_PATTERN.findall(text)
    years = [int(m) for m in matches]
    return max(years) if years else 0


def _extract_education(text_lower):
    """Return the highest education level found, and its numeric rank."""
    best_label, best_rank = None, 0
    for label, rank in EDUCATION_LEVELS.items():
        if label in text_lower and rank > best_rank:
            best_label, best_rank = label, rank
    return best_label, best_rank


def _extract_keywords(doc, top_n=30):
    """
    Extract salient keywords using spaCy: nouns, proper nouns, and noun
    chunks, with stopwords/punctuation removed. Frequency-ranked.
    """
    keywords = {}

    for token in doc:
        if token.is_stop or token.is_punct or token.is_space:
            continue
        if token.pos_ in ("NOUN", "PROPN") and len(token.text) > 2:
            key = token.lemma_.lower()
            keywords[key] = keywords.get(key, 0) + 1

    for chunk in doc.noun_chunks:
        key = chunk.text.lower().strip()
        if len(key) > 2 and not all(w.is_stop for w in chunk):
            keywords[key] = keywords.get(key, 0) + 1

    ranked = sorted(keywords.items(), key=lambda kv: kv[1], reverse=True)
    return [kw for kw, _ in ranked[:top_n]]


def extract_features(text):
    """
    Run the full extraction pipeline over a block of text (resume or job
    description) and return a dict of structured features.
    """
    text = text or ""
    text_lower = text.lower()
    doc = nlp(text)

    education_label, education_rank = _extract_education(text_lower)

    return {
        "skills": _extract_skills(text_lower),
        "experience_years": _extract_experience_years(text),
        "education_label": education_label,
        "education_rank": education_rank,
        "keywords": _extract_keywords(doc),
    }


def extract_resume_features(resume_text):
    """Convenience wrapper for clarity at call sites."""
    return extract_features(resume_text)


def extract_job_description_features(jd_text):
    """Convenience wrapper for clarity at call sites."""
    return extract_features(jd_text)
