"""
app.py

Flask web interface for ResumeIQ. Lets a user paste a job description and
upload a resume (PDF or txt), then shows a match score breakdown, an ATS
compatibility score, a "What To Change" gap analysis with learning-resource
links, a keyword heatmap, likely interview questions, and keeps a
searchable, version-aware history of past runs. A separate /cover-letter
page generates a tailored cover letter from the same resume/JD inputs.
"""

import os
import sys

from flask import Flask, abort, render_template, request

# Allow importing from the sibling src/ package regardless of the
# directory this app is launched from.
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.parser import parse_resume, UnsupportedFileTypeError
from src.extractor import extract_resume_features, extract_job_description_features
from src.scorer import score_match
from src.gap_analysis import generate_gap_analysis
from src.heatmap import build_keyword_heatmap
from src.ats import analyze_ats
from src.jd_summary import extract_key_requirements
from src.interview_questions import generate_interview_questions
from src.cover_letter import generate_cover_letter
from src.learning_resources import get_resource
from src import db

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB upload limit

db.init_db()

SCORE_DIMENSIONS = [
    ("skills_score", "Skills Match"),
    ("experience_score", "Experience Match"),
    ("keyword_score", "Keyword Match"),
    ("education_score", "Education Match"),
]


def _build_results_context(resume_text, job_description, resume_filename):
    """
    Run the full extraction + scoring + gap-analysis + heatmap + ATS +
    requirements + interview-question pipeline for a resume/job-description
    pair, and return the dict of template variables shared by the
    /analyze and /history/<id> routes.
    """
    resume_features = extract_resume_features(resume_text)
    jd_features = extract_job_description_features(job_description)
    results = score_match(resume_features, jd_features)

    gap_suggestions = generate_gap_analysis(
        resume_text, resume_features, jd_features, results
    )
    for suggestion in gap_suggestions:
        suggestion["resource"] = get_resource(suggestion["skill"]) if suggestion["skill"] else None

    resume_skills = sorted(resume_features["skills"])
    jd_skills = sorted(jd_features["skills"])
    matched_skills = sorted(set(resume_skills) & set(jd_skills))

    keyword_heatmap = build_keyword_heatmap(
        job_description, matched_skills, results["missing_skills"]
    )

    ats = analyze_ats(
        resume_text, resume_filename, resume_features, jd_features, results["missing_skills"]
    )
    key_requirements = extract_key_requirements(job_description)
    interview_questions = generate_interview_questions(
        resume_text, job_description, resume_features, jd_features
    )

    return {
        "results": results,
        "resume_skills": resume_skills,
        "jd_skills": jd_skills,
        "resume_filename": resume_filename,
        "gap_suggestions": gap_suggestions,
        "keyword_heatmap": keyword_heatmap,
        "matched_count": len(matched_skills),
        "missing_count": len(results["missing_skills"]),
        "ats": ats,
        "key_requirements": key_requirements,
        "interview_questions": interview_questions,
    }


def _explain_best_version(best, others):
    """One-line explanation of why `best` beat the other versions of the
    same job-description analysis, naming the sub-score that swung it."""
    if not others:
        return None
    ranked = []
    for field, label in SCORE_DIMENSIONS:
        avg_other = sum(o[field] for o in others) / len(others)
        ranked.append((best[field] - avg_other, label, best[field], avg_other))
    ranked.sort(key=lambda item: item[0], reverse=True)
    top_delta, label, best_val, avg_val = ranked[0]

    if top_delta <= 0:
        return f"Version {best['version']} has the highest overall score ({best['overall_score']}%)."
    return (
        f"Version {best['version']} performed best, primarily due to a stronger "
        f"{label} ({best_val}% vs {avg_val:.1f}% average on the other version(s))."
    )


