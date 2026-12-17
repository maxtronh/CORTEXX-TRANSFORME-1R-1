# Scientific Data Validation

## Purpose
The quality report is a gate before model training. It checks dataset structure, object identity, duplicate SPK-IDs, numeric parsing, non-finite values, selected physical-domain constraints, missingness and provenance metadata. It does not certify that an upstream measurement or classification is scientifically correct.

## Required dataset fields
A curated CSV must include `spkid`, `orbit_class`, and the feature columns listed in `neo_api.ml.features.FEATURE_COLUMNS`. Each row represents one object and duplicate SPK-IDs are a hard error. Missing feature values are counted and left for the training pipeline's train-fold imputer; the validator does not fill or overwrite source values.

## Provenance
Include `source_name`, `source_url`, `source_version`, and `fetched_at` in curated exports. Missing provenance is a warning in the initial validator, but a verified research training run should not be promoted without it. Preserve the original downloaded response and its retrieval timestamp separately; do not reconstruct missing source history.

## Validation policy
- Missing IDs/labels, duplicate SPK-IDs, non-finite values, negative eccentricity/inclination/perihelion/MOID/diameter, non-positive diameter, and invalid elliptical-orbit elements fail validation. For bound elliptical solutions (eccentricity below 1), semi-major axis and a present orbital period must be positive. Negative semi-major axis or period values are not rejected solely on sign for hyperbolic solutions.
- Diameter remains in the source dataset and quality report, but is excluded from model features when coverage is very low. The current JPL sample had over 97% missing diameter values.
- Non-numeric values and missing features are reported explicitly. Missing values may be imputed only inside the training pipeline, fitted on training data.
- Unusual angle values are warnings, not automatic corrections. Rare classes with fewer than 30 source rows are flagged; per-class metrics for them are unstable.
- Eccentricity is not capped at 1: hyperbolic solutions can exist, and filtering them requires a documented experiment-specific policy.
- These checks are data-quality flags, not impact probability or hazard scores.

## Reproducibility and evaluation
Record the source-file SHA-256, row counts, class distribution, feature list, package versions, random seed, split strategy and evaluation metrics. Compare against a majority-class baseline. Random stratified holdout is a preliminary benchmark only; use a time-aware or source-version-aware evaluation before making claims about future generalization.

## Data integrity
Synthetic fixtures are for tests only. They must never be described as JPL observations or used as evidence of model performance on real objects. A model trained on unverified or synthetic data must remain marked experimental.
