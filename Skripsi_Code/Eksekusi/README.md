# SENTIMIND local setup

SENTIMIND keeps the React dashboard and FastAPI backend together in
`D:\SKRIPSI\absa` (`frontend root` and `backend` respectively). Research
notebooks, raw CSVs, model artifacts, and the existing Python environment stay
under `D:\SKRIPSI\Skripsi_Code\Eksekusi`; the web application reads the research
files in place and does not copy or modify them. Analysis requests use the API;
no fabricated production metrics or browser-only fallback are provided.

## Research data and current validation

The original CSVs were found under `Code\uji coba dataset\raw data`; they are
used in place and are not copied or modified by the pipeline.

| Dataset | Source columns | Raw rows | Missing text | Overall label status |
|---|---|---:|---:|---|
| D1 Mendeley | `reviewContent`, `sentiment_label`, `rating` | 41,711 | 2 | Available; positive 28,574, neutral 4,088, negative 9,049 |
| D2 Tokopedia | `review_text`, `sentiment_label`, `rating` | 65,543 | 0 | Available; positive 63,943, neutral 802, negative 798 |
| D3 Hugging Face | `comment`, `sentiment`, `rating` | 21,840 | 0 | Available; positive 7,480, neutral 6,890, negative 7,470 |

The retained chunked audit below is an earlier D1 snapshot: it records 203,787
rows, no label column, and SHA-256
`8f127d13125f82b53b35d268165e6395568f76e727437844bea7de431dd78259`. The
currently configured D1 CSV has 41,711 rows, includes `sentiment_label`, and
has SHA-256
`ba7efc3e98f0219de24ae1804f335f4d67bca0ac5fe7fd3e9ddc620bc6e84a21`; its
saved batch run metadata matches that current hash. The audit artifact is
preserved unchanged and must not be used as current D1 source statistics.

D1 now has a `sentiment_label` source column. Its ratings are not substituted
for sentiment labels. The saved D1 batch copies source labels for overall
sentiment and keeps rule/lexicon aspect results separate. D2/D3 overall
sentiment is also copied from the original label columns. D3 `category` is not
an aspect label and is never used as ground truth. The source version used by
the stored D1 notebook experiments is not recorded, so those metrics are not
claimed as experiments on this latest CSV.

The chunked quality report is in
`D:\SKRIPSI\absa\backend\data\audit\dataset_quality.csv` and `.json`; its log
is `D:\SKRIPSI\absa\backend\data\audit\dataset_audit.log`. Full-row duplicates are counted using
consistent string-typed chunks. Duplicate review texts are counted separately.
Basic model preprocessing removes URLs/HTML, replaces non-alphanumeric
characters, lowercases, and normalizes whitespace; it would turn an additional
341 non-empty D1 texts and 209 D2 texts into empty strings. The baseline batch
uses the original text, while model inference rejects text emptied by this
preprocessing. No raw input CSV was modified.

### Real batch runs and reconciliation

| Dataset | Processed reviews | Errors (empty text) | Aspect-covered reviews | Aspect CSV rows | Method |
|---|---:|---:|---:|---:|---|
| D1 | 41,709 | 2 | 22,543 | 33,544 | Source overall labels + rule/lexicon aspect baseline |
| D2 | 65,543 | 0 | 41,263 | 68,164 | Source overall labels + rule/lexicon aspect baseline |
| D3 | 21,840 | 0 | 6,964 | 8,691 | Source overall labels + rule/lexicon aspect baseline |

