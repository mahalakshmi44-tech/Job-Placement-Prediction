from datetime import datetime, timezone
from database import db


def utcnow():
    return datetime.now(timezone.utc)


class Question(db.Model):
    __tablename__ = "questions"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    skill_id = db.Column(
        db.Integer,
        db.ForeignKey("skills.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    question_text = db.Column(db.Text, nullable=False)
    option_a = db.Column(db.String(500), nullable=False)
    option_b = db.Column(db.String(500), nullable=False)
    option_c = db.Column(db.String(500), nullable=False)
    option_d = db.Column(db.String(500), nullable=False)
    # One of: A, B, C, D
    correct_option = db.Column(db.String(1), nullable=False)
    explanation = db.Column(db.Text, nullable=False, default="")
    difficulty_level = db.Column(
        db.String(20), nullable=False, default="beginner", index=True
    )
    # seeded | llm_generated
    source = db.Column(db.String(30), nullable=False, default="seeded")
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    skill = db.relationship("Skill", back_populates="questions")

    def get_option_text(self, key: str) -> str:
        mapping = {
            "A": self.option_a,
            "B": self.option_b,
            "C": self.option_c,
            "D": self.option_d,
        }
        return mapping.get((key or "").upper(), "")

    def __repr__(self) -> str:
        return f"<Question {self.id} skill_id={self.skill_id}>"


class AptitudeQuestion(db.Model):
    __tablename__ = "aptitude_questions"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    # logical_reasoning | numerical_ability | verbal_reasoning | problem_solving
    category = db.Column(db.String(60), nullable=False, index=True)
    question_text = db.Column(db.Text, nullable=False)
    option_a = db.Column(db.String(500), nullable=False)
    option_b = db.Column(db.String(500), nullable=False)
    option_c = db.Column(db.String(500), nullable=False)
    option_d = db.Column(db.String(500), nullable=False)
    correct_option = db.Column(db.String(1), nullable=False)
    explanation = db.Column(db.Text, nullable=False, default="")
    difficulty_level = db.Column(
        db.String(20), nullable=False, default="beginner", index=True
    )
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    def get_option_text(self, key: str) -> str:
        mapping = {
            "A": self.option_a,
            "B": self.option_b,
            "C": self.option_c,
            "D": self.option_d,
        }
        return mapping.get((key or "").upper(), "")


class CommunicationQuestion(db.Model):
    __tablename__ = "communication_questions"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    # grammar | vocabulary | sentence_correction | reading_comprehension
    category = db.Column(db.String(60), nullable=False, index=True)
    passage = db.Column(db.Text, nullable=True)
    question_text = db.Column(db.Text, nullable=False)
    option_a = db.Column(db.String(500), nullable=False)
    option_b = db.Column(db.String(500), nullable=False)
    option_c = db.Column(db.String(500), nullable=False)
    option_d = db.Column(db.String(500), nullable=False)
    correct_option = db.Column(db.String(1), nullable=False)
    explanation = db.Column(db.Text, nullable=False, default="")
    difficulty_level = db.Column(
        db.String(20), nullable=False, default="beginner", index=True
    )
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    def get_option_text(self, key: str) -> str:
        mapping = {
            "A": self.option_a,
            "B": self.option_b,
            "C": self.option_c,
            "D": self.option_d,
        }
        return mapping.get((key or "").upper(), "")
