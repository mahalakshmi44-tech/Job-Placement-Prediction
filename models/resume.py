from datetime import datetime, timezone
from database import db


def utcnow():
    return datetime.now(timezone.utc)


class Resume(db.Model):
    __tablename__ = "resumes"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    original_filename = db.Column(db.String(255), nullable=False)
    stored_filename = db.Column(db.String(255), unique=True, nullable=False)
    file_path = db.Column(db.String(500), nullable=False)
    file_size_bytes = db.Column(db.Integer, nullable=False)
    mime_type = db.Column(db.String(100), nullable=False, default="application/pdf")

    # Extraction status: processed | needs_ocr | empty | error
    extraction_status = db.Column(db.String(40), nullable=False, default="pending")
    extraction_message = db.Column(db.Text, nullable=True)
    page_count = db.Column(db.Integer, nullable=True, default=0)
    extracted_text = db.Column(db.Text, nullable=True)
    analysis_json = db.Column(db.Text, nullable=True, default="{}")
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    uploaded_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    user = db.relationship("User", back_populates="resumes")

    def __repr__(self) -> str:
        return f"<Resume {self.id} user={self.user_id} status={self.extraction_status}>"
