"""Main Flask application factory and entrypoint.

Run locally:
    python app.py
"""

import os
from flask import Flask, flash, redirect, render_template, request, url_for
from flask_wtf.csrf import CSRFError

from config import Config
from database import csrf, db, login_manager


def create_app(config_class=Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_class)

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    # Register candidate-only blueprints (NO admin blueprint)
    from routes.auth import auth_bp
    from routes.main import main_bp
    from routes.resume import resume_bp
    from routes.skills import skills_bp
    from routes.assessment import assessment_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(resume_bp)
    app.register_blueprint(skills_bp)
    app.register_blueprint(assessment_bp)

    # Ensure schema & seed bank exist on first non-test request (required for Vercel / WSGI deploys)
    app._db_initialized = False

    @app.before_request
    def ensure_db_ready():
        if app.config.get("TESTING") or app._db_initialized:
            return
        try:
            db.create_all()
            from models import Skill
            if Skill.query.count() < 36:
                from seed_db import seed_all
                seed_all()
            app._db_initialized = True
        except Exception as exc:
            print(f"[Notice] Lazy DB init/seed skipped: {exc}")

    # Security response headers
    @app.after_request
    def apply_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    # Template helper filters
    @app.template_filter("pretty_cat")
    def pretty_cat(value: str) -> str:
        if not value:
            return ""
        return value.replace("_", " ").title()

    # Friendly error handlers
    @app.errorhandler(CSRFError)
    def handle_csrf_error(e):
        flash("Your session form token expired or was invalid. Please try submitting again.", "warning")
        return redirect(request.referrer or url_for("main.landing"))

    @app.errorhandler(403)
    def forbidden(_e):
        return render_template("errors/error.html", code=403, message="Access denied. You can only access your own candidate records."), 403

    @app.errorhandler(404)
    def not_found(_e):
        return render_template("errors/error.html", code=404, message="The page or record you requested could not be found."), 404

    @app.errorhandler(413)
    def file_too_large(_e):
        flash("Uploaded file exceeds the maximum allowed size of 5 MB.", "danger")
        return redirect(url_for("resume.upload"))

    @app.errorhandler(500)
    def internal_error(_e):
        db.session.rollback()
        return render_template("errors/error.html", code=500, message="An unexpected server error occurred. Please try again."), 500

    return app


app = create_app()


if __name__ == "__main__":
    with app.app_context():
        db.create_all()
        try:
            from seed_db import seed_all
            seed_all()
        except Exception as exc:
            print(f"[Notice] Automatic seed skipped: {exc}")
    app.run(debug=True, host="127.0.0.1", port=5000)
