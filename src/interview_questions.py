"""
interview_questions.py

Generates the most likely interview questions for a given job description
+ resume pairing using template logic: which JD skill categories the
candidate's resume overlaps with, plus any specific tools/techniques
mentioned verbatim in the resume, are used to fill in question templates.
Each question also gets a suggested answer grounded in an actual resume
bullet (project/role title + the real accomplishment text) whenever one
can be found, so answers are specific to this resume rather than generic
boilerplate. No external API calls.
"""

import re

from src.gap_analysis import parse_resume_sections
from src.jd_parser import extract_company_name, extract_role_title

# More specific tool/technique names worth calling out by name in a
# question if they show up verbatim in the resume. These aren't in the
# core SKILLS_VOCAB, so they wouldn't otherwise surface anywhere.
NOTABLE_TOOLS = {
    "machine learning": ["xgboost", "lightgbm", "catboost", "random forest", "bert", "transformer", "opencv"],
    "cloud": ["terraform", "ansible", "cloudformation", "lambda", "ec2", "s3"],
    "web": ["graphql", "rest api", "websocket", "microservice"],
}

CATEGORY_SKILLS = {
    "machine learning": {
        "machine learning", "deep learning", "nlp", "natural language processing",
        "tensorflow", "pytorch", "keras", "scikit-learn", "computer vision",
        "artificial intelligence", "data science",
    },
    "cloud": {"aws", "azure", "gcp", "docker", "kubernetes", "terraform", "ci/cd", "jenkins"},
    "database": {"sql", "mysql", "postgresql", "mongodb", "redis", "elasticsearch", "sqlite"},
    "leadership": {"leadership", "project management", "agile", "scrum", "teamwork", "communication"},
    "web": {"react", "angular", "vue", "flask", "django", "fastapi", "node.js", "express", "spring"},
}

CATEGORY_FOLLOWUPS = {
    "machine learning": "I can walk through the full process from feature engineering and model selection to evaluation and interpretability.",
    "cloud": "I can walk through the architecture decisions, the deployment pipeline, and how I monitored the system in production.",
    "database": "I can walk through how I identified the bottleneck, the changes I made, and how I validated the improvement.",
    "web": "I can walk through the tech stack, a tricky integration point, and how I tested and shipped the feature.",
    "leadership": "I can walk through how I coordinated the team, handled disagreements, and kept the project on track.",
    "generic": "I'm happy to go deeper into the specifics if that would help.",
}


def _join_with_and(items):
    items = list(items)
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return f"{items[0]} and {items[1]}"
    return ", ".join(items[:-1]) + f", and {items[-1]}"


def _lowered_first(text):
    text = (text or "").strip().rstrip(".")
    if not text:
        return text
    return text[0].lower() + text[1:]


def _find_notable_tool(resume_text_lower, category):
    for tool in NOTABLE_TOOLS.get(category, []):
        pattern = r"(?<![a-zA-Z0-9])" + re.escape(tool) + r"(?![a-zA-Z0-9])"
        if re.search(pattern, resume_text_lower):
            return tool
    return None


def _find_highlight(sections, keywords):
    """Return the first resume bullet mentioning any of `keywords` as
    {'title', 'text', 'kind'}, or None. `kind` is 'project' or 'role',
    used to phrase the suggested answer naturally."""
    for section_name in ("experience", "projects"):
        section = sections.get(section_name)
        if not section:
            continue
        for sub in section["subsections"]:
            for line in sub["lines"]:
                if any(kw in line.lower() for kw in keywords):
                    return {
                        "title": sub["title"],
                        "text": line,
                        "kind": "project" if section_name == "projects" else "role",
                    }
    return None


def _first_title(sections):
    """The candidate's most prominent role/project title, used as a
    grounding anchor for reflective questions that have no clean skill tie-in."""
    for section_name in ("experience", "projects"):
        section = sections.get(section_name)
        if section and section["subsections"]:
            return section["subsections"][0]["title"]
    return None


