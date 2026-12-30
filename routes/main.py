"""Landing page, Candidate Dashboard, Profile, Prediction, and Improvement Suggestions routes."""

import json
import os
from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from database import db
from models import CandidateProfile, PlacementRecord, Recommendation, Resume
from ml.prediction import load_model_bundle, predict_placement
from services.assessment_service import get_candidate_score_summary
from services.profile_service import (
    compute_experience_score,
    compute_profile_completion,
    convert_academic_to_percentage,
    parse_json_list,
)
from services.recommendation_service import generate_and_save_recommendations
from services.skill_service import get_candidate_skills_detailed

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def landing():
    return render_template("landing.html")


@main_bp.route("/dashboard")
@login_required
def dashboard():
    profile = CandidateProfile.query.filter_by(user_id=current_user.id).first()
    latest_resume = (
        Resume.query.filter_by(user_id=current_user.id)
        .order_by(Resume.uploaded_at.desc())
        .first()
    )
    candidate_skills = get_candidate_skills_detailed(current_user.id)
    extracted_skills = [s for s in candidate_skills if s["source"] in ("resume", "both")]
    added_skills = [s for s in candidate_skills if s["source"] in ("manual", "both")]

    scores = get_candidate_score_summary(current_user.id)
    completion = compute_profile_completion(current_user.id, profile)
    latest_prediction = (
        PlacementRecord.query.filter_by(user_id=current_user.id, record_type="prediction")
        .order_by(PlacementRecord.created_at.desc())
        .first()
    )
    recommendations = (
        Recommendation.query.filter_by(user_id=current_user.id)
        .order_by(Recommendation.generated_at.desc())
        .limit(5)
        .all()
    )

    chart_data = {
        "skill_labels": list(scores["skill_scores"].keys()),
        "skill_values": [v["score"] for v in scores["skill_scores"].values()],
        "overall_labels": ["Technical Avg", "Aptitude", "Communication", "Academic %", "Experience"],
        "overall_values": [
            scores["technical_score"],
            scores["aptitude_score"],
            scores["communication_score"],
            profile.academic_percentage if profile else None,
            profile.experience_score if profile else None,
        ],
    }

    return render_template(
        "dashboard.html",
        profile=profile,
        latest_resume=latest_resume,
        extracted_skills=extracted_skills,
        added_skills=added_skills,
        all_skills=candidate_skills,
        scores=scores,
        completion=completion,
        latest_prediction=latest_prediction,
        recommendations=recommendations,
        chart_data=chart_data,
    )


@main_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    prof = CandidateProfile.query.filter_by(user_id=current_user.id).first()
    if prof is None:
        prof = CandidateProfile(user_id=current_user.id, is_self_reported=True)
        db.session.add(prof)
        db.session.commit()

    if request.method == "POST":
        action = request.form.get("action", "save_academics")

        if action == "save_academics":
            full_name = (request.form.get("full_name") or "").strip()
            degree = (request.form.get("degree") or "").strip()
            department = (request.form.get("department") or "").strip()
            college = (request.form.get("college") or "").strip()
            grad_year_raw = (request.form.get("graduation_year") or "").strip()
            score_type = (request.form.get("academic_score_type") or "percentage").strip()
            score_val_raw = (request.form.get("academic_score_value") or "").strip()

            errors = []
            if full_name and len(full_name) >= 2:
                current_user.full_name = full_name

            if grad_year_raw:
                try:
                    gy = int(grad_year_raw)
                    if 1990 <= gy <= 2035:
                        prof.graduation_year = gy
                    else:
                        errors.append("Graduation year must be between 1990 and 2035.")
                except ValueError:
                    errors.append("Graduation year must be a valid integer.")

            if score_val_raw:
                try:
                    sv = float(score_val_raw)
                    pct, conv_err = convert_academic_to_percentage(score_type, sv)
                    if conv_err:
                        errors.append(conv_err)
                    else:
                        prof.academic_score_type = score_type
                        prof.academic_score_value = sv
                        prof.academic_percentage = pct
                except ValueError:
                    errors.append("Academic score must be a valid number.")

            if errors:
                for e in errors:
                    flash(e, "danger")
            else:
                prof.degree = degree
                prof.qualification = degree or prof.qualification
                prof.department = department
                prof.college = college
                prof.is_self_reported = True
                db.session.commit()
                flash("Academic details updated (marked as self-reported).", "success")
            return redirect(url_for("main.profile"))

        if action == "add_internship":
            title = (request.form.get("intern_title") or "").strip()
            org = (request.form.get("intern_org") or "").strip()
            duration = (request.form.get("intern_duration") or "").strip()
            desc = (request.form.get("intern_description") or "").strip()
            if not title or not org:
                flash("Internship title and organization are required.", "danger")
            else:
                internships = parse_json_list(prof.internships_json)
                internships.append(
                    {
                        "title": title[:120],
                        "organization": org[:140],
                        "duration": duration[:60],
                        "description": desc[:600],
                    }
                )
                prof.internships_json = json.dumps(internships)
                prof.experience_score = compute_experience_score(
                    internships, parse_json_list(prof.projects_json)
                )
                prof.is_self_reported = True
                db.session.commit()
                flash("Internship added (self-reported).", "success")
            return redirect(url_for("main.profile"))

        if action == "delete_internship":
            try:
                idx = int(request.form.get("index", -1))
            except ValueError:
                idx = -1
            internships = parse_json_list(prof.internships_json)
            if 0 <= idx < len(internships):
                internships.pop(idx)
                prof.internships_json = json.dumps(internships)
                prof.experience_score = compute_experience_score(
                    internships, parse_json_list(prof.projects_json)
                )
                db.session.commit()
                flash("Internship removed.", "info")
            return redirect(url_for("main.profile"))

        if action == "add_project":
            title = (request.form.get("project_title") or "").strip()
            tech = (request.form.get("project_technologies") or "").strip()
            desc = (request.form.get("project_description") or "").strip()
            url_val = (request.form.get("project_url") or "").strip()
            if not title:
                flash("Project title is required.", "danger")
            elif url_val and not (url_val.startswith("http://") or url_val.startswith("https://")):
                flash("Project URL must start with http:// or https://", "danger")
            else:
                projects = parse_json_list(prof.projects_json)
                projects.append(
                    {
                        "title": title[:140],
                        "technologies": tech[:200],
                        "description": desc[:600],
                        "url": url_val[:300],
                    }
                )
                prof.projects_json = json.dumps(projects)
                prof.experience_score = compute_experience_score(
                    parse_json_list(prof.internships_json), projects
                )
                prof.is_self_reported = True
                db.session.commit()
                flash("Project added (self-reported).", "success")
            return redirect(url_for("main.profile"))

        if action == "delete_project":
            try:
                idx = int(request.form.get("index", -1))
            except ValueError:
                idx = -1
            projects = parse_json_list(prof.projects_json)
            if 0 <= idx < len(projects):
                projects.pop(idx)
                prof.projects_json = json.dumps(projects)
                prof.experience_score = compute_experience_score(
                    parse_json_list(prof.internships_json), projects
                )
                db.session.commit()
                flash("Project removed.", "info")
            return redirect(url_for("main.profile"))

    internships = parse_json_list(prof.internships_json)
    projects = parse_json_list(prof.projects_json)
    exp_score = compute_experience_score(internships, projects)
    if prof.experience_score is None and (internships or projects):
        prof.experience_score = exp_score
        db.session.commit()

    return render_template(
        "profile.html",
        profile=prof,
        internships=internships,
        projects=projects,
        computed_experience_score=exp_score,
    )