Each dataset has separate `review_results.csv` (one row per successfully
processed review) and `aspect_results.csv` (one row per extracted aspect).
`overall_sentiment` is not the aspect sentiment: the source/method is recorded
separately, and the original source label is preserved separately where
available. `errors.csv`, `summary.json`, `run_metadata.json`, and
`batch_validation.json` are in
`D:\SKRIPSI\absa\backend\data\processed\<dataset>\`.
Reconciliation passed for D1, D2, and D3: source row counts, label
distributions where available, review/aspect/error counts, sentiment
distributions, five-aspect restriction, CSV consistency, and unchanged source
SHA-256 hashes all matched. Aspect coverage is a rule-extractor result, not a
validated quality score.

### ABSA annotation and evaluation

The original `*_manual_absa_candidates.csv` files are preserved as legacy
candidate artifacts; they are not accepted as complete evaluation templates.
Create a new prediction template and a paired blind sheet for a chosen
dataset. Sampling uses processed output from actual source rows, deterministic
SHA-256 ranking stratified by rule-predicted aspect, and an additional sample
with no predicted aspect. Every selected review has exactly five aspect rows,
including aspects the extractor did not predict. The sample is useful for
workflow evaluation but is not a representative probability sample and cannot
support population prevalence claims.

```powershell
& 'D:\SKRIPSI\Skripsi_Code\Eksekusi\.venv\Scripts\python.exe' scripts\prepare_absa_annotations.py --dataset d2 --limit-per-aspect 10 --seed sentimind-absa-eval-v1
```

Generated versioned CSVs under `D:\SKRIPSI\absa\backend\data\annotations\` keep model
predictions separate from blank `gold_*` fields. The companion
`*_blind_annotation_sheet.csv` contains the review and all five aspect units,
but no model predictions. Annotators should work independently on separate
blind-sheet copies, then an adjudicator creates the final sheet. Follow
`D:\SKRIPSI\absa\backend\data\annotations\ANNOTATION_GUIDELINES.md` for aspect boundaries,
mixed/sarcastic/uncertain decisions, context quoting, and adjudication.
The generator prints the exact new versioned paths; use those returned paths
in the merge command. The concrete v2 paths below refer to the current audited
templates and should be replaced if a newer version is generated.

Merge adjudicated manual fields to the untouched prediction template. The
merge verifies exact sample/aspect keys and unchanged source text, refuses
duplicate or missing units, and writes a new file without overwriting either
input:

```powershell
& 'D:\SKRIPSI\Skripsi_Code\Eksekusi\.venv\Scripts\python.exe' scripts\merge_absa_annotations.py `
  --predictions data\annotations\d2_absa_eval_v2_template.csv `
  --annotations data\annotations\d2_absa_eval_v2_blind_annotation_sheet.csv `
  --output data\annotations\d2_adjudicated.csv
& 'D:\SKRIPSI\Skripsi_Code\Eksekusi\.venv\Scripts\python.exe' scripts\evaluate_absa_annotations.py `
  --dataset d2 --input data\annotations\d2_adjudicated.csv
