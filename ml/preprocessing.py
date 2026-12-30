"""Dataset validation, leakage prevention, preprocessing pipeline, and split utilities."""

from typing import Dict, List, Tuple
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

FEATURE_COLUMNS: List[str] = [
    "technical_score",
    "aptitude_score",
    "communication_score",
    "academic_percentage",
    "experience_score",
]

TARGET_COLUMN = "placement_status"


def validate_and_clean_dataset(df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict]:
    """Validate required columns, numeric ranges, target values, and prevent target leakage."""
    if not isinstance(df, pd.DataFrame) or df.empty:
        raise ValueError("Dataset is empty or invalid.")

    required = FEATURE_COLUMNS + [TARGET_COLUMN]
    missing_cols = [c for c in required if c not in df.columns]
    if missing_cols:
        raise ValueError(f"Dataset is missing required column(s): {', '.join(missing_cols)}")

    # Ensure target column is never part of feature columns
    assert TARGET_COLUMN not in FEATURE_COLUMNS, "Data leakage detected: target in features!"

    cleaned = df.copy()
    initial_rows = len(cleaned)

    # Coerce features and target to numeric strictly
    for col in FEATURE_COLUMNS:
        cleaned[col] = pd.to_numeric(cleaned[col], errors="coerce")
        # Invalidate out-of-range scores (must be 0..100) by turning them into NaN for imputation
        out_of_range = (cleaned[col] < 0) | (cleaned[col] > 100)
        if out_of_range.any():
            cleaned.loc[out_of_range, col] = np.nan

    cleaned[TARGET_COLUMN] = pd.to_numeric(cleaned[TARGET_COLUMN], errors="coerce")

    # Drop rows with missing or invalid target labels (only 0 or 1 allowed)
    valid_target_mask = cleaned[TARGET_COLUMN].isin([0, 1])
    dropped_invalid_targets = int((~valid_target_mask).sum())
    cleaned = cleaned.loc[valid_target_mask].copy()
    cleaned[TARGET_COLUMN] = cleaned[TARGET_COLUMN].astype(int)

    # Drop rows where ALL features are missing
    all_missing_mask = cleaned[FEATURE_COLUMNS].isna().all(axis=1)
    dropped_all_missing = int(all_missing_mask.sum())
    cleaned = cleaned.loc[~all_missing_mask].copy()

    if len(cleaned) < 20:
        raise ValueError(
            f"Not enough valid training rows after cleaning ({len(cleaned)} found; minimum 20 required)."
        )

    class_counts = cleaned[TARGET_COLUMN].value_counts().to_dict()
    if len(class_counts) < 2:
        raise ValueError(
            "Dataset must contain both classes (0 = Not Placed and 1 = Placed) to train Logistic Regression."
        )

    is_synthetic = False
    if "data_source" in df.columns:
        sources = set(df["data_source"].dropna().astype(str).str.lower().unique())
        is_synthetic = any("synthetic" in s or "demo" in s for s in sources)

    missing_feature_counts = {
        col: int(cleaned[col].isna().sum()) for col in FEATURE_COLUMNS
    }

    report = {
        "initial_rows": initial_rows,
        "valid_rows": len(cleaned),
        "dropped_invalid_targets": dropped_invalid_targets,
        "dropped_all_missing_features": dropped_all_missing,
        "missing_feature_counts": missing_feature_counts,
        "class_balance": {int(k): int(v) for k, v in class_counts.items()},
        "is_synthetic_demo": is_synthetic,
    }
    return cleaned, report


def split_features_target(
    cleaned_df: pd.DataFrame, test_size: float = 0.2, random_state: int = 42
):
    """Stratified train/test split strictly separating features from target."""
    X = cleaned_df[FEATURE_COLUMNS].copy()
    y = cleaned_df[TARGET_COLUMN].copy()

    class_min = int(y.value_counts().min())
    stratify = y if class_min >= 2 else None

    return train_test_split(
        X, y, test_size=test_size, random_state=random_state, stratify=stratify
    )


def build_preprocessing_steps():
    """Return scikit-learn preprocessing steps fit ONLY on training data to avoid leakage."""
    return [
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
    ]
