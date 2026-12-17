# Research Baseline Results — JPL SBDB NEO Export

**Experiment:** Project 07 JPL Dataset Experiment, Run #2  
**Workflow commit:** `9644df4eeda72f9ddfac0fbc563ca2234d320ed8`  
**Source:** NASA/JPL Small-Body Database Query API, signature version `1.0`  
**Filter:** `sb-group=neo`  
**Workflow:** https://github.com/maxtronh/CORTEXX-TRANSFORMER-1/actions/runs/50165040477  
**Artifact:** https://github.com/maxtronh/CORTEXX-TRANSFORMER-1/actions/runs/50165040477/artifacts/17166677578

## Dataset and provenance

- 43,653 records exported over 9 pages.
- JPL-reported count: 43,653; export count matched.
- Raw page responses, query parameters, page timestamps and API signatures were preserved in the research artifact.
- CSV SHA-256: `9853363bf492ce798eff24cc7eb666617ab6de0ecd310989f9c5c4d77401545c`
- Raw archive SHA-256: `02c644323641498910fe266f24e886d55fc8fe0ae3cdb7d2d92d87744e43e232`
- Missing identifiers: 0; missing orbit-class labels: 0; duplicate SPK-IDs: 0.
- Non-numeric feature values: 0.

The export is paginated and is not an atomic database snapshot. JPL may update its database between page requests; the downloader records page times and checks that the API signature version remains consistent.

## Missingness

| Field | Missing rows | Approximate share |
|---|---:|---:|
| MOID | 140 | 0.32% |
| Absolute magnitude H | 218 | 0.50% |
| Diameter | 42,387 | 97.1% |

Diameter is retained in the source CSV and quality report, but excluded from model features because coverage is too sparse. Source values are not filled or overwritten.

The quality report status was `passed_with_warnings`. It flagged unusual mean-anomaly angle values, rare classes, and high diameter missingness. Values were not silently normalized.

## Orbit-class distribution

| JPL class label | Records |
|---|---:|
| AMO | 15,101 |
| APO | 24,767 |
| ATE | 3,537 |
| JFc | 155 |
| IEO | 39 |
| HTC | 37 |
| JFC | 11 |
| ETc | 6 |

Class labels are preserved exactly as supplied by JPL; no case-based label merging was performed. ETc and JFC are below the 30-record interpretation threshold and have unstable per-class metrics.

## Holdout experiment

A stratified random holdout used 34,922 training rows and 8,731 test rows, with random seed 42. Median imputation was fitted inside the training pipeline only.

| Metric | Random Forest | Majority-class baseline |
|---|---:|---:|
| Accuracy | 99.94% | 56.74% |
| Macro F1 | 92.72% | 9.05% |
| Balanced accuracy | 89.06% | 12.50% |

These metrics are a preliminary label-reproduction benchmark. The target is JPL's orbit-class label, and the model inputs include orbital properties used in defining that label. The near-perfect accuracy is therefore not evidence of independent orbit determination or general predictive power. The small rare classes further limit interpretation.

## Model status and restrictions

- **Status:** experimental research baseline only.
- The model is not an orbit propagator.
- It does not predict close-approach distances, collision probability, impact risk, or object danger.
- Random holdout is not a time-aware or independent-source evaluation.
- Do not use this score as a scientific risk estimate or production claim.

The model file, metadata sidecar, CSV export, raw source archive, and quality report are in the linked workflow artifact. The artifact has a 14-day retention period; it is not committed to the repository.