```

The evaluator verifies source row/text traceability and requires complete
presence decisions for all five aspects. It reports extraction separately
from sentiment classification (only gold-present, predicted-present pairs)
and end-to-end aspect-plus-sentiment exact matches. Per-aspect reports include
fixed-order confusion matrices and class support; uncertain presence decisions
are excluded and counted; incomplete samples are explicitly excluded.
Extraction includes micro metrics and macro precision/recall/F1 across aspects
with valid gold support, reporting coverage out of five. Each binary aspect
report also gives per-class `no`/`yes` metrics. Sentiment macro metrics use all
three classes. Reports include support and the zero-division policy. The saved
report is under
`D:\SKRIPSI\absa\backend\data\annotations\evaluations\`. The API and ABSA Evaluation page only
expose metrics when the report hash matches the current annotation CSV; edited
annotations make the old report stale.
The latest workspace input audit, which must not be mistaken for an evaluation
score report, is
`D:\SKRIPSI\absa\backend\data\annotations\evaluations\ABSA_EVALUATION_AUDIT_2026-10-27.md`.

No human annotation should be inferred from `predicted_*`, overall sentiment,
ratings, or aspect batch outputs. Until a valid adjudicated human annotation is
provided, research ABSA precision/recall/Macro F1 remains unevaluated.

### Model and notebook provenance

Model files are under
`Skripsi_Code\Eksekusi\Code\uji coba dataset\dataset\model`. D1 retains its
traditional/deep-learning models and XLM-R branch, including XLM-R TF-IDF
classifiers and XLM-R LSTM/BiLSTM. The annotation run loaded and predicted with
D1 `logistic_regression_xlmr`; D2/D3 Logistic Regression models also produced
the candidate predictions. The relocation smoke-tested all 22 registry models
on a review string (11 D1, 6 D2, 5 D3); every stored artifact completed
inference. This verifies adapter compatibility only, not model accuracy or
independent customer-review evaluation.

Keras models use maximum sequence length 80 with post-padding/truncation; the
D1 XLM-R traditional path uses max length 80, masked mean pooling, and saved
TF-IDF features. Saved vectorizers, tokenizers, encoders, and label mappings
are used. The notebooks additionally normalize slang using a kamusalay CSV
downloaded from an external URL; it is not present locally, so exact slang
reproduction remains unverified. No dataset or slang artifact is downloaded
automatically.

D1 notebook metric provenance is now distinguished: the later final
comparison table is cell 101 (execution count 63); the earlier table is cell
60 (execution count 37). Results only present in the earlier table
(PRLR and non-XLM-R no-class-weight SVM) remain labeled as earlier, not final.
All notebook metrics are overall-sentiment classification, never ABSA scores.
The extracted source cell and execution count are retained in
`D:\SKRIPSI\absa\backend\data\experiment_metrics.json`.

### Verification run

- Backend: 58 tests passed; one upstream Starlette/AnyIO deprecation warning.
  Python bytecode compilation also passed.
- Frontend typecheck, lint, and production build passed. The frontend has no
  separate unit-test script; Vite reports stale Browserslist data.
- API smoke check read all three real dataset statuses, batch analytics, model
  registry, and experiment outputs from the relocated backend.
- ABSA evaluation status returned D1/D2/D3 templates with zero complete human
  samples and `not_evaluated` status. The browser Evaluation page displayed the
  same status without scores; a live API connection was verified.
- The reproducible batch validator passed all checks for D1/D2/D3.
- All five aspects were found in source reviews from each dataset. D1 XLM-R
  and D2/D3 Logistic Regression loaded and produced annotation-candidate
  predictions. These predictions are not manual labels or ABSA evaluation.
- The new D1/D2/D3 v2 annotation templates contain 46/44/53 sampled reviews
  respectively, each represented by five aspect-decision rows. Blind sheets
  contain no model predictions. The evaluator refuses an untouched D2 sheet
  and does not create metric reports without complete human gold annotations.
- The browser Analyzer processed a real D1 review (source row 485) that
  mentioned all five aspects. It returned positive overall sentiment and
  both positive and neutral aspect sentiments, with overall and per-aspect
  outputs displayed separately.
- The relocated frontend was exercised against the relocated API: D1/D2/D3
  dataset selection, per-dataset Comparison tables, and Analyzer inference
  rendered successfully. A mixed review returned separate overall and aspect
  results without model names, confidence scores, or dataset details.

## Install

The existing environment is `D:\SKRIPSI\Skripsi_Code\Eksekusi\.venv`. If it
needs to be recreated, keep it under the research project root and install
requirements from the relocated backend:

```powershell
Set-Location 'D:\SKRIPSI\Skripsi_Code\Eksekusi'
py -3.12 -m venv .venv
& '.\.venv\Scripts\python.exe' -m pip install -r 'D:\SKRIPSI\absa\backend\requirements.txt'
Copy-Item 'D:\SKRIPSI\absa\backend\.env.example' 'D:\SKRIPSI\absa\backend\.env'
```

The existing environment remains at
`D:\SKRIPSI\Skripsi_Code\Eksekusi\.venv`. Install backend packages with:

```powershell
& 'D:\SKRIPSI\Skripsi_Code\Eksekusi\.venv\Scripts\python.exe' -m pip install -r 'D:\SKRIPSI\absa\backend\requirements.txt'
Copy-Item 'D:\SKRIPSI\absa\backend\.env.example' 'D:\SKRIPSI\absa\backend\.env'
```

The model dependencies include TensorFlow, PyTorch, Transformers, and
scikit-learn, so a fresh install may require substantial disk space and time.
TensorFlow on native Windows uses CPU; use a compatible WSL2 environment for
GPU inference.

## Configure raw CSV paths

After copying `D:\SKRIPSI\absa\backend\.env.example` to
`D:\SKRIPSI\absa\backend\.env`, the default
paths point to `Skripsi_Code\Eksekusi\Code\uji coba dataset\raw data\raw d1.csv`,
`raw d2.csv`, and `raw d3.csv`. Model files and notebooks stay in
`Skripsi_Code\Eksekusi\Code\uji coba dataset\dataset`; neither datasets nor
model artifacts are copied into the web application. If the workspace moves, set
`SENTIMIND_D1_PATH`, `SENTIMIND_D2_PATH`, and `SENTIMIND_D3_PATH` to the
approved source files. Relative paths resolve from the backend directory.
The source files are read-only to the batch and audit scripts. D1 uses its
`sentiment_label` column when present; D2/D3 require their configured source
label columns.

```powershell
$env:SENTIMIND_D1_PATH = 'D:\datasets\mendeley.csv'
$env:SENTIMIND_D2_PATH = 'D:\datasets\tokopedia.csv'
$env:SENTIMIND_D3_PATH = 'D:\datasets\huggingface.csv'
```

## Run backend and frontend

Run the backend from the application folder. This documented command avoids
the reload parent/child process and uses Uvicorn's normal Windows Ctrl+C
handling; Uvicorn stops accepting new work and waits for active requests and
FastAPI background tasks to finish. The backend creates no unmanaged worker
threads or subprocesses.

```powershell
Set-Location 'D:\SKRIPSI\absa\backend'
& 'D:\SKRIPSI\Skripsi_Code\Eksekusi\.venv\Scripts\python.exe' -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Run the frontend in a second terminal:

