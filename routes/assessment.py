"""Technical, Aptitude, Communication assessments and Results routes."""

import json
from flask import (
    Blueprint,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user, login_required

from models import Assessment, Question, Skill
from services.assessment_service import (
    APTITUDE_CATEGORIES,
    COMMUNICATION_CATEGORIES,
    analyze_spoken_transcript,
    create_aptitude_assessment,
    create_combined_technical_assessment,
    create_communication_assessment,
    create_technical_assessment,
    get_assessment_questions_for_display,
    get_candidate_score_summary,
    submit_assessment,
)
from services.llm_service import is_llm_configured
from services.recommendation_service import generate_and_save_recommendations
from services.skill_service import get_candidate_skills_detailed

assessment_bp = Blueprint("assessment", __name__)


def _extract_submitted_answers(form_data) -> dict:
    answers = {}
    for key, value in form_data.items():
        if key.startswith("answer_"):
            try:
                aq_id = int(key.split("_", 1)[1])
                answers[aq_id] = value
            except ValueError:
                continue
    return answers


# --- Technical Assessment ---


@assessment_bp.route("/assessment/technical")
@login_required
def technical_hub():
    candidate_skills = get_candidate_skills_detailed(current_user.id)
    ready_skills = [s for s in candidate_skills if s["has_question_bank"]]
    missing_skills = [s for s in candidate_skills if not s["has_question_bank"]]
    per_skill = 5
    combined_total = sum(min(per_skill, s["question_count"]) for s in ready_skills)

    summary = get_candidate_score_summary(current_user.id)
    history = (
        Assessment.query.filter_by(user_id=current_user.id, assessment_type="technical")
        .order_by(Assessment.started_at.desc())
        .all()
    )
    available_skills = Skill.query.filter_by(has_question_bank=True).order_by(Skill.name).all()
    return render_template(
        "assessment/technical_hub.html",
        candidate_skills=candidate_skills,
        ready_skills=ready_skills,
        missing_skills=missing_skills,
        per_skill=per_skill,
        combined_total=combined_total,
        available_skills=available_skills,
        skill_scores=summary["skill_scores"],
        history=history,
        llm_configured=is_llm_configured(),
    )


@assessment_bp.route("/assessment/technical/start-combined", methods=["POST"])
@login_required
def technical_start_combined():
    candidate_skills = get_candidate_skills_detailed(current_user.id)
    ready_ids = [s["skill_id"] for s in candidate_skills if s["has_question_bank"]]
    if not ready_ids:
        flash(
            "No ready technical skills found in your list yet. Add skills from Dynamic Skill Input first.",
            "warning",
        )
        return redirect(url_for("skills.select"))

    skills = Skill.query.filter(Skill.id.in_(ready_ids)).order_by(Skill.name).all()
    assessment, err = create_combined_technical_assessment(current_user.id, skills, per_skill=5)
    if err or assessment is None:
        flash(err or "Could not start combined technical assessment.", "danger")
        return redirect(url_for("assessment.technical_hub"))
    return redirect(url_for("assessment.technical_take", assessment_id=assessment.id))


@assessment_bp.route("/assessment/technical/start/<int:skill_id>", methods=["POST"])
@login_required
def technical_start(skill_id: int):
    skill = Skill.query.filter_by(id=skill_id).first_or_404()
    if Question.query.filter_by(skill_id=skill.id).count() == 0:
        flash(
            f"Questions are not yet available for '{skill.name}'. "
            "No unrelated questions will be shown. Configure LLM_API_KEY in .env to enable dynamic generation.",
            "warning",
        )
        return redirect(url_for("assessment.technical_hub"))

    assessment, err = create_technical_assessment(current_user.id, skill, num_questions=5)
    if err or assessment is None:
        flash(err or "Could not start assessment.", "danger")
        return redirect(url_for("assessment.technical_hub"))
    return redirect(url_for("assessment.technical_take", assessment_id=assessment.id))


@assessment_bp.route("/assessment/technical/<int:assessment_id>", methods=["GET", "POST"])
@login_required
def technical_take(assessment_id: int):
    assessment = Assessment.query.filter_by(id=assessment_id).first_or_404()
    if assessment.user_id != current_user.id:
        abort(403)
    if assessment.assessment_type != "technical":
        abort(404)

    if assessment.status == "completed":
        return redirect(url_for("assessment.results_detail", assessment_id=assessment.id))

    if request.method == "POST":
        answers = _extract_submitted_answers(request.form)
        submit_assessment(assessment, answers)
        generate_and_save_recommendations(current_user.id)
        flash(
            f"{assessment.skill_name} assessment submitted! Score: {assessment.score_percentage:.0f}% "
            f"({assessment.correct_answers}/{assessment.total_questions}).",
            "success",
        )
        return redirect(url_for("assessment.results_detail", assessment_id=assessment.id))

    questions = get_assessment_questions_for_display(assessment, reveal_answers=False)
    is_combined = False
    try:
        is_combined = json.loads(assessment.metadata_json or "{}").get("mode") == "combined"
    except (TypeError, ValueError):
        pass
    title_text = (
        assessment.skill_name
        if is_combined
        else f"{assessment.skill_name} Technical Assessment"
    )
    subtitle_text = (
        "All your selected skills in one assessment (5 MCQs per skill). Skill-wise and overall scores are calculated after submission."
        if is_combined
        else "Select the best answer for each question. Correct answers are revealed only after submission."
    )
    return render_template(
        "assessment/take.html",
        assessment=assessment,
        questions=questions,
        title=title_text,
        subtitle=subtitle_text,
        show_voice_panel=False,
        group_by_skill=is_combined,
    )


# --- Aptitude Assessment ---


@assessment_bp.route("/assessment/aptitude")
@login_required
def aptitude_hub():
    history = (
        Assessment.query.filter_by(user_id=current_user.id, assessment_type="aptitude")
        .order_by(Assessment.started_at.desc())
        .all()
    )
    summary = get_candidate_score_summary(current_user.id)
    return render_template(
        "assessment/aptitude_hub.html",
        categories=APTITUDE_CATEGORIES,
        history=history,
        aptitude_score=summary["aptitude_score"],
        aptitude_categories=summary["aptitude_categories"],
    )


@assessment_bp.route("/assessment/aptitude/start", methods=["POST"])
@login_required
def aptitude_start():
    selected_cat = (request.form.get("category") or "").strip() or None
    assessment, err = create_aptitude_assessment(
        current_user.id, per_category=5, selected_category=selected_cat
    )
    if err or assessment is None:
        flash(err or "Could not start aptitude assessment.", "danger")
        return redirect(url_for("assessment.aptitude_hub"))
    return redirect(url_for("assessment.aptitude_take", assessment_id=assessment.id))


@assessment_bp.route("/assessment/aptitude/<int:assessment_id>", methods=["GET", "POST"])
@login_required
def aptitude_take(assessment_id: int):
    assessment = Assessment.query.filter_by(id=assessment_id).first_or_404()
    if assessment.user_id != current_user.id:
        abort(403)
    if assessment.assessment_type != "aptitude":
        abort(404)
    if assessment.status == "completed":
        return redirect(url_for("assessment.results_detail", assessment_id=assessment.id))

    if request.method == "POST":
        answers = _extract_submitted_answers(request.form)
        submit_assessment(assessment, answers)
        generate_and_save_recommendations(current_user.id)
        flash(
            f"Aptitude assessment submitted! Score: {assessment.score_percentage:.0f}% "
            f"({assessment.correct_answers}/{assessment.total_questions}).",
            "success",
        )
        return redirect(url_for("assessment.results_detail", assessment_id=assessment.id))

    questions = get_assessment_questions_for_display(assessment, reveal_answers=False)
    return render_template(
        "assessment/take.html",
        assessment=assessment,
        questions=questions,
        title=assessment.skill_name or "Aptitude Assessment",
        subtitle="Logical reasoning, numerical ability, verbal reasoning, and problem solving.",
        show_voice_panel=False,
    )


# --- Communication Assessment ---


@assessment_bp.route("/assessment/communication")
@login_required
def communication_hub():
    history = (
        Assessment.query.filter_by(user_id=current_user.id, assessment_type="communication")
        .order_by(Assessment.started_at.desc())
        .all()
    )
    summary = get_candidate_score_summary(current_user.id)
    return render_template(
        "assessment/communication_hub.html",
        categories=COMMUNICATION_CATEGORIES,
        history=history,
        communication_score=summary["communication_score"],
        communication_categories=summary["communication_categories"],
    )


@assessment_bp.route("/assessment/communication/start", methods=["POST"])
@login_required
def communication_start():
    selected_cat = (request.form.get("category") or "").strip() or None
    assessment, err = create_communication_assessment(
        current_user.id, per_category=5, selected_category=selected_cat
    )
    if err or assessment is None:
        flash(err or "Could not start communication assessment.", "danger")
        return redirect(url_for("assessment.communication_hub"))
    return redirect(url_for("assessment.communication_take", assessment_id=assessment.id))


@assessment_bp.route("/assessment/communication/<int:assessment_id>", methods=["GET", "POST"])
@login_required
def communication_take(assessment_id: int):
    assessment = Assessment.query.filter_by(id=assessment_id).first_or_404()
    if assessment.user_id != current_user.id:
        abort(403)
    if assessment.assessment_type != "communication":
        abort(404)
    if assessment.status == "completed":
        return redirect(url_for("assessment.results_detail", assessment_id=assessment.id))

    if request.method == "POST":
        answers = _extract_submitted_answers(request.form)
        transcript = (request.form.get("voice_transcript") or "").strip()
        try:
            duration = float(request.form.get("voice_duration") or 0)
        except ValueError:
            duration = 0.0
        voice_feedback = analyze_spoken_transcript(transcript, duration) if transcript else None

        submit_assessment(assessment, answers, voice_feedback=voice_feedback)
        generate_and_save_recommendations(current_user.id)
        flash(
            f"Communication assessment submitted! Written score: {assessment.score_percentage:.0f}% "
            f"({assessment.correct_answers}/{assessment.total_questions}).",
            "success",
        )
        return redirect(url_for("assessment.results_detail", assessment_id=assessment.id))

    questions = get_assessment_questions_for_display(assessment, reveal_answers=False)
    return render_template(
        "assessment/take.html",
        assessment=assessment,
        questions=questions,
        title=assessment.skill_name or "Written Communication Assessment",
        subtitle="Grammar, vocabulary, sentence correction, and reading comprehension. Voice practice below is strictly optional.",
        show_voice_panel=True,
    )


@assessment_bp.route("/api/communication/voice-feedback", methods=["POST"])
@login_required
def api_voice_feedback():
    payload = request.get_json(silent=True) or {}
    transcript = payload.get("transcript", "")
    try:
        duration = float(payload.get("duration_seconds", 0))
    except (TypeError, ValueError):
        duration = 0.0
    return jsonify(analyze_spoken_transcript(transcript, duration))


# --- Results ---


@assessment_bp.route("/results")
@login_required
def results_list():
    summary = get_candidate_score_summary(current_user.id)
    return render_template("assessment/results_list.html", summary=summary)


@assessment_bp.route("/results/<int:assessment_id>")
@login_required
def results_detail(assessment_id: int):
    assessment = Assessment.query.filter_by(id=assessment_id).first_or_404()
    if assessment.user_id != current_user.id:
        abort(403)
    if assessment.status != "completed":
        flash("Please complete and submit this assessment first to view results.", "info")
        target = f"assessment.{assessment.assessment_type}_take"
        return redirect(url_for(target, assessment_id=assessment.id))

    questions = get_assessment_questions_for_display(assessment, reveal_answers=True)
    meta = {}
    try:
        meta = json.loads(assessment.metadata_json or "{}")
    except (TypeError, ValueError):
        meta = {}

    return render_template(
        "assessment/results_detail.html",
        assessment=assessment,
        questions=questions,
        meta=meta,
    )
