"""Generate a clearly labelled SYNTHETIC DEMONSTRATION dataset for Logistic Regression.

WARNING: This dataset does NOT represent real historical placement outcomes.
Replace ml/placement_dataset.csv with genuine, anonymized historical records before
using predictions in any real-world setting.
"""

import os
import numpy as np
import pandas as pd

OUTPUT_PATH = os.path.join(os.path.dirname(__file__), "placement_dataset.csv")


def generate_synthetic_dataset(n_samples: int = 500, seed: int = 42, output_path: str = OUTPUT_PATH) -> pd.DataFrame:
    rng = np.random.default_rng(seed)

    technical = np.clip(rng.normal(64, 18, n_samples), 15, 100).round(2)
    aptitude = np.clip(rng.normal(62, 16, n_samples), 15, 100).round(2)
    communication = np.clip(rng.normal(65, 15, n_samples), 20, 100).round(2)
    academic = np.clip(rng.normal(72, 11, n_samples), 42, 98).round(2)
    experience = np.clip(rng.normal(45, 28, n_samples), 0, 100).round(2)

    # Underlying latent score + logistic noise to create realistic non-trivial boundary
    z = (
        0.055 * (technical - 60)
        + 0.042 * (aptitude - 60)
        + 0.040 * (communication - 62)
        + 0.032 * (academic - 70)
        + 0.025 * (experience - 42)
        + rng.normal(0, 0.75, n_samples)
    )
    prob = 1.0 / (1.0 + np.exp(-z))
    placement_status = (rng.random(n_samples) < prob).astype(int)

    df = pd.DataFrame(
        {
            "technical_score": technical,
            "aptitude_score": aptitude,
            "communication_score": communication,
            "academic_percentage": academic,
            "experience_score": experience,
            "placement_status": placement_status,
            "data_source": "synthetic_demo",
        }
    )

    # Intentionally introduce a small number of missing feature values (~2%) so
    # the preprocessing imputer is exercised cleanly without data leakage.
    for col in ["aptitude_score", "communication_score", "experience_score"]:
        miss_idx = rng.choice(n_samples, size=8, replace=False)
        df.loc[miss_idx, col] = np.nan

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    df.to_csv(output_path, index=False)
    return df


if __name__ == "__main__":
    df = generate_synthetic_dataset()
    print(f"Generated SYNTHETIC DEMO dataset: {OUTPUT_PATH} ({len(df)} rows)")
    print("Class balance:", df["placement_status"].value_counts().to_dict())