```powershell
Set-Location 'D:\SKRIPSI\absa'
Copy-Item .env.example .env.local
npm ci
npm run dev
```

Set `VITE_API_BASE_URL` in `.env.local` if the API differs from
`http://127.0.0.1:8000/api`. Configure backend CORS using
`SENTIMIND_CORS_ORIGINS` if the frontend origin changes.

Verify API connectivity:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/health
Invoke-RestMethod http://127.0.0.1:8000/api/datasets
```

OpenAPI UI is at `http://127.0.0.1:8000/docs`.

## Validate and run batch

From `D:\SKRIPSI\absa\backend`, using the existing environment:

```powershell
$python = 'D:\SKRIPSI\Skripsi_Code\Eksekusi\.venv\Scripts\python.exe'
& $python scripts\validate_models.py --dataset d1
& $python scripts\validate_models.py --load d1 logistic_regression_xlmr
& $python -m pytest -q
```

Batch and generated annotation commands remain available, but are deliberately
not part of the regression checks for this refactor. Batch output goes to
`D:\SKRIPSI\absa\backend\data\processed\<dataset>\`. The run writes
per-review results, per-aspect results, errors, a summary, source-hash
metadata, and a validation report. Run the validator after every batch; it
checks the CSV totals against the raw source. A run is explicit and is never
started at API startup. The API batch endpoint returns a job ID; poll
`GET /api/batch/status/{job_id}`.

Use the paired versioned prediction and blind-sheet files generated above for
manual evaluation. Commands are the same from the backend working directory:

```powershell
& 'D:\SKRIPSI\Skripsi_Code\Eksekusi\.venv\Scripts\python.exe' scripts\prepare_absa_annotations.py --dataset d2 --limit-per-aspect 10
```

After blind annotation and adjudication, run the merge command followed by the
evaluator command above. CLI evaluation checks source row/text traceability;
the original dataset files are never modified.

Frontend checks from `D:\SKRIPSI\absa`:

```powershell
npm run typecheck
npm run lint
npm run build
```

## Endpoints

- `GET /api/health`
- `GET /api/datasets`
- `GET /api/models?dataset_id=d1`
- `GET /api/experiments?dataset_id=d1`
- `POST /api/analyze`
- `GET /api/analytics/{dataset_id}`
- `GET /api/absa-evaluation/status`
- `POST /api/batch/run`
- `GET /api/batch/status/{job_id}`

The batch endpoint accepts `lexicon_baseline` or `model_based`. Analyzer accepts
only review text and hard-votes compatible stored models within D1, D2, and D3,
then gives each dataset group one equal vote. Confidence scores are not used.
The rule-based aspect extractor is limited to `produk`, `harga`, `pengiriman`,
`seller`, and `kemasan`; the same classifier ensemble analyzes each detected
context. This is not a trained or validated ABSA model, and no accuracy claim
is made for the ensemble. If all models fail, the existing lexicon fallback is
used and recorded in backend logs. A tied vote is reported as undetermined.
Notebook metrics and the label “Eksperimen sebelumnya” are preserved with
source cell metadata; D1's earlier-only results are distinct from its final
comparison table.

## Troubleshooting

- If `/api/datasets` reports unavailable, configure the correct CSV path and
  verify the text and overall-label columns listed above.
- If an artifact is unavailable, inspect `/api/models` and run
  `scripts\validate_models.py`. File presence is not a promise of successful
  prediction; incompatibilities are reported on first load.
- XLM-R uses its local encoder on CPU and can take time and memory to load.
- If the frontend reports that it cannot reach the backend, start Uvicorn,
  verify `/api/health`, and confirm `VITE_API_BASE_URL` and CORS origins.
- Sentiment on aspect contexts is an operational inference only. Valid ABSA
  evaluation still needs manually annotated aspect-level ground truth.
