# NEO Analytics — ML training plan

## Current model status

The API clients, Pydantic schemas, SQLAlchemy persistence models, and dashboard are software/data infrastructure. They are **not trained AI models**. This project adds an explicitly experimental supervised baseline; no trained artifact or performance claim is committed.

## First baseline: orbit-class research classifier

- **Target:** JPL-provided orbit-class label (not hazard, impact, or risk).
- **Inputs:** SBDB orbital elements and selected physical measurements; absent numeric values are imputed inside the training pipeline.
- **Dataset:** curated CSV with one row per SPK-ID and columns \`spkid\`, \`orbit_class\`, plus feature columns in \`neo_api.ml.features.FEATURE_COLUMNS\`.
- **Algorithm:** median imputation plus class-balanced Random Forest; fixed seed for reproducibility.
- **Evaluation:** stratified holdout, accuracy, macro-F1, and per-class precision/recall/F1. Record class counts and dataset SHA-256.
- **Artifacts:** local joblib model and adjacent JSON metadata. Do not commit datasets, credentials, or trained artifacts without review.

Install with \`pip install -e '.[ml,dev]'\`, then run:

\`\`\`bash
python -m neo_api.ml.train_orbit_class --input data/curated_orbit_classes.csv --output artifacts/orbit-class.joblib
\`\`\`

## Data and validation gates

1. Preserve source name, API version, fetch timestamp, request parameters, raw payload, and source uncertainty. Never synthesize labels.
2. Deduplicate by stable SPK-ID and document label definition/source version.
3. Check missingness, unit consistency, impossible values, class balance, and duplicate objects.
4. Keep a held-out test set untouched during feature/model selection. The starter random split is only a baseline; add time-based and object-family/generalization splits where data supports them.
5. Compare against a majority-class baseline; inspect confusion matrix and per-class metrics. Accuracy alone is insufficient.
6. Record dataset hash, feature list, split strategy, seed, dependency versions, model parameters, and metrics.
7. Re-train only from reviewed, versioned datasets. Monitor drift and label/source changes before deployment.

## Future research tracks

- **Data-quality anomaly detection:** flag unusual/malformed records for human review; never label an object hazardous.
- **Orbital analysis:** use established numerical orbit-determination/propagation methods and published covariance, not a generic ML classifier, for trajectory calculations.
- **Approach visualization:** display JPL-published nominal/minimum/maximum distances and uncertainties with provenance. Do not infer collision probability from this classifier.

## Scientific limitations

This baseline predicts a catalog label, not future trajectories, close-approach distances, impact probability, or safety. Random holdout performance may be optimistic under temporal or catalog-selection bias. It remains research-only until an independently reviewed dataset, robust evaluation, and domain-expert validation exist.
