from datetime import datetime, timezone
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from database import db, login_manager


def utcnow():
    return datetime.now(timezone.utc)


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(180), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    # Relationships (candidate-only; no admin roles)
    profile = db.relationship(
        "CandidateProfile",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    resumes = db.relationship(
        "Resume", back_populates="user", cascade="all, delete-orphan"
    )
    candidate_skills = db.relationship(
        "CandidateSkill", back_populates="user", cascade="all, delete-orphan"
    )
    assessments = db.relationship(
        "Assessment", back_populates="user", cascade="all, delete-orphan"
    )
    assessment_scores = db.relationship(
        "AssessmentScore", back_populates="user", cascade="all, delete-orphan"
    )
    placement_records = db.relationship(
        "PlacementRecord", back_populates="user", cascade="all, delete-orphan"
    )
    recommendations = db.relationship(
        "Recommendation", back_populates="user", cascade="all, delete-orphan"
    )

    def set_password(self, raw_password: str) -> None:
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        return check_password_hash(self.password_hash, raw_password)

    def __repr__(self) -> str:
        return f"<User {self.id} {self.email}>"


@login_manager.user_loader
def load_user(user_id):
    try:
        return db.session.get(User, int(user_id))
    except (TypeError, ValueError):
        return None


class CandidateProfile(db.Model):
    __tablename__ = "candidate_profiles"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )

    # Academic details (self-reported)
    qualification = db.Column(db.String(100), nullable=False, default="")
    degree = db.Column(db.String(120), nullable=True)
    department = db.Column(db.String(120), nullable=False, default="")
    college = db.Column(db.String(200), nullable=True)
    graduation_year = db.Column(db.Integer, nullable=True)
    academic_score_type = db.Column(db.String(20), nullable=True, default="percentage")
    academic_score_value = db.Column(db.Float, nullable=True)
    academic_percentage = db.Column(db.Float, nullable=True)

    # Experience details (self-reported, stored as JSON arrays)
    internships_json = db.Column(db.Text, nullable=True, default="[]")
    projects_json = db.Column(db.Text, nullable=True, default="[]")
    experience_summary = db.Column(db.Text, nullable=True)
    experience_score = db.Column(db.Float, nullable=True)
    is_self_reported = db.Column(db.Boolean, default=True, nullable=False)

    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    user = db.relationship("User", back_populates="profile")

    def __repr__(self) -> str:
        return f"<CandidateProfile user_id={self.user_id}>"
