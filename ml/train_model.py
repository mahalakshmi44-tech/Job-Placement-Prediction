"""Train and persist the Logistic Regression placement prediction pipeline.

Run directly:
    python -m ml.train_model
"""

import json
import os
from datetime import datetime, timezone
from typing import Dict, Optional
import joblib
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from ml.preprocessing import (
    FEATURE_COLUMNS,
    build_preprocessing_steps,
    split_features_target,
    validate_and_clean_dataset,
)
from ml.evaluate_model import evaluate_classifier, save_evaluation_plots
from ml.generate_demo_dataset import generate_synthetic_dataset

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DEFAULT_DATASET_PATH = os.path.join(BASE_DIR, "ml", "placement_dataset.csv")
DEFAULT_MODEL_PATH = os.path.join(BASE_DIR, "ml", "artifacts", "placement_model.joblib")
DEFAULT_PLOTS_DIR = os.path.join(BASE_DIR, "static", "images", "ml")


def train_and_save_model(
    dataset_path: str = DEFAULT_DATASET_PATH,
    model_path: str = DEFAULT_MODEL_PATH,
    plots_dir: str = DEFAULT_PLOTS_DIR,
    save_to_db: bool = True,
    random_state: int = 42,
) -> Dict:
    """Validate dataset, train Logistic Regression pipeline without leakage, evaluate, and save."""
    if not os.path.exists(dataset_path):
        generate_synthetic_dataset(output_path=dataset_path)

    raw_df = pd.read_csv(dataset_path)
    cleaned_df, clean_report = validate_and_clean_dataset(raw_df)

    X_train, X_test, y_train, y_test = split_features_target(
        cleaned_df, test_size=0.2, random_state=random_state
    )

    steps = build_preprocessing_steps() + [
        (
            "classifier",
            LogisticRegression(
                C=1.0,
                solver="lbfgs",
                max_iter=1000,
                random_state=random_state,
            ),
        )
    ]
    pipeline = Pipeline(steps=steps)
    pipeline.fit(X_train, y_train)

    metrics = evaluate_classifier(pipeline, X_test, y_test)
    is_demo = bool(clean_report.get("is_synthetic_demo", True))
    plots = save_evaluation_plots(pipeline, X_test, y_test, plots_dir, is_demo=is_demo)

    # Extract standardized coefficients for interpretability
    clf = pipeline.named_steps["classifier"]
    coefficients = {
        col: round(float(coef), 4)
        for col, coef in zip(FEATURE_COLUMNS, clf.coef_[0])
    }

    now_iso = datetime.now(timezone.utc).isoformat()
    version = f"logreg-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"
    data_source = "synthetic_demo" if is_demo else "historical_real"

    bundle = {
        "pipeline": pipeline,
        "feature_names": FEATURE_COLUMNS,
        "model_version": version,
        "algorithm": "Logistic Regression (StandardScaler + Median Imputer Pipeline)",
        "data_source": data_source,
        "is_synthetic_demo": is_demo,
        "sample_count": int(clean_report["valid_rows"]),
        "train_count": int(len(X_train)),
        "test_count": int(len(X_test)),
        "metrics": metrics,
        "coefficients": coefficients,
        "cleaning_report": clean_report,
        "trained_at": now_iso,
        "disclaimer": (
            "This model produces estimated placement probabilities based on historical patterns "
            "and is NOT a guarantee of employment."
        ),
    }

    os.makedirs(os.path.dirname(model_path), exist_ok=True)
    joblib.dump(bundle, model_path)

    if save_to_db:
        _record_training_run_in_db(bundle, model_path)

    return bundle


def _record_training_run_in_db(bundle: Dict, model_path: str) -> None:
    """Optionally log training history to the database when available."""
    try:
        from app import create_app
        from database import db
        from models import ModelTrainingHistory

        app = create_app()
        with app.app_context():
            db.create_all()
            existing = ModelTrainingHistory.query.filter_by(
                model_version=bundle["model_version"]
            ).first()
            if existing is None:
                metrics = bundle["metrics"]
                db.session.add(
                    ModelTrainingHistory(
                        model_version=bundle["model_version"],
                        algorithm="Logistic Regression",
                        data_source=bundle["data_source"],
                        is_synthetic_demo=bundle["is_synthetic_demo"],
                        sample_count=bundle["sample_count"],
                        train_count=bundle["train_count"],
                        test_count=bundle["test_count"],
                        accuracy=metrics["accuracy"],
                        precision_score=metrics["precision"],
                        recall_score=metrics["recall"],
                        f1_score=metrics["f1_score"],
                        roc_auc=metrics["roc_auc"],
                        confusion_matrix_json=json.dumps(metrics["confusion_matrix"]),
                        feature_names_json=json.dumps(bundle["feature_names"]),
                        model_artifact_path=model_path,
                        notes=(
                            "Trained on synthetic demonstration dataset — NOT real placement outcomes."
                            if bundle["is_synthetic_demo"]
                            else "Trained on supplied historical dataset."
                        ),
                    )
                )
                db.session.commit()
    except Exception as exc:
        print(f"[Notice] Model artifact saved, but DB logging skipped: {exc}")


if __name__ == "__main__":
    result = train_and_save_model()
    print("=== Training Complete ===")
    print("Model version :", result["model_version"])
    print("Data source   :", result["data_source"], "(Synthetic Demo)" if result["is_synthetic_demo"] else "")
    print("Samples       :", result["sample_count"], f"(Train: {result['train_count']}, Test: {result['test_count']})")
    print("Metrics       :", json.dumps(result["metrics"], indent=2))
    print("Coefficients  :", json.dumps(result["coefficients"], indent=2))
