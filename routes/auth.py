"""Candidate registration, login, and logout routes with secure password hashing."""

import re
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from email_validator import EmailNotValidError, validate_email

from database import db
from models import CandidateProfile, User

auth_bp = Blueprint("auth", __name__)


def _validate_password(password: str) -> tuple[bool, str]:
    if not password or len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return False, "Password must include at least one letter and one number."
    return True, ""


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    form_data = {}
    if request.method == "POST":
        full_name = (request.form.get("full_name") or "").strip()
        email_raw = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""
        qualification = (request.form.get("qualification") or "").strip()
        department = (request.form.get("department") or "").strip()
        grad_year_raw = (request.form.get("graduation_year") or "").strip()

        form_data = {
            "full_name": full_name,
            "email": email_raw,
            "qualification": qualification,
            "department": department,
            "graduation_year": grad_year_raw,
        }

        errors = []
        if len(full_name) < 2:
            errors.append("Please enter your full name (at least 2 characters).")

        email_normalized = email_raw
        try:
            email_info = validate_email(email_raw, check_deliverability=False)
            email_normalized = email_info.normalized.lower()
        except EmailNotValidError:
            errors.append("Please enter a valid email address.")

        pw_ok, pw_err = _validate_password(password)
        if not pw_ok:
            errors.append(pw_err)
        if password != confirm_password:
            errors.append("Password and confirm password do not match.")

        if not qualification:
            errors.append("Please enter your qualification (e.g., B.Tech, B.E, BCA, MCA).")
        if not department:
            errors.append("Please enter your department (e.g., Computer Science).")

        grad_year = None
        if grad_year_raw:
            try:
                grad_year = int(grad_year_raw)
                if not (1990 <= grad_year <= 2035):
                    errors.append("Graduation year must be between 1990 and 2035.")
            except ValueError:
                errors.append("Graduation year must be a valid 4-digit year.")
        else:
            errors.append("Please enter your graduation year.")

        if not errors and User.query.filter_by(email=email_normalized).first():
            errors.append("An account with this email already exists. Please log in instead.")

        if errors:
            for err in errors:
                flash(err, "danger")
            return render_template("auth/register.html", form_data=form_data), 400

        user = User(full_name=full_name, email=email_normalized)
        user.set_password(password)
        db.session.add(user)
        db.session.flush()

        profile = CandidateProfile(
            user_id=user.id,
            qualification=qualification,
            degree=qualification,
            department=department,
            graduation_year=grad_year,
            is_self_reported=True,
        )
        db.session.add(profile)
        db.session.commit()

        login_user(user)
        flash(
            f"Welcome, {user.full_name}! Your candidate account has been created.",
            "success",
        )
        return redirect(url_for("main.dashboard"))

    return render_template("auth/register.html", form_data=form_data)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    email_val = ""
    if request.method == "POST":
        email_val = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        remember = request.form.get("remember") == "on"

        if not email_val or not password:
            flash("Please enter both your email and password.", "danger")
            return render_template("auth/login.html", email=email_val), 400

        user = User.query.filter_by(email=email_val).first()
        if user is None or not user.check_password(password):
            flash("Invalid email or password. Please try again.", "danger")
            return render_template("auth/login.html", email=email_val), 401

        login_user(user, remember=remember)
        flash(f"Welcome back, {user.full_name}!", "success")
        next_page = request.args.get("next") or ""
        # Prevent open redirects
        if next_page.startswith("/") and not next_page.startswith("//"):
            return redirect(next_page)
        return redirect(url_for("main.dashboard"))

    return render_template("auth/login.html", email=email_val)


@auth_bp.route("/logout", methods=["POST", "GET"])
@login_required
def logout():
    logout_user()
    flash("You have been logged out securely.", "info")
    return redirect(url_for("main.landing"))
