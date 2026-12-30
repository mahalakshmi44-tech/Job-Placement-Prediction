from datetime import datetime, timezone
from database import db


def utcnow():
    return datetime.now(timezone.utc)


class Assessment(db.Model):
    __tablename__ = "assessments"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # technical | aptitude | communication
    assessment_type = db.Column(db.String(30), nullable=False, index=True)
    # Optional skill link for technical assessments
    skill_id = db.Column(
        db.Integer, db.ForeignKey("skills.id", ondelete="SET NULL"), nullable=True
    )
    skill_name = db.Column(db.String(100), nullable=True)
    # in_progress | completed
    status = db.Column(db.String(30), nullable=False, default="in_progress", index=True)
    total_questions = db.Column(db.Integer, nullable=False, default=0)
    correct_answers = db.Column(db.Integer, nullable=False, default=0)
    score_percentage = db.Column(db.Float, nullable=True)
    # Optional metadata (e.g., category breakdown or optional voice feedback JSON)
    metadata_json = db.Column(db.Text, nullable=True, default="{}")
    started_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    completed_at = db.Column(db.DateTime, nullable=True)

    user = db.relationship("User", back_populates="assessments")
    skill = db.relationship("Skill")
    items = db.relationship(
        "AssessmentQuestion",
        back_populates="assessment",
        cascade="all, delete-orphan",
        order_by="AssessmentQuestion.display_order",
    )
    answers = db.relationship(
        "CandidateAnswer", back_populates="assessment", cascade="all, delete-orphan"
    )
    scores = db.relationship(
        "AssessmentScore", back_populates="assessment", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Assessment {self.id} type={self.assessment_type} user={self.user_id} status={self.status}>"


class AssessmentQuestion(db.Model):
    __tablename__ = "assessment_questions"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    assessment_id = db.Column(
        db.Integer,
        db.ForeignKey("assessments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # technical | aptitude | communication
    question_source = db.Column(db.String(30), nullable=False)
    question_ref_id = db.Column(db.Integer, nullable=False)
    category_or_skill = db.Column(db.String(100), nullable=False)
    display_order = db.Column(db.Integer, nullable=False, default=1)

    assessment = db.relationship("Assessment", back_populates="items")


class CandidateAnswer(db.Model):
    __tablename__ = "candidate_answers"
    __table_args__ = (
        db.UniqueConstraint(
            "assessment_id",
            "assessment_question_id",
            name="uq_assessment_question_answer",
        ),
    )

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    assessment_id = db.Column(
        db.Integer,
        db.ForeignKey("assessments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    assessment_question_id = db.Column(
        db.Integer,
        db.ForeignKey("assessment_questions.id", ondelete="CASCADE"),
        nullable=False,
    )
    selected_option = db.Column(db.String(1), nullable=True)
    is_correct = db.Column(db.Boolean, nullable=False, default=False)
    answered_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    assessment = db.relationship("Assessment", back_populates="answers")
    assessment_question = db.relationship("AssessmentQuestion")


class AssessmentScore(db.Model):
    __tablename__ = "assessment_scores"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    assessment_id = db.Column(
        db.Integer,
        db.ForeignKey("assessments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # technical | aptitude | communication
    assessment_type = db.Column(db.String(30), nullable=False, index=True)
    skill_or_category = db.Column(db.String(100), nullable=False, index=True)
    total_questions = db.Column(db.Integer, nullable=False, default=0)
    correct_answers = db.Column(db.Integer, nullable=False, default=0)
    score_percentage = db.Column(db.Float, nullable=False, default=0.0)
    completion_status = db.Column(db.String(30), nullable=False, default="completed")
    assessed_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    user = db.relationship("User", back_populates="assessment_scores")
    assessment = db.relationship("Assessment", back_populates="scores")
