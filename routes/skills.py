"""Dynamic skill confirmation, selection, search API, and optional LLM question generation."""

from flask import Blueprint, abort, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from database import db
from models import CandidateSkill, Skill
from services.llm_service import generate_questions_for_skill, is_llm_configured
from services.skill_service import (
    add_skill_to_candidate,
    get_candidate_skills_detailed,
    search_skills,
)

skills_bp = Blueprint("skills", __name__)


@skills_bp.route("/skills/confirm", methods=["GET", "POST"])
@login_required
def confirm():
    if request.method == "POST":
        action = request.form.get("action", "confirm_all")
        if action == "confirm_all":
            CandidateSkill.query.filter_by(user_id=current_user.id).update(
                {"is_confirmed": True}
            )
            db.session.commit()
            flash("All extracted skills confirmed. You can now add or adjust skills.", "success")
            return redirect(url_for("skills.select"))

        if action == "confirm_selected":
            ids = request.form.getlist("confirmed_ids")
            try:
                id_set = {int(i) for i in ids}
            except ValueError:
                id_set = set()
            all_rows = CandidateSkill.query.filter_by(user_id=current_user.id).all()
            for row in all_rows:
                row.is_confirmed = row.id in id_set
            db.session.commit()
            flash("Skill confirmations updated.", "success")
            return redirect(url_for("skills.select"))

    skills = get_candidate_skills_detailed(current_user.id)
    resume_skills = [s for s in skills if s["source"] in ("resume", "both")]
    manual_skills = [s for s in skills if s["source"] == "manual"]
    return render_template(
        "skills/confirm.html",
        resume_skills=resume_skills,
        manual_skills=manual_skills,
        all_skills=skills,
    )


@skills_bp.route("/skills/select", methods=["GET", "POST"])
@login_required
def select():
    if request.method == "POST":
        raw_name = (request.form.get("skill_name") or "").strip()
        cs, msg, created = add_skill_to_candidate(
            user_id=current_user.id,
            raw_name=raw_name,
            source="manual",
            is_confirmed=True,
        )
        flash(msg, "success" if cs and created else ("info" if cs else "danger"))
        return redirect(url_for("skills.select"))

    candidate_skills = get_candidate_skills_detailed(current_user.id)
    suggested_catalog = search_skills("", limit=40)
    return render_template(
        "skills/select.html",
        candidate_skills=candidate_skills,
        suggested_catalog=suggested_catalog,
        llm_configured=is_llm_configured(),
    )


@skills_bp.route("/skills/remove/<int:candidate_skill_id>", methods=["POST"])
@login_required
def remove_skill_form(candidate_skill_id: int):
    row = CandidateSkill.query.filter_by(id=candidate_skill_id).first_or_404()
    if row.user_id != current_user.id:
        abort(403)
    skill_name = row.skill.name if row.skill else "Skill"
    db.session.delete(row)
    db.session.commit()
    flash(f"Removed {skill_name} from your skills list.", "info")
    next_url = request.form.get("next") or ""
    if next_url.startswith("/") and not next_url.startswith("//"):
        return redirect(next_url)
    return redirect(url_for("skills.select"))


# --- JSON API endpoints for dynamic JS skill input ---


@skills_bp.route("/api/skills/search")
@login_required
def api_search():
    q = (request.args.get("q") or "").strip()
    return jsonify({"results": search_skills(q, limit=15)})


@skills_bp.route("/api/skills/add", methods=["POST"])
@login_required
def api_add():
    payload = request.get_json(silent=True) or {}
    raw_name = (payload.get("name") or "").strip()
    cs, msg, created = add_skill_to_candidate(
        user_id=current_user.id,
        raw_name=raw_name,
        source="manual",
        is_confirmed=True,
    )
    if cs is None:
        return jsonify({"ok": False, "message": msg}), 400

    skill = cs.skill
    return jsonify(
        {
            "ok": True,
            "created": created,
            "message": msg,
            "skill": {
                "candidate_skill_id": cs.id,
                "skill_id": skill.id,
                "name": skill.name,
                "category": skill.category,
                "source": cs.source,
                "is_confirmed": cs.is_confirmed,
                "has_question_bank": bool(skill.has_question_bank),
            },
        }
    )


@skills_bp.route("/api/skills/remove/<int:candidate_skill_id>", methods=["DELETE", "POST"])
@login_required
def api_remove(candidate_skill_id: int):
    row = CandidateSkill.query.filter_by(id=candidate_skill_id).first()
    if row is None:
        return jsonify({"ok": False, "message": "Skill entry not found."}), 404
    if row.user_id != current_user.id:
        return jsonify({"ok": False, "message": "Forbidden."}), 403
    name = row.skill.name if row.skill else "Skill"
    db.session.delete(row)
    db.session.commit()
    return jsonify({"ok": True, "message": f"Removed {name}."})


@skills_bp.route("/api/skills/generate-questions/<int:skill_id>", methods=["POST"])
@login_required
def api_generate_questions(skill_id: int):
    skill = db.session.get(Skill, skill_id)
    if skill is None:
        return jsonify({"ok": False, "message": "Skill not found."}), 404
    ok, msg, added = generate_questions_for_skill(skill, count=5)
    status = 200 if ok else 400
    return jsonify({"ok": ok, "message": msg, "added_count": added}), status