def _talking_point_from_highlight(highlight):
    if not highlight:
        return None
    return f'From "{highlight["title"]}": {highlight["text"]}'


def _build_answer(category, highlight, matched_skills, resume_years):
    """
    A 2-sentence suggested answer: the first sentence is grounded in an
    actual resume bullet when one was found (quoting the real project/role
    title and accomplishment, never fabricated), the second frames the
    kind of walkthrough the candidate should be ready to give.
    """
    if highlight:
        base = f'In my "{highlight["title"]}" {highlight["kind"]}, I {_lowered_first(highlight["text"])}.'
    elif matched_skills:
        skills_phrase = _join_with_and(matched_skills[:2])
        years_clause = f" across {resume_years} year(s) of experience" if resume_years else ""
        base = f"Drawing on my experience with {skills_phrase}{years_clause}, I've applied these skills directly in my recent work."
    else:
        base = "I'd draw on my most relevant recent experience to answer this with a concrete example."

    return f"{base} {CATEGORY_FOLLOWUPS.get(category, CATEGORY_FOLLOWUPS['generic'])}"


def _matched_categories(matched_skills):
    matched_set = set(matched_skills)
    return [name for name, skills in CATEGORY_SKILLS.items() if matched_set & skills]


def generate_interview_questions(
    resume_text, job_description, resume_features, jd_features,
    company=None, job_title=None, top_n=5,
):
    """Return up to `top_n` {'question', 'talking_points': [...], 'answer'} dicts."""
    matched_skills = sorted(set(resume_features["skills"]) & set(jd_features["skills"]))
    sections = parse_resume_sections(resume_text)
    resume_text_lower = (resume_text or "").lower()
    resume_years = resume_features.get("experience_years", 0)
    categories = _matched_categories(matched_skills)

    questions = []

    def add(question, talking_points, answer):
        talking_points = [tp for tp in talking_points if tp]
        if not talking_points:
            talking_points = [
                "Structure your answer around a specific project: the problem, your approach, "
                "and the measurable result."
            ]
        questions.append({"question": question, "talking_points": talking_points, "answer": answer})

    if "machine learning" in categories:
        tool = _find_notable_tool(resume_text_lower, "machine learning")
        tool_clause = f", including your use of {tool.title()}" if tool else ""
        keywords = CATEGORY_SKILLS["machine learning"] | ({tool} if tool else set())
        highlight = _find_highlight(sections, keywords)
        add(
            f"Can you walk me through a machine learning project you built end to end{tool_clause}?",
            [
                _talking_point_from_highlight(highlight),
                "Cover your problem framing, data prep, modeling choices, evaluation metrics, "
                "and the impact of the result.",
            ],
            _build_answer("machine learning", highlight, matched_skills, resume_years),
        )

    if "cloud" in categories:
        cloud_skills = sorted(s for s in matched_skills if s in CATEGORY_SKILLS["cloud"])
        skill_phrase = " and ".join(cloud_skills[:2]) if cloud_skills else "cloud infrastructure"
        highlight = _find_highlight(sections, CATEGORY_SKILLS["cloud"])
        add(
            f"Tell me about a time you deployed or scaled an application using {skill_phrase}.",
            [
                _talking_point_from_highlight(highlight),
                "Describe the architecture, why you chose that service, and how you monitored or scaled it.",
            ],
            _build_answer("cloud", highlight, matched_skills, resume_years),
        )

    if "database" in categories:
        highlight = _find_highlight(sections, CATEGORY_SKILLS["database"])
        add(
            "Walk me through a complex SQL query or database performance problem you've solved.",
            [
                _talking_point_from_highlight(highlight),
                "Mention the schema, the bottleneck you found, and how you measured the improvement.",
            ],
            _build_answer("database", highlight, matched_skills, resume_years),
        )

    if "web" in categories:
        highlight = _find_highlight(sections, CATEGORY_SKILLS["web"])
        add(
            "Describe a full-stack feature you built — what was your role across the frontend and backend?",
            [
                _talking_point_from_highlight(highlight),
                "Cover the tech stack, a tricky integration point, and how you tested it.",
            ],
            _build_answer("web", highlight, matched_skills, resume_years),
        )

    if "leadership" in categories:
        highlight = _find_highlight(sections, CATEGORY_SKILLS["leadership"])
        add(
            "Tell me about a time you led or collaborated closely with a cross-functional team to deliver a project.",
            [
                _talking_point_from_highlight(highlight),
                "Use a specific example: your role, the obstacle, and the outcome.",
            ],
            _build_answer("leadership", highlight, matched_skills, resume_years),
        )

    # Generic fallbacks, always available to pad out to top_n. These lean on
    # explicit company/job_title when the caller has them (the main analyze
    # flow always does now); otherwise fall back to a best-effort JD guess.
    company = company or extract_company_name(job_description)
    role = job_title or extract_role_title(job_description)
    anchor_title = _first_title(sections)
    skills_phrase = _join_with_and(matched_skills[:2]) if matched_skills else None

    generic_pool = []
    if role or company:
        target = role or "this role"
        at_company = f" at {company}" if company else ""
        if skills_phrase:
            why_answer = (
                f"I'm drawn to the {target} role{at_company} because it lets me apply my "
                f"{skills_phrase} experience directly to problems I care about. "
                f"{CATEGORY_FOLLOWUPS['generic']}"
            )
        else:
            why_answer = (
                f"I'm drawn to the {target} role{at_company} because it lines up with where "
                f"I want to grow next. {CATEGORY_FOLLOWUPS['generic']}"
            )
        generic_pool.append((
            f"Why are you interested in the {target} position{at_company}, and what excites you about it?",
            ["Connect 1-2 of your strongest matched skills directly to what the role needs."],
            why_answer,
        ))

    if resume_years:
        years_answer = (
            f"Over {resume_years} year(s), I've taken on increasing ownership"
            + (f' — most recently in my "{anchor_title}" role' if anchor_title else "")
            + f", applying {skills_phrase if skills_phrase else 'skills directly relevant to this job'} "
            + "along the way. I'm happy to walk through the biggest technical challenge from that time in detail."
        )
        generic_pool.append((
            f"You have about {resume_years} year(s) of experience — how has your role evolved, "
            f"and what's been your biggest technical challenge?",
            ["Pick a challenge tied to a skill this job description emphasizes."],
            years_answer,
        ))

    generic_pool.append((
        "What's a technical decision you made that you'd approach differently today, and why?",
        ["Show self-awareness: the original reasoning, what changed, and the lesson."],
        (
            f'Pick a specific project — for example your work on "{anchor_title}"'
            if anchor_title else "Pick a specific project from your resume"
        ) + " and walk through the original approach, what you'd change now, and why.",
    ))

    generic_pool.append((
        "Describe a time you had to learn a new technology quickly to complete a project.",
        ["Reference a specific skill or tool from your resume that you picked up on the job."],
        (
            f"Reference a specific skill from your resume — such as {skills_phrase} — "
            if skills_phrase else "Reference a specific skill from your resume "
        ) + "and describe how you ramped up quickly and applied it under a deadline.",
    ))

    generic_pool.append((
        "How do you stay current with new developments in your field?",
        ["Mention specific resources, communities, or projects — generic answers stand out for the wrong reason."],
        (
            f"Tie this back to {skills_phrase} — mention the specific resources, communities, "
            if skills_phrase else "Mention the specific resources, communities, "
        ) + "or projects you actually use to stay sharp, not just a general claim that you 'keep learning.'",
    ))

    for question, talking_points, answer in generic_pool:
        if len(questions) >= top_n:
            break
        add(question, talking_points, answer)

    return questions[:top_n]
