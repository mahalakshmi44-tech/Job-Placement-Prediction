from datetime import datetime, timezone
from database import db


def utcnow():
    return datetime.now(timezone.utc)


class ModelTrainingHistory(db.Model):
    __tablename__ = "model_training_history"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    model_version = db.Column(db.String(60), nullable=False, unique=True)
    algorithm = db.Column(db.String(100), nullable=False, default="Logistic Regression")
    data_source = db.Column(db.String(60), nullable=False, default="synthetic_demo")
    is_synthetic_demo = db.Column(db.Boolean, default=True, nullable=False)
    sample_count = db.Column(db.Integer, nullable=False, default=0)
    train_count = db.Column(db.Integer, nullable=False, default=0)
    test_count = db.Column(db.Integer, nullable=False, default=0)
    accuracy = db.Column(db.Float, nullable=False, default=0.0)
    precision_score = db.Column(db.Float, nullable=False, default=0.0)
    recall_score = db.Column(db.Float, nullable=False, default=0.0)
    f1_score = db.Column(db.Float, nullable=False, default=0.0)
    roc_auc = db.Column(db.Float, nullable=True)
    confusion_matrix_json = db.Column(db.Text, nullable=True, default="[]")
    feature_names_json = db.Column(db.Text, nullable=True, default="[]")
    model_artifact_path = db.Column(db.String(500), nullable=True)
    notes = db.Column(db.Text, nullable=True)
    trained_at = db.Column(db.DateTime, default=utcnow, nullable=False)


class PlacementRecord(db.Model):
    __tablename__ = "placement_records"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    # Nullable for imported historical training records not tied to a registered user
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    # prediction | historical_real | historical_synthetic_demo
    record_type = db.Column(db.String(40), nullable=False, default="prediction", index=True)
    technical_score = db.Column(db.Float, nullable=True)
    aptitude_score = db.Column(db.Float, nullable=True)
    communication_score = db.Column(db.Float, nullable=True)
    academic_percentage = db.Column(db.Float, nullable=True)
    experience_score = db.Column(db.Float, nullable=True)

    # Prediction output (for record_type == 'prediction')
    predicted_status = db.Column(db.Integer, nullable=True)  # 1 or 0
    placement_probability = db.Column(db.Float, nullable=True)  # 0..100
    model_version = db.Column(db.String(60), nullable=True)
    is_demo_model = db.Column(db.Boolean, default=True, nullable=False)

    # Ground-truth historical outcome (ONLY for historical training records, NEVER used as feature)
    actual_placement_status = db.Column(db.Integer, nullable=True)

    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    user = db.relationship("User", back_populates="placement_records")


class Recommendation(db.Model):
    __tablename__ = "recommendations"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    category = db.Column(db.String(40), nullable=False, index=True)
    topic = db.Column(db.String(100), nullable=False)
    current_score = db.Column(db.Float, nullable=True)
    # high | medium | low | info
    priority = db.Column(db.String(20), nullable=False, default="medium")
    title = db.Column(db.String(180), nullable=False)
    suggestion_text = db.Column(db.Text, nullable=False)
    action_items_json = db.Column(db.Text, nullable=True, default="[]")
    generated_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    user = db.relationship("User", back_populates="recommendations")
