"""Comprehensive evaluation metrics and Matplotlib diagnostic plots for Logistic Regression."""

import os
from typing import Dict, Optional
import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)


def evaluate_classifier(model, X_test, y_test) -> Dict:
    """Evaluate trained classifier with multiple metrics (never relying on accuracy alone)."""
    y_pred = model.predict(X_test)
    y_proba = model.predict_proba(X_test)[:, 1] if hasattr(model, "predict_proba") else None

    cm = confusion_matrix(y_test, y_pred, labels=[0, 1])
    roc_auc: Optional[float] = None
    if y_proba is not None and len(np.unique(y_test)) == 2:
        roc_auc = round(float(roc_auc_score(y_test, y_proba)), 4)

    return {
        "accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
        "precision": round(float(precision_score(y_test, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_test, y_pred, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_test, y_pred, zero_division=0)), 4),
        "roc_auc": roc_auc,
        "confusion_matrix": cm.tolist(),
    }


def save_evaluation_plots(model, X_test, y_test, output_dir: str, is_demo: bool = True) -> Dict[str, str]:
    """Generate and save Confusion Matrix and ROC curve PNGs."""
    os.makedirs(output_dir, exist_ok=True)
    y_pred = model.predict(X_test)
    cm = confusion_matrix(y_test, y_pred, labels=[0, 1])
    suffix = " (Synthetic Demo Data)" if is_demo else ""

    # 1. Confusion Matrix
    cm_path = os.path.join(output_dir, "confusion_matrix.png")
    fig, ax = plt.subplots(figsize=(5, 4), dpi=130)
    im = ax.imshow(cm, interpolation="nearest", cmap="Blues")
    ax.figure.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    ax.set(
        xticks=[0, 1],
        yticks=[0, 1],
        xticklabels=["Not Placed (0)", "Placed (1)"],
        yticklabels=["Not Placed (0)", "Placed (1)"],
        xlabel="Predicted Label",
        ylabel="Actual Label",
        title=f"Confusion Matrix{suffix}",
    )
    thresh = cm.max() / 2.0 if cm.max() > 0 else 1.0
    for i in range(2):
        for j in range(2):
            ax.text(
                j,
                i,
                format(cm[i, j], "d"),
                ha="center",
                va="center",
                fontsize=12,
                fontweight="bold",
                color="white" if cm[i, j] > thresh else "#1e293b",
            )
    plt.tight_layout()
    fig.savefig(cm_path)
    plt.close(fig)

    # 2. ROC Curve
    roc_path = os.path.join(output_dir, "roc_curve.png")
    if hasattr(model, "predict_proba") and len(np.unique(y_test)) == 2:
        y_proba = model.predict_proba(X_test)[:, 1]
        fpr, tpr, _ = roc_curve(y_test, y_proba)
        auc_val = roc_auc_score(y_test, y_proba)

        fig, ax = plt.subplots(figsize=(5, 4), dpi=130)
        ax.plot(fpr, tpr, color="#4f46e5", lw=2.2, label=f"Logistic Regression (AUC = {auc_val:.3f})")
        ax.plot([0, 1], [0, 1], color="#94a3b8", lw=1.2, linestyle="--", label="Random baseline")
        ax.set_xlim([0.0, 1.0])
        ax.set_ylim([0.0, 1.05])
        ax.set_xlabel("False Positive Rate")
        ax.set_ylabel("True Positive Rate")
        ax.set_title(f"ROC Curve{suffix}")
        ax.legend(loc="lower right", frameon=True)
        ax.grid(alpha=0.25)
        plt.tight_layout()
        fig.savefig(roc_path)
        plt.close(fig)
    else:
        roc_path = ""

    return {"confusion_matrix_plot": cm_path, "roc_curve_plot": roc_path}
