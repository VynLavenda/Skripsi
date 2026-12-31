# SENTIMIND implementation status

## Current state

The original raw D1, D2, and D3 CSVs have been found and batch-processed. All
three source files are read in place from `Code\uji coba dataset\raw data`;
they are not copied or modified. Batch CSVs have been reconciled to their
sources. Research-level ABSA evaluation is still pending manual annotation.

This status report preserves an earlier D1 source audit. Its D1 row count
(203,787), missing-label finding, and SHA-256
`8f127d13125f82b53b35d268165e6395568f76e727437844bea7de431dd78259` describe
an earlier CSV snapshot. The current configured D1 source has 41,711 rows and
SHA-256 `ba7efc3e98f0219de24ae1804f335f4d67bca0ac5fe7fd3e9ddc620bc6e84a21`;
the current saved batch metadata matches that file. See the current setup
README for active source and batch counts. Neither snapshot nor its stored
research outputs was rewritten by this relocation.

## Dataset discovery and quality

| Dataset | File | Rows | Missing text | Duplicate texts | Duplicate full rows | Label status |
|---|---|---:|---:|---:|---:|---|
| D1 | `raw d1.csv` | 203,787 | 96,758 | 68,958 | 3,113 | No `sentiment_label` column |
| D2 | `raw d2.csv` | 65,543 | 0 | 7,475 | 0 | positive 63,943; neutral 802; negative 798 |
| D3 | `raw d3.csv` | 21,840 | 0 | 14,815 | 14,040 | positive 7,480; neutral 6,890; negative 7,470 |

The complete per-column and distribution audit, SHA-256 values, and method
metadata are in
`D:\SKRIPSI\absa\backend\data\audit\dataset_quality.csv`,
`D:\SKRIPSI\absa\backend\data\audit\dataset_quality.json`, and
`D:\SKRIPSI\absa\backend\data\audit\dataset_audit.log`. Basic model cleaning turns 341
non-empty D1 texts and 209 D2 texts into empty strings; those are explicitly
counted in the audit. D1's raw file is not the labeled dataset described in
the modeling notebook. Ratings are not used to invent overall or aspect
sentiment labels. D3 `category` is not aspect ground truth.

## Batch processing and reconciliation

| Dataset | Processed | Errors | Aspect-covered reviews | Aspect rows | Overall sentiment source |
|---|---:|---:|---:|---:|---|
| D1 | 107,029 | 96,758 | 60,059 | 92,506 | Lexicon baseline; source label absent |
| D2 | 65,543 | 0 | 41,263 | 68,164 | `sentiment_label` |
| D3 | 21,840 | 0 | 6,964 | 8,691 | `sentiment` |

Each run outputs a one-row-per-review `review_results.csv`, a separate
one-row-per-aspect `aspect_results.csv`, `errors.csv`, `summary.json`,
`run_metadata.json`, and `batch_validation.json`. The validator passed for
all datasets: raw row/missing-text counts, output counts, source label
distributions where available, overall and aspect CSV distributions, fixed
aspect names, row-level overall sentiment separation, and source SHA-256
before/after all reconciled. The 96,758 D1 errors are source rows with empty or
missing review text, not model failures.

Overall and aspect sentiment remain distinct:

- D2/D3 batch overall labels come from their source overall-label columns.
- D1 batch overall output uses a clearly marked `lexicon_baseline`, because
  the raw source has no overall-label column.
- Batch aspect sentiment uses the rule-based extractor and lexicon baseline.
- Model-based outputs on candidate aspect contexts are operational
  predictions, not validated ABSA results.

## ABSA annotation and evaluation workflow

The existing `*_manual_absa_candidates.csv` files are preserved as legacy
candidate artifacts. They are not valid evaluation input because rows do not
represent all five review/aspect decisions. The new generator consumes
reconciled `review_results.csv` and `aspect_results.csv`, traces selected
reviews back to original source rows, and emits one prediction template and
one blind annotation sheet. Each sample has one row for each of the only five
aspects, including explicitly unpredicted aspects. Sampling is deterministic,
stratified by rule-predicted aspect with a no-prediction stratum, and not a
probability sample.

The generated v2 templates use the existing saved classifiers: D1
`logistic_regression_xlmr` (XLM-R TF-IDF path) and D2/D3
`logistic_regression`. They were generated from the locally available raw and
processed datasets:

| Dataset | Sampled reviews | Five-aspect annotation rows | Model | Manual gold |
|---|---:|---:|---|---|
| D1 | 46 | 230 | `logistic_regression_xlmr` | Blank |
| D2 | 44 | 220 | `logistic_regression` | Blank |
| D3 | 53 | 265 | `logistic_regression` | Blank |

These are deterministic prediction-stratified workflow samples, not
representative estimates. The v1 templates created before row-level prediction
provenance was added are retained and are not the current templates. The API
reports all three v2 files as `not_evaluated`; no ABSA score has been produced.