def _group_history(analyses):
    """Group flat history rows by job_description_hash so the history page
    can show a side-by-side comparison whenever a job has multiple resume
    versions, most-recently-active job first."""
    by_hash = {}
    order = []
    for row in analyses:
        jd_hash = row["job_description_hash"]
        if jd_hash not in by_hash:
            by_hash[jd_hash] = []
            order.append(jd_hash)
        by_hash[jd_hash].append(row)

    groups = []
    for jd_hash in order:
        versions = sorted(by_hash[jd_hash], key=lambda r: r["version"])
        best = max(versions, key=lambda r: r["overall_score"])
        others = [v for v in versions if v["id"] != best["id"]]
        groups.append({
            "job_description_hash": jd_hash,
            "versions": versions,
            "is_multi": len(versions) > 1,
            "best_id": best["id"],
            "explanation": _explain_best_version(best, others) if len(versions) > 1 else None,
            "latest_created_at": max(v["created_at"] for v in versions),
        })

    groups.sort(key=lambda g: g["latest_created_at"], reverse=True)
    return groups


@app.route("/", methods=["GET"])
def index():
    """Render the upload form."""
    return render_template("index.html")


@app.route("/analyze", methods=["POST"])
def analyze():
    """
    Process the submitted job description and resume file, run the full
    analysis pipeline, save the result to history (auto-versioned against
    any prior analysis of the same job description), and render results.
    """
    job_description = request.form.get("job_description", "").strip()
    resume_file = request.files.get("resume")

    if not job_description:
        return render_template("index.html", error="Please paste a job description.")

    if not resume_file or resume_file.filename == "":
        return render_template("index.html", error="Please upload a resume file.")

    try:
        resume_text = parse_resume(resume_file)
    except UnsupportedFileTypeError as exc:
        return render_template("index.html", error=str(exc))

    if not resume_text.strip():
        return render_template(
            "index.html", error="Could not extract any text from the uploaded resume."
        )

    context = _build_results_context(resume_text, job_description, resume_file.filename)

    analysis_id = db.save_analysis(
        resume_filename=resume_file.filename,
        job_description=job_description,
        resume_text=resume_text,
        results=context["results"],
        resume_skills=context["resume_skills"],
        jd_skills=context["jd_skills"],
    )
    record = db.get_analysis(analysis_id)
    version_count = len(db.list_versions_for_hash(record["job_description_hash"]))

    return render_template(
        "results.html",
        analysis_id=analysis_id,
        version=record["version"],
        version_count=version_count,
        job_description_hash=record["job_description_hash"],
        **context,
    )


@app.route("/history", methods=["GET"])
def history():
    """List every past analysis, grouped by job description so resume
    versions targeting the same posting can be compared side by side."""
    groups = _group_history(db.list_analyses())
    return render_template("history.html", groups=groups)


@app.route("/history/<int:analysis_id>", methods=["GET"])
def history_detail(analysis_id):
    """Re-render the results page for a past analysis from stored data."""
    record = db.get_analysis(analysis_id)
    if record is None:
        abort(404)

    context = _build_results_context(
        record["resume_text"], record["job_description"], record["resume_filename"]
    )
    version_count = len(db.list_versions_for_hash(record["job_description_hash"]))

    return render_template(
        "results.html",
        analysis_id=record["id"],
        created_at=record["created_at"],
        from_history=True,
        version=record["version"],
        version_count=version_count,
        job_description_hash=record["job_description_hash"],
        **context,
    )


@app.route("/cover-letter", methods=["GET", "POST"])
def cover_letter_page():
    """Generate a template-based cover letter from a resume + job description."""
    if request.method == "GET":
        return render_template("cover_letter.html")

    job_description = request.form.get("job_description", "").strip()
    resume_file = request.files.get("resume")

    if not job_description:
        return render_template("cover_letter.html", error="Please paste a job description.")

    if not resume_file or resume_file.filename == "":
        return render_template(
            "cover_letter.html", error="Please upload a resume file.", job_description=job_description
        )

    try:
        resume_text = parse_resume(resume_file)
    except UnsupportedFileTypeError as exc:
        return render_template("cover_letter.html", error=str(exc), job_description=job_description)

    if not resume_text.strip():
        return render_template(
            "cover_letter.html",
            error="Could not extract any text from the uploaded resume.",
            job_description=job_description,
        )

    resume_features = extract_resume_features(resume_text)
    jd_features = extract_job_description_features(job_description)
    letter = generate_cover_letter(
        resume_text, job_description, resume_features, jd_features, resume_file.filename
    )

    return render_template("cover_letter.html", cover_letter=letter, job_description=job_description)


@app.errorhandler(404)
def not_found(_exc):
    return render_template("404.html"), 404


if __name__ == "__main__":
    app.run(debug=True)
