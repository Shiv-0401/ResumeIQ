"""
interview_questions.py

Generates the most likely interview questions for a given job description
+ resume pairing using template logic: which JD skill categories the
candidate's resume overlaps with, plus any specific tools/techniques
mentioned verbatim in the resume, are used to fill in question templates.
Suggested talking points are pulled directly from matching resume bullets.
No external API calls.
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


def _find_notable_tool(resume_text_lower, category):
    for tool in NOTABLE_TOOLS.get(category, []):
        pattern = r"(?<![a-zA-Z0-9])" + re.escape(tool) + r"(?![a-zA-Z0-9])"
        if re.search(pattern, resume_text_lower):
            return tool
    return None


def _find_talking_point(sections, keywords):
    """Return the first resume bullet mentioning any of `keywords`,
    formatted for display, or None."""
    for section_name in ("experience", "projects"):
        section = sections.get(section_name)
        if not section:
            continue
        for sub in section["subsections"]:
            for line in sub["lines"]:
                lowered = line.lower()
                if any(kw in lowered for kw in keywords):
                    return f'From "{sub["title"]}": {line}'
    return None


def _matched_categories(matched_skills):
    matched_set = set(matched_skills)
    return [name for name, skills in CATEGORY_SKILLS.items() if matched_set & skills]


def generate_interview_questions(resume_text, job_description, resume_features, jd_features, top_n=5):
    """Return up to `top_n` {'question', 'talking_points': [...]} dicts."""
    matched_skills = sorted(set(resume_features["skills"]) & set(jd_features["skills"]))
    sections = parse_resume_sections(resume_text)
    resume_text_lower = (resume_text or "").lower()
    categories = _matched_categories(matched_skills)

    questions = []

    def add(question, talking_points):
        talking_points = [tp for tp in talking_points if tp]
        if not talking_points:
            talking_points = [
                "Structure your answer around a specific project: the problem, your approach, "
                "and the measurable result."
            ]
        questions.append({"question": question, "talking_points": talking_points})

    if "machine learning" in categories:
        tool = _find_notable_tool(resume_text_lower, "machine learning")
        tool_clause = f", including your use of {tool.title()}" if tool else ""
        keywords = CATEGORY_SKILLS["machine learning"] | ({tool} if tool else set())
        add(
            f"Can you walk me through a machine learning project you built end to end{tool_clause}?",
            [
                _find_talking_point(sections, keywords),
                "Cover your problem framing, data prep, modeling choices, evaluation metrics, "
                "and the impact of the result.",
            ],
        )

    if "cloud" in categories:
        cloud_skills = sorted(s for s in matched_skills if s in CATEGORY_SKILLS["cloud"])
        skill_phrase = " and ".join(cloud_skills[:2]) if cloud_skills else "cloud infrastructure"
        add(
            f"Tell me about a time you deployed or scaled an application using {skill_phrase}.",
            [
                _find_talking_point(sections, CATEGORY_SKILLS["cloud"]),
                "Describe the architecture, why you chose that service, and how you monitored or scaled it.",
            ],
        )

    if "database" in categories:
        add(
            "Walk me through a complex SQL query or database performance problem you've solved.",
            [
                _find_talking_point(sections, CATEGORY_SKILLS["database"]),
                "Mention the schema, the bottleneck you found, and how you measured the improvement.",
            ],
        )

    if "web" in categories:
        add(
            "Describe a full-stack feature you built — what was your role across the frontend and backend?",
            [
                _find_talking_point(sections, CATEGORY_SKILLS["web"]),
                "Cover the tech stack, a tricky integration point, and how you tested it.",
            ],
        )

    if "leadership" in categories:
        add(
            "Tell me about a time you led or collaborated closely with a cross-functional team to deliver a project.",
            [
                _find_talking_point(sections, CATEGORY_SKILLS["leadership"]),
                "Use a specific example: your role, the obstacle, and the outcome.",
            ],
        )

    # Generic fallbacks, always available to pad out to top_n.
    role = extract_role_title(job_description)
    company = extract_company_name(job_description)
    resume_years = resume_features.get("experience_years", 0)

    generic_pool = []
    if role or company:
        target = role or "this role"
        at_company = f" at {company}" if company else ""
        generic_pool.append((
            f"Why are you interested in the {target} position{at_company}, and what excites you about it?",
            ["Connect 1-2 of your strongest matched skills directly to what the role needs."],
        ))
    if resume_years:
        generic_pool.append((
            f"You have about {resume_years} year(s) of experience — how has your role evolved, "
            f"and what's been your biggest technical challenge?",
            ["Pick a challenge tied to a skill this job description emphasizes."],
        ))
    generic_pool.append((
        "What's a technical decision you made that you'd approach differently today, and why?",
        ["Show self-awareness: the original reasoning, what changed, and the lesson."],
    ))
    generic_pool.append((
        "Describe a time you had to learn a new technology quickly to complete a project.",
        ["Reference a specific skill or tool from your resume that you picked up on the job."],
    ))
    generic_pool.append((
        "How do you stay current with new developments in your field?",
        ["Mention specific resources, communities, or projects — generic answers stand out for the wrong reason."],
    ))

    for question, talking_points in generic_pool:
        if len(questions) >= top_n:
            break
        add(question, talking_points)

    return questions[:top_n]
