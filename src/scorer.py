"""
scorer.py

Takes the structured features produced by extractor.py for a resume and a
job description, and produces match scores plus a list of gaps (missing
skills/keywords).
"""


def _skills_match_score(resume_skills, jd_skills):
    """
    Percentage of job-description skills that are present in the resume.
    If the JD lists no recognizable skills, treat it as a full match so it
    doesn't unfairly drag down the overall score.
    """
    if not jd_skills:
        return 100.0, set()

    matched = resume_skills & jd_skills
    missing = jd_skills - resume_skills
    score = (len(matched) / len(jd_skills)) * 100
    return round(score, 1), missing


def _experience_match_score(resume_years, jd_years):
    """
    Score based on how the candidate's years of experience compare to what
    the job description asks for. Meeting or exceeding the requirement is
    a full score; falling short scales down proportionally.
    """
    if jd_years <= 0:
        # JD didn't specify a requirement, so experience isn't a blocker.
        return 100.0

    if resume_years >= jd_years:
        return 100.0

    score = (resume_years / jd_years) * 100
    return round(max(score, 0.0), 1)


def _keyword_match_score(resume_keywords, jd_keywords):
    """
    Percentage of job-description keywords that also appear in the resume
    keyword list.
    """
    if not jd_keywords:
        return 100.0, []

    resume_set = set(resume_keywords)
    jd_set = set(jd_keywords)

    matched = resume_set & jd_set
    missing = jd_set - resume_set

    score = (len(matched) / len(jd_set)) * 100
    return round(score, 1), sorted(missing)


def _education_match_score(resume_rank, jd_rank):
    """
    Score based on whether the resume's education level meets the job
    description's implied requirement.
    """
    if jd_rank <= 0:
        return 100.0
    if resume_rank >= jd_rank:
        return 100.0
    # Partial credit scaled by how close the candidate is to the required level.
    return round((resume_rank / jd_rank) * 100, 1)


def score_match(resume_features, jd_features):
    """
    Combine individual category scores into an overall match score.

    Weights (sum to 1.0):
        skills:     0.40
        keywords:   0.25
        experience: 0.20
        education:  0.15
    """
    skills_score, missing_skills = _skills_match_score(
        resume_features["skills"], jd_features["skills"]
    )
    keyword_score, missing_keywords = _keyword_match_score(
        resume_features["keywords"], jd_features["keywords"]
    )
    experience_score = _experience_match_score(
        resume_features["experience_years"], jd_features["experience_years"]
    )
    education_score = _education_match_score(
        resume_features["education_rank"], jd_features["education_rank"]
    )

    weights = {
        "skills": 0.40,
        "keywords": 0.25,
        "experience": 0.20,
        "education": 0.15,
    }

    overall_score = (
        skills_score * weights["skills"]
        + keyword_score * weights["keywords"]
        + experience_score * weights["experience"]
        + education_score * weights["education"]
    )

    # Missing skills/keywords, deduplicated and capped for a readable UI list.
    missing_items = sorted(missing_skills) + [
        kw for kw in missing_keywords if kw not in missing_skills
    ]

    return {
        "overall_score": round(overall_score, 1),
        "skills_score": skills_score,
        "experience_score": experience_score,
        "keyword_score": keyword_score,
        "education_score": education_score,
        "missing_skills": sorted(missing_skills),
        "missing_keywords": missing_keywords,
        "missing_items": missing_items[:20],
    }
