"""Train an offline orbit-class baseline from a curated SBDB/CAD CSV export."""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import joblib
import pandas as pd
import sklearn
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

from .features import FEATURE_COLUMNS, prepare_training_frame
from .validation import build_quality_report


def train(input_path: Path, output_path: Path) -> dict[str, object]:
    raw_bytes = input_path.read_bytes()
    source_frame = pd.read_csv(input_path)
    quality_report = build_quality_report(source_frame, raw_bytes)
    if quality_report["status"] == "failed":
        raise ValueError("Dataset failed scientific quality validation; inspect the quality report")
    if quality_report["provenance_columns_missing"] or any(quality_report.get("provenance_missing_values", {}).values()):
        raise ValueError("Training requires complete source_name, source_url, source_version, and fetched_at provenance")
    X, y = prepare_training_frame(source_frame)
    counts = y.value_counts()
    if len(counts) < 2 or int(counts.min()) < 2 or len(y) < 10:
        raise ValueError("Need 10+ labelled objects, 2+ classes, and 2+ objects per class")
    test_count = max(len(counts), round(0.2 * len(y)))
    if test_count > len(y) - len(counts):
        raise ValueError("Dataset is too small for a stratified holdout across all classes")
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=test_count, random_state=42, stratify=y
    )
    pipeline = Pipeline([
        ("imputer", SimpleImputer(strategy="median", add_indicator=True)),
        ("classifier", RandomForestClassifier(
            n_estimators=300, random_state=42, class_weight="balanced", n_jobs=-1
        )),
    ])
    pipeline.fit(X_train, y_train)
    predicted = pipeline.predict(X_test)
    majority_label = str(y_train.value_counts().idxmax())
    baseline_predictions = [majority_label] * len(y_test)
    labels = sorted(str(label) for label in counts.index)
    metrics = {
        "accuracy": float(accuracy_score(y_test, predicted)),
        "macro_f1": float(f1_score(y_test, predicted, average="macro", zero_division=0)),
        "balanced_accuracy": float(balanced_accuracy_score(y_test, predicted)),
        "majority_baseline_balanced_accuracy": float(balanced_accuracy_score(y_test, baseline_predictions)),
        "majority_baseline_accuracy": float(accuracy_score(y_test, baseline_predictions)),
        "majority_baseline_macro_f1": float(f1_score(
            y_test, baseline_predictions, average="macro", zero_division=0
        )),
        "confusion_matrix_labels": labels,
        "confusion_matrix": confusion_matrix(y_test, predicted, labels=labels).tolist(),
        "classification_report": classification_report(
            y_test, predicted, output_dict=True, zero_division=0
        ),
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipeline, output_path)
    metadata: dict[str, object] = {
        "model_name": "neo-orbit-class-baseline",
        "created_at": datetime.now(UTC).isoformat(),
        "scikit_learn_version": sklearn.__version__,
        "dataset_sha256": hashlib.sha256(raw_bytes).hexdigest(),
        "dataset_rows": int(len(y)),
        "train_rows": int(len(y_train)),
        "test_rows": int(len(y_test)),
        "class_counts": {str(k): int(v) for k, v in counts.items()},
        "rare_class_counts_below_30": {str(k): int(v) for k, v in counts.items() if v < 30},
        "evaluation_status": "exploratory_rare_class_support" if any(v < 30 for v in counts) else "exploratory_random_holdout",
        "feature_columns": list(FEATURE_COLUMNS),
        "metrics": metrics,
        "quality_report": quality_report,
        "split": "stratified random holdout; random_state=42; one row per SPK-ID",
        "limitations": [
            "Research baseline only; not an orbit propagator or impact-risk model.",
            "Random holdout metrics may not represent future/time-shifted performance.",
            "Review source provenance, label definitions, and class imbalance before use.",
            "Orbit-class labels are defined from orbital properties also supplied as features; high scores are label reproduction, not independent discovery.",
            "Per-class estimates are unstable for any class with fewer than 30 source rows.",
            "Diameter is retained in the dataset quality report but excluded from training features until coverage improves.",
        ],
    }
    output_path.with_suffix(output_path.suffix + ".metadata.json").write_text(
        json.dumps(metadata, indent=2, sort_keys=True), encoding="utf-8"
    )
    return metadata


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Curated CSV export")
    parser.add_argument("--output", type=Path, default=Path("artifacts/orbit-class.joblib"))
    args = parser.parse_args()
    print(json.dumps(train(args.input, args.output), indent=2))  # noqa: T201


if __name__ == "__main__":
    main()
