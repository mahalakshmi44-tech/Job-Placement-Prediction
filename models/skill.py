from datetime import datetime, timezone
from database import db


def utcnow():
    return datetime.now(timezone.utc)


class Skill(db.Model):
    __tablename__ = "skills"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    normalized_name = db.Column(db.String(100), unique=True, nullable=False, index=True)
    category = db.Column(db.String(60), nullable=False, default="Other", index=True)
    aliases_json = db.Column(db.Text, nullable=True, default="[]")
    has_question_bank = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    candidate_skills = db.relationship(
        "CandidateSkill", back_populates="skill", cascade="all, delete-orphan"
    )
    questions = db.relationship(
        "Question", back_populates="skill", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Skill {self.name} ({self.category})>"


class CandidateSkill(db.Model):
    __tablename__ = "candidate_skills"
    __table_args__ = (
        db.UniqueConstraint("user_id", "skill_id", name="uq_candidate_skill"),
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    skill_id = db.Column(
        db.Integer,
        db.ForeignKey("skills.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # source: resume | manual | both
    source = db.Column(db.String(20), nullable=False, default="manual")
    is_confirmed = db.Column(db.Boolean, default=False, nullable=False)
    is_selected_for_assessment = db.Column(db.Boolean, default=True, nullable=False)
    added_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    user = db.relationship("User", back_populates="candidate_skills")
    skill = db.relationship("Skill", back_populates="candidate_skills")

    def __repr__(self) -> str:
        return f"<CandidateSkill user={self.user_id} skill={self.skill_id} src={self.source}>"
