# SENTIMIND backend

The FastAPI application and its generated app data live in this directory.
Raw CSVs, notebooks, saved model artifacts, and the Python virtual environment
remain under `D:\SKRIPSI\Skripsi_Code\Eksekusi`; the backend reads them in
place without copying or changing them.

## Setup and startup

The existing environment is `D:\SKRIPSI\Skripsi_Code\Eksekusi\.venv`. Copy
`.env.example` to `.env` only when overriding defaults. The default source
paths and model root are resolved from this backend's file location, not the
terminal's current directory.

```powershell
Set-Location 'D:\SKRIPSI\absa\backend'
& 'D:\SKRIPSI\Skripsi_Code\Eksekusi\.venv\Scripts\python.exe' -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Run this without `--reload` on Windows. Press `Ctrl+C` to stop. Uvicorn's
normal signal handling stops new requests and waits for active requests and
FastAPI background tasks to finish. The backend creates no unmanaged threads,
executors, or subprocesses.

Run the frontend from a second PowerShell terminal in `D:\SKRIPSI\absa` with
`npm run dev`. The default API URL is `http://127.0.0.1:8000/api`.

## Analyzer and model status

The Analyzer uses the stored models that load successfully: hard votes are
combined within each dataset group, then each of D1, D2, and D3 receives one
equal-weight vote. Model confidence scores are not used. Ties are reported as
undetermined; individual model failures are logged and excluded. The existing
lexicon fallback is used only when every model fails. This does not train a
combined model or establish improved accuracy.

All 22 registered artifacts (11 D1, 6 D2, 5 D3) completed a local inference
smoke check. The saved class encoders use the order `negative`, `neutral`,
`positive`. The D1 XLM-R encoder is shared in memory rather than loaded once
per classifier. This smoke check verifies loading and inference compatibility,
not model quality or ABSA performance.

Run tests and API checks with the existing environment:

```powershell
Set-Location 'D:\SKRIPSI\absa\backend'
& 'D:\SKRIPSI\Skripsi_Code\Eksekusi\.venv\Scripts\python.exe' -m pytest -q
Invoke-RestMethod http://127.0.0.1:8000/api/health
```

Dataset source files, saved notebook metrics, and model artifacts are not
recomputed by these checks. D1's earlier-only notebook results are labeled
“Eksperimen sebelumnya” and remain separate from its final comparison table.
