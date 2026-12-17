# JPL NEO Dataset Pipeline

## Official source
The export uses the NASA/JPL Small-Body Database (SBDB) Query API:
- Endpoint: https://ssd-api.jpl.nasa.gov/sbdb_query.api
- Documentation: https://ssd-api.jpl.nasa.gov/doc/sbdb_query.html
- Filter: `sb-group=neo`
- Requested fields: SPK-ID, designation/name, JPL orbit class, NEO/PHA flags, MOID, epoch, orbital elements, absolute magnitude and diameter.

The query API supports selected output fields, bounded record limits, and `limit-from` pagination. JPL warns that the underlying database can change between page requests. The downloader therefore records page request parameters and retrieval timestamps, preserves every raw page, checks API signature version consistency, and documents that the result is not an atomic snapshot.

## Fetch a dataset
From `projects/07-neo` with the ML dependencies installed:

```bash
pip install -e '.[ml,dev]'
python -m neo_api.ml.jpl_dataset --output-dir artifacts/jpl-neo --page-size 5000
```

The command writes:
- `jpl-neo-training.csv`: normalized one-row-per-returned-record export.
- `jpl-sbdb-query-raw.json`: original page field arrays, records, signatures and query parameters.
- `jpl-neo-training.metadata.json`: retrieval manifest and SHA-256 hashes.

The CSV includes source name, endpoint URL, API version and page retrieval timestamp on every row. Blank source measurements remain blank. Do not hand-edit the export; if a curated dataset is needed, create a separate versioned transformation with its own manifest.

## Validate and train
Run the quality report before training:

```bash
neo-validate-jpl-dataset --input artifacts/jpl-neo/jpl-neo-training.csv --output artifacts/jpl-neo/quality-report.json
python -m neo_api.ml.train_orbit_class --input artifacts/jpl-neo/jpl-neo-training.csv --output artifacts/orbit-class.joblib
```

The training command requires all provenance columns and refuses quality failures. It records the input CSV SHA-256, quality report, class counts, feature list, scikit-learn version, split seed and baseline/model metrics in the model metadata sidecar.

## Scientific interpretation
The target is JPL's own orbit-class label and the features are orbital quantities from the same SBDB record. This is a label-reproduction baseline, not independent orbit determination or discovery. Diameter is retained for quality analysis but excluded from model features until coverage improves. Rare classes with fewer than 30 examples are flagged and their per-class metrics are unstable. Random stratified holdout is a first diagnostic only; it does not establish generalization across time, orbit updates, or independent sources. No output from this classifier represents close-approach prediction, collision probability, or impact risk.

No real dataset or trained model artifact is committed by this code change. Fetch and run the pipeline in a controlled environment, then review the generated manifest and quality report before treating any model metrics as real-data results.


## Automated research run
The feature branch includes a manual GitHub Actions workflow, `.github/workflows/project-07-jpl-data.yml`. Its initial branch update triggers one fetch/validate/train run; later runs can be started manually from the repository Actions tab. It uses only the public JPL endpoint and uploads the raw source pages, CSV, quality report and model metadata as a short-lived research artifact. The workflow does not publish a production model or deploy anything.
