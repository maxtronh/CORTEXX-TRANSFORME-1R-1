"""Train an offline orbit-class baseline from a curated SBDB/CAD CSV export."""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import accuracy_score, classification_report, f1_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

from .features import FEATURE_COLUMNS, prepare_training_frame


def train(input_path: Path, output_path: Path) -> dict[str, object]:
    raw_bytes = input_path.read_bytes()
    X, y = prepare_training_frame(pd.read_csv(input_path))
    counts = y.value_counts()
    if len(counts) < 2 or int(counts.min()) < 2 or len(y) < 10:
        raise ValueError("Need 10+ labelled objects, 2+ classes, and 2+ objects per class")
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    pipeline = Pipeline([
        ("imputer", SimpleImputer(strategy="median", add_indicator=True)),
        ("classifier", RandomForestClassifier(
            n_estimators=300, random_state=42, class_weight="balanced", n_jobs=-1
        )),
    ])
    pipeline.fit(X_train, y_train)
    predicted = pipeline.predict(X_test)
    metrics = {
        "accuracy": float(accuracy_score(y_test, predicted)),
        "macro_f1": float(f1_score(y_test, predicted, average="macro", zero_division=0)),
        "classification_report": classification_report(
            y_test, predicted, output_dict=True, zero_division=0
        ),
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipeline, output_path)
    metadata: dict[str, object] = {
        "model_name": "neo-orbit-class-baseline",
        "created_at": datetime.now(UTC).isoformat(),
        "dataset_sha256": hashlib.sha256(raw_bytes).hexdigest(),
        "dataset_rows": int(len(y)),
        "train_rows": int(len(y_train)),
        "test_rows": int(len(y_test)),
        "class_counts": {str(k): int(v) for k, v in counts.items()},
        "feature_columns": list(FEATURE_COLUMNS),
        "metrics": metrics,
        "split": "stratified random holdout; random_state=42; one row per SPK-ID",
        "limitations": [
            "Research baseline only; not an orbit propagator or impact-risk model.",
            "Random holdout metrics may not represent future/time-shifted performance.",
            "Review source provenance, label definitions, and class imbalance before use.",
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
    print(json.dumps(train(args.input, args.output), indent=2))


if __name__ == "__main__":
    main()
