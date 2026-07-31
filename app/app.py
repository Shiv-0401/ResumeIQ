"""
app.py

Flask web interface for ResumeIQ. Lets a user paste a job description and
upload a resume (PDF or txt); the company name and job title are then
auto-detected from the job description text (see src/jd_parser.py). If
either can't be confidently detected, the results page shows a small
inline form asking only for the missing field(s) before the analysis is
saved to history. Once saved, the results page shows a match score
breakdown, an ATS compatibility score, a "What To Change" gap analysis
with learning-resource links, a keyword heatmap, likely interview
questions with suggested answers, and (optionally) an inline cover
letter — plus a searchable history grouped by company and job title so
resume versions targeting the same role can be compared side by side. A
separate /cover-letter page generates a standalone cover letter from the
same resume/JD inputs for users who only want that.
"""

import os
import sys

from flask import Flask, abort, jsonify, render_template, request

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
from src.jd_parser import extract_company_name, extract_role_title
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


def _build_results_context(
    resume_text, job_description, resume_filename, company, job_title,
    include_cover_letter=False,
):
    """
    Run the full extraction + scoring + gap-analysis + heatmap + ATS +
    requirements + interview-question pipeline for a resume/job-description
    pair, and return the dict of template variables shared by the
    /analyze and /history/<id> routes. `company`/`job_title` may be None
    here (auto-detection didn't confidently find one yet); downstream
    generators fall back to their own best-effort guess in that case.
    Optionally also generates a cover letter from the same
    already-extracted features, for the combined "analyze + cover letter"
    flow.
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
        resume_text, job_description, resume_features, jd_features,
        company=company, job_title=job_title,
    )

    context = {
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

    if include_cover_letter:
        context["cover_letter"] = generate_cover_letter(
            resume_text, job_description, resume_features, jd_features, resume_filename,
            company=company, job_title=job_title,
        )

    return context


def _save_and_render_results(resume_text, job_description, resume_filename, company, job_title, context):
    """Persist a fully-identified analysis (company + job title both
    known) and render the completed results page."""
    analysis_id = db.save_analysis(
        resume_filename=resume_filename,
        company=company,
        job_title=job_title,
        job_description=job_description,
        resume_text=resume_text,
        results=context["results"],
        resume_skills=context["resume_skills"],
        jd_skills=context["jd_skills"],
    )
    record = db.get_analysis(analysis_id)
    version_count = len(db.list_versions_for_role(record["role_key"]))

    return render_template(
        "results.html",
        analysis_id=analysis_id,
        company=company,
        job_title=job_title,
        version=record["version"],
        version_count=version_count,
        role_key=record["role_key"],
        **context,
    )


def _render_pending_results(resume_text, job_description, company, job_title, also_cover_letter, context):
    """
    Render the results page in "pending" mode: the analysis has already
    been computed and is shown in full, but company and/or job title
    couldn't be confidently auto-detected, so it isn't saved to history
    yet. The template shows an inline form for just the missing field(s);
    submitting it posts to /analyze/confirm-role to finish the save.
    """
    pending_fields = []
    if not company:
        pending_fields.append("company")
    if not job_title:
        pending_fields.append("job_title")

    return render_template(
        "results.html",
        analysis_id=None,
        company=company,
        job_title=job_title,
        pending_fields=pending_fields,
        resume_text=resume_text,
        job_description=job_description,
        also_cover_letter=also_cover_letter,
        **context,
    )


def _explain_best_version(best, others):
    """One-line explanation of why `best` beat the other versions of the
    same role, naming the sub-score that swung it."""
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
    """Group flat history rows by (company, job title) so the history page
    can show a labeled, collapsible comparison for every role, with
    resume versions for the same role side by side."""
    by_role = {}
    order = []
    for row in analyses:
        role_key = row["role_key"]
        if role_key not in by_role:
            by_role[role_key] = []
            order.append(role_key)
        by_role[role_key].append(row)

    groups = []
    for role_key in order:
        versions = sorted(by_role[role_key], key=lambda r: r["version"])
        best = max(versions, key=lambda r: r["overall_score"])
        others = [v for v in versions if v["id"] != best["id"]]
        groups.append({
            "role_key": role_key,
            "company": versions[0]["company"],
            "job_title": versions[0]["job_title"],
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
    Process the submitted job description and resume file, auto-detect
    the company name and job title from the job description text, run
    the full analysis pipeline, and either save it to history right away
    (both fields confidently detected) or show the computed results with
    an inline form asking only for whichever field is missing (saved
    once confirmed via /analyze/confirm-role).
    """
    job_description = request.form.get("job_description", "").strip()
    resume_file = request.files.get("resume")
    also_cover_letter = request.form.get("generate_cover_letter") == "on"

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

    company = extract_company_name(job_description)
    job_title = extract_role_title(job_description)

    context = _build_results_context(
        resume_text, job_description, resume_file.filename, company, job_title,
        include_cover_letter=also_cover_letter,
    )

    if company and job_title:
        return _save_and_render_results(
            resume_text, job_description, resume_file.filename, company, job_title, context
        )

    return _render_pending_results(
        resume_text, job_description, company, job_title,
        also_cover_letter, context,
    )