@main_bp.route("/prediction", methods=["GET", "POST"])
@login_required
def prediction():
    prof = CandidateProfile.query.filter_by(user_id=current_user.id).first()
    scores = get_candidate_score_summary(current_user.id)
    model_path = current_app.config["ML_MODEL_PATH"]
    bundle, model_err = load_model_bundle(model_path)

    internships = parse_json_list(prof.internships_json) if prof else []
    projects = parse_json_list(prof.projects_json) if prof else []
    exp_score = None
    if prof:
        if prof.experience_score is not None:
            exp_score = prof.experience_score
        elif internships or projects:
            exp_score = compute_experience_score(internships, projects)

    features = {
        "technical_score": scores["technical_score"],
        "aptitude_score": scores["aptitude_score"],
        "communication_score": scores["communication_score"],
        "academic_percentage": prof.academic_percentage if prof else None,
        "experience_score": exp_score,
    }

    prediction_result = None
    if request.method == "POST":
        prediction_result = predict_placement(model_path, features)
        if prediction_result.get("ok"):
            db.session.add(
                PlacementRecord(
                    user_id=current_user.id,
                    record_type="prediction",
                    technical_score=features["technical_score"],
                    aptitude_score=features["aptitude_score"],
                    communication_score=features["communication_score"],
                    academic_percentage=features["academic_percentage"],
                    experience_score=features["experience_score"],
                    predicted_status=prediction_result["predicted_status"],
                    placement_probability=prediction_result["placement_probability"],
                    model_version=prediction_result["model_version"],
                    is_demo_model=prediction_result["is_synthetic_demo"],
                )
            )
            db.session.commit()
            generate_and_save_recommendations(current_user.id)
            flash("Placement probability estimate generated.", "success")
        else:
            flash(prediction_result.get("error", "Unable to generate prediction."), "warning")

    history = (
        PlacementRecord.query.filter_by(user_id=current_user.id, record_type="prediction")
        .order_by(PlacementRecord.created_at.desc())
        .limit(10)
        .all()
    )

    cm_plot_exists = os.path.exists(
        os.path.join(current_app.static_folder, "images", "ml", "confusion_matrix.png")
    )
    roc_plot_exists = os.path.exists(
        os.path.join(current_app.static_folder, "images", "ml", "roc_curve.png")
    )

    return render_template(
        "prediction.html",
        features=features,
        prediction_result=prediction_result,
        bundle=bundle,
        model_err=model_err,
        history=history,
        cm_plot_exists=cm_plot_exists,
        roc_plot_exists=roc_plot_exists,
    )


@main_bp.route("/suggestions")
@login_required
def suggestions():
    recs = generate_and_save_recommendations(current_user.id)
    scores = get_candidate_score_summary(current_user.id)
    grouped = {"high": [], "medium": [], "low": [], "info": []}
    for r in recs:
        try:
            actions = json.loads(r.action_items_json or "[]")
        except (TypeError, ValueError):
            actions = []
        grouped.setdefault(r.priority, []).append(
            {
                "category": r.category,
                "topic": r.topic,
                "current_score": r.current_score,
                "priority": r.priority,
                "title": r.title,
                "suggestion_text": r.suggestion_text,
                "actions": actions,
            }
        )
    return render_template("suggestions.html", grouped=grouped, scores=scores)