Gold columns are blank in both artifacts. The blind sheet omits all model
predictions to reduce annotation bias. `ANNOTATION_GUIDELINES.md` defines
presence, sentiment, contexts, uncertain/empty text, mixed polarity, sarcasm,
independent annotation, and adjudication. `merge_absa_annotations.py` copies
only human-entered fields by `(sample_id, aspect)`, validates unchanged review
identity/text and full five-aspect key coverage, and refuses to overwrite an
existing output. The evaluator validates complete groups, allowed classes,
contexts, source row/text traceability (CLI), dataset identity, duplicates,
and prediction/gold separation.

Reports distinguish (1) binary aspect extraction, (2) sentiment classification
on gold-present and model-predicted-present aspect pairs, and (3) end-to-end
exact aspect-plus-sentiment matches. They include per-aspect and dataset-level
confusion matrices, fixed label order/support, extraction macro metrics over
aspects with valid gold support (coverage out of five), binary per-class
metrics, sentiment macro metrics across three sentiment labels, zero-division
behavior, and exclusions for incomplete/uncertain decisions.
The API status endpoint and ABSA Evaluation page expose scores only if a saved
report's annotation SHA-256 matches the adjudicated CSV identified in that
report. The 2026-10-27 workspace audit found no completed human annotation:
all v2 rows for D1/D2/D3 are pending, and no merged/adjudicated CSV exists.
The detailed input and sampling audit is in
`D:\SKRIPSI\absa\backend\data\annotations\evaluations\ABSA_EVALUATION_AUDIT_2026-10-27.md`.
No research ABSA scores are available.

## Models, preprocessing, and notebook metric provenance

- The registry retains the D1 XLM-R TF-IDF classifiers and XLM-R LSTM/BiLSTM
  adapters in addition to the non-XLM-R D1, D2, and D3 experiment models.
- Saved vectorizers, tokenizers, encoders, and model artifacts are used.
  Notebook basic cleaning (URL/HTML removal, non-alphanumeric replacement,
  lowercasing, whitespace normalization) is applied before model inference;
  cleaned-empty text is rejected.
- The notebooks also fetched a kamusalay slang dictionary externally. That
  exact file is absent, is not downloaded automatically, and exact slang
  normalization is therefore unverified.
- D1 notebook tables were reconciled by execution order: cell 101
  (execution count 63) is the later final comparison; cell 60 (execution
  count 37) is earlier. Metrics that appear only in cell 60 are labeled as
  earlier in `experiment_metrics.json` and the Comparison page. Metrics are
  overall-sentiment classification only, not ABSA.
- Previous model smoke tests loaded all 6 listed D2 and 5 listed D3 models
  against saved examples. In this continuation, D1 XLM-R Logistic Regression
  and D2/D3 Logistic Regression also ran on real review aspect contexts for
  annotation candidates. None of these checks is an independent ABSA test.

## Validation results

- Backend full suite after the current merge/evaluator checks: **49 passed**,
  with one upstream Starlette/AnyIO deprecation warning.
- Frontend typecheck, lint, and production build: **passed**. Vite notes
  outdated Browserslist data; there is no separate frontend unit-test script.
- TestClient API smoke check: real dataset statuses and analytics available
  for D1/D2/D3; D1 correctly reports its missing overall-label column.
- Browser smoke check: Dashboard totals matched raw/batch totals; D1 Dataset
  Detail showed the absent label; Comparison distinguished final/earlier D1
  metric tables; Analyzer processed a real D1 source review covering all five
  aspects and returned mixed positive/neutral aspect sentiments separately
  from its positive overall sentiment.
- Real-source batch validator: **passed for D1, D2, and D3**.
- New v2 annotation generation: D1/D2/D3 real source samples were traced and
  predictions produced successfully (including D1 XLM-R). Every selected
  review has five aspect rows; blind sheets contain no model predictions; gold
  fields remain blank. The evaluator was run against a blank D2 template and
  explicitly refused to report metrics because no completed human annotation
  exists.
- API status smoke check: **200**; D1/D2/D3 show templates available and
  `not_evaluated`, with no report or displayed score.
- Workspace input audit: latest paired files are v2 for all datasets; all
  prediction/gold schemas, five-aspect sample groups, blind/template identities
  and model ID provenance match. All blind rows are pending and all gold and
  annotator fields are blank; valid gold samples are 0, excluded incomplete
  samples are D1 46, D2 44, D3 53.
- No merge or metric report was produced because all human annotations are
  pending. The merge/evaluator refuse incomplete labels; no score is claimed.
- Source-row/text traceability and unique review IDs: **passed** for all 3
  latest templates. Merge CLI was exercised with D2's actual pending sheet and
  refused it without creating an output file. Evaluator CLI refused all three
  blank v2 templates without creating score reports.
- Not completed / blocked: independent manual ABSA gold labels and scores;
  exact slang reproduction; D1 source-label evaluation (the raw label column
  is absent). No claim that research ABSA is complete.