@app.route("/analyze/confirm-role", methods=["POST"])
def analyze_confirm_role():
    """
    Second step of the pending-confirmation flow: the user has typed in
    whichever of company/job title couldn't be auto-detected. Recomputes
    the results from the resume text/JD carried over via hidden form
    fields (no re-upload needed) and saves the analysis for the first
    time.
    """
    resume_text = request.form.get("resume_text", "")
    job_description = request.form.get("job_description", "").strip()
    resume_filename = request.form.get("resume_filename", "").strip() or "resume"
    company = request.form.get("company", "").strip()
    job_title = request.form.get("job_title", "").strip()
    also_cover_letter = request.form.get("generate_cover_letter") == "on"

    if not resume_text.strip() or not job_description:
        abort(400)

    context = _build_results_context(
        resume_text, job_description, resume_filename, company or None, job_title or None,
        include_cover_letter=also_cover_letter,
    )

    if company and job_title:
        return _save_and_render_results(
            resume_text, job_description, resume_filename, company, job_title, context
        )

    # Still missing something (e.g. left blank) — show the confirmation
    # form again rather than saving an incomplete record.
    return _render_pending_results(
        resume_text, job_description, company or None, job_title or None,
        also_cover_letter, context,
    )


@app.route("/history", methods=["GET"])
def history():
    """List every past analysis, grouped into a collapsible section per
    company + job title so resume versions for the same role can be
    compared side by side."""
    groups = _group_history(db.list_analyses())
    return render_template("history.html", groups=groups)


@app.route("/history/update/<int:analysis_id>", methods=["PATCH"])
def history_update(analysis_id):
    """
    Inline-edit endpoint for the history page: updates a single field
    (company or job_title) on one saved analysis without a page reload.
    Expects JSON body {"field": "company"|"job_title", "value": "..."}.
    """
    payload = request.get_json(silent=True) or {}
    field = payload.get("field")
    value = (payload.get("value") or "").strip()

    if field not in ("company", "job_title"):
        return jsonify({"error": "field must be 'company' or 'job_title'"}), 400
    if not value:
        return jsonify({"error": "Value cannot be empty."}), 400

    updated = db.update_role_field(analysis_id, field, value)
    if updated is None:
        return jsonify({"error": "Analysis not found."}), 404

    return jsonify({
        "success": True,
        "company": updated["company"],
        "job_title": updated["job_title"],
        "role_key": updated["role_key"],
    })


@app.route("/history/<int:analysis_id>", methods=["GET"])
def history_detail(analysis_id):
    """Re-render the results page for a past analysis from stored data."""
    record = db.get_analysis(analysis_id)
    if record is None:
        abort(404)

    context = _build_results_context(
        record["resume_text"], record["job_description"], record["resume_filename"],
        record["company"], record["job_title"],
    )
    version_count = len(db.list_versions_for_role(record["role_key"]))

    return render_template(
        "results.html",
        analysis_id=record["id"],
        created_at=record["created_at"],
        from_history=True,
        company=record["company"],
        job_title=record["job_title"],
        version=record["version"],
        version_count=version_count,
        role_key=record["role_key"],
        **context,
    )


@app.route("/cover-letter", methods=["GET", "POST"])
def cover_letter_page():
    """Generate a standalone, template-based cover letter from a resume +
    job description (no company/job title fields required here)."""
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
