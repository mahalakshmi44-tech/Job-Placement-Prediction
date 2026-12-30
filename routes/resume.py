"""Resume upload, PyMuPDF analysis, and strict owner-only file download routes."""

import json
import os
from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)
from flask_login import current_user, login_required

from models import Resume
from services.resume_service import save_and_process_resume

resume_bp = Blueprint("resume", __name__, url_prefix="/resume")


@resume_bp.route("/upload", methods=["GET", "POST"])
@login_required
def upload():
    resumes = (
        Resume.query.filter_by(user_id=current_user.id)
        .order_by(Resume.uploaded_at.desc())
        .all()
    )

    if request.method == "POST":
        file_obj = request.files.get("resume")
        resume, ok, message = save_and_process_resume(
            user_id=current_user.id,
            file_storage=file_obj,
            upload_folder=current_app.config["UPLOAD_FOLDER"],
            max_bytes=current_app.config["MAX_CONTENT_LENGTH"],
        )
        if resume is None:
            flash(message, "danger")
            return render_template("resume/upload.html", resumes=resumes), 400

        if ok:
            flash(message, "success")
        elif resume.extraction_status == "needs_ocr":
            flash(message, "warning")
        else:
            flash(message, "danger")
        return redirect(url_for("resume.analysis", resume_id=resume.id))

    return render_template("resume/upload.html", resumes=resumes)


@resume_bp.route("/analysis")
@resume_bp.route("/analysis/<int:resume_id>")
@login_required
def analysis(resume_id=None):
    if resume_id is not None:
        resume = Resume.query.filter_by(id=resume_id).first_or_404()
        if resume.user_id != current_user.id:
            abort(403)
    else:
        resume = (
            Resume.query.filter_by(user_id=current_user.id)
            .order_by(Resume.uploaded_at.desc())
            .first()
        )

    parsed = {}
    if resume and resume.analysis_json:
        try:
            parsed = json.loads(resume.analysis_json)
        except (TypeError, ValueError):
            parsed = {}

    return render_template(
        "resume/analysis.html",
        resume=resume,
        analysis=parsed,
    )


@resume_bp.route("/file/<int:resume_id>")
@login_required
def download_file(resume_id: int):
    resume = Resume.query.filter_by(id=resume_id).first_or_404()
    if resume.user_id != current_user.id:
        abort(403)
    if not os.path.exists(resume.file_path):
        abort(404)
    return send_file(
        resume.file_path,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=resume.original_filename,
    )
