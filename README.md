# Sentimind — Analisis Sentimen & Aspect-Based Sentiment Analysis (Skripsi)

Repository ini berisi kode eksperimen, dataset mentah, artefak model, dan aplikasi web dashboard **Sentimind** untuk penelitian skripsi analisis sentimen ulasan e-commerce berbahasa Indonesia serta *Aspect-Based Sentiment Analysis* (ABSA) pada lima aspek utama: **`produk`**, **`harga`**, **`pengiriman`**, **`seller`**, dan **`kemasan`**.

---

## Ringkasan Penelitian

### Dataset

| ID | Sumber | File | Jumlah Baris | Kolom Utama |
|---|---|---|---:|---|
| **D1** | Mendeley | `raw d1.csv` | 41.711 | `reviewContent`, `sentiment_label`, `rating` |
| **D2** | Tokopedia | `raw d2.csv` | 65.543 | `review_text`, `sentiment_label`, `rating` |
| **D3** | Hugging Face | `raw d3.csv` | 21.840 | `comment`, `sentiment`, `rating` |

### Pendekatan Model

- **Machine Learning Tradisional (TF-IDF):** Logistic Regression, Logistic Regression Tuned (PRLR), dan Linear SVM (termasuk pengujian pengaruh *class weight* pada D2).
- **Deep Learning:** LSTM dan BiLSTM (`.keras`).
- **Representasi XLM-RoBERTa (khusus D1):** XLM-R + Logistic Regression, XLM-R + Linear SVM, XLM-R + LSTM, dan XLM-R + BiLSTM.

### Fitur Dashboard Sentimind

Aplikasi web **Sentimind** dibangun dengan **React + TypeScript + Vite** (frontend) dan **Python + FastAPI** (backend), dengan menu utama:

1. **Research Dashboard** — ringkasan skenario eksperimen (A, B, dan C), lima aspek penelitian, dan akses cepat ke Analyzer.
2. **Dataset** — karakteristik dataset D1/D2/D3, distribusi label sentimen, hasil eksperimen, dan Word Cloud.
3. **Model Comparison** — perbandingan performa model (Accuracy & Macro F1-score) per dataset.
4. **Aspect Improvement Analysis** — analisis distribusi dan *co-occurrence* lima aspek ulasan.
5. **Analyzer** — pengujian langsung kalimat ulasan baru untuk melihat prediksi sentimen keseluruhan serta per aspek melalui backend API.

> Catatan: Sentimen aspek pada pemrosesan *batch* maupun Analyzer menggunakan ekstraksi aspek berbasis aturan/leksikon serta inferensi operasional; evaluasi ABSA berbasis *gold standard* anotasi manusia dijelaskan pada [absa/SENTIMIND_DASHBOARD_DOCUMENTATION.md](./absa/SENTIMIND_DASHBOARD_DOCUMENTATION.md).

---

## Struktur Folder

Struktur folder dipertahankan sesuai konfigurasi path relatif pada `absa/backend/app/core/config.py` dan `.env.example` agar backend dapat langsung membaca dataset serta model tanpa menyalin file.

```text
Skripsi/
├── README.md                                   # Dokumentasi utama repository (file ini)
├── .gitignore                                  # Filter file > 50 MB, venv, node_modules, dsb.
├── absa/                                       # Aplikasi web Sentimind (frontend + backend)
│   ├── src/                                    # Source code React/TypeScript (halaman & komponen UI)
│   ├── public/                                 # Aset publik dan dokumentasi metode analisis
│   ├── package.json                            # Dependensi & script frontend (npm run dev)
│   ├── .env.example                            # Contoh konfigurasi URL API frontend
│   ├── SENTIMIND_DASHBOARD_DOCUMENTATION.md    # Dokumentasi detail perilaku dashboard
│   └── backend/                                # Backend FastAPI
│       ├── app/                                # Endpoint API, konfigurasi path, dan service
│       ├── data/                               # Anotasi, audit dataset, metrik eksperimen
│       │   └── processed/                      # Output batch (di-ignore di Git, > 50 MB)
│       ├── scripts/                            # Script batch, validasi model, audit, evaluasi
│       ├── tests/                              # Unit test backend (pytest)
│       ├── requirements.txt                    # Dependensi Python backend
│       └── .env.example                        # Contoh konfigurasi CORS & path CSV
└── Skripsi_Code/
    └── Eksekusi/
        ├── README.md                           # Catatan teknis setup & validasi awal
        ├── IMPLEMENTATION_STATUS.md            # Riwayat status implementasi
        ├── requirements.txt                    # Dependensi lingkungan riset
        └── Code/uji coba dataset/
            ├── raw data/                       # Dataset mentah (raw d1.csv, raw d2.csv, raw d3.csv)
            └── dataset/
                ├── MendeleyDataset.ipynb       # Notebook eksperimen D1
                ├── TokopediaDataset.ipynb      # Notebook eksperimen D2
                ├── HuggingFaceDataset.ipynb    # Notebook eksperimen D3
                ├── testing.ipynb               # Notebook pengujian
                ├── bar_chart_tabel_4_5_mendeley.png
                └── model/
                    ├── d1/                     # traditional/, deep_learning/, xlmr/
                    ├── d2/                     # traditional/, deep_learning/
                    └── d3/                     # traditional/, deep_learning/
```

---

## Panduan Menjalankan Sentimind dari GitHub

### Prasyarat

- **Git**
- **Python 3.12+** (dengan launcher `py` di Windows)
- **Node.js 18+** & **npm**

### 1. Clone Repository

```powershell
git clone https://github.com/VynLavenda/Skripsi.git
cd Skripsi
```

### 2. Jalankan Backend (Terminal 1)

Masuk ke folder backend:

```powershell
cd absa/backend
```

Jika baru pertama kali menjalankan, install dependensi Python (disarankan menggunakan *virtual environment* atau langsung di environment Python aktif):

```powershell
py -m pip install -r requirements.txt
```

Aktifkan server backend dengan perintah:

```powershell
py -m uvicorn app.main:app --reload
```

Backend akan aktif di:
- **API Docs (Swagger UI):** http://127.0.0.1:8000/docs#/
- **Health Check:** http://127.0.0.1:8000/api/health

> Catatan: Biarkan Terminal 1 tetap berjalan selama dashboard digunakan. Untuk menghentikannya, tekan `Ctrl + C`.

### 3. Jalankan Dashboard Sentimind (Terminal 2)

Buka **terminal baru** dari folder root repository, lalu masuk ke folder `absa`:

```powershell
cd absa
```

Jika baru pertama kali menjalankan, install dependensi frontend:

```powershell
npm install
```

Jalankan dashboard:

```powershell
npm run dev
```

Dashboard **Sentimind** dapat dibuka di browser pada:
- **Dashboard:** http://127.0.0.1:5173/

---

## Konfigurasi Opsional

### Environment Variable

- **Frontend (`absa/.env.local`):** salin dari `absa/.env.example` jika URL backend berbeda dari `http://127.0.0.1:8000/api`.
- **Backend (`absa/backend/.env`):** salin dari `absa/backend/.env.example` jika lokasi dataset `raw d1.csv`, `raw d2.csv`, `raw d3.csv` atau origin CORS berbeda dari default.

### Membuat Data Analitik Batch (Setelah Clone Baru)

Folder `absa/backend/data/processed/` tidak disertakan di GitHub karena ukurannya > 50 MB. Agar statistik dataset dan halaman analisis aspek menampilkan data penuh hasil pemrosesan, jalankan script batch dari folder `absa/backend`:

```powershell
cd absa/backend
py scripts/run_batch.py --dataset d1 --method lexicon_baseline
py scripts/run_batch.py --dataset d2 --method lexicon_baseline
py scripts/run_batch.py --dataset d3 --method lexicon_baseline
```

---

## Catatan File yang Tidak Disertakan di GitHub

Sesuai aturan pada `.gitignore` untuk menghindari file/arsip berukuran besar dan file lokal:

- `model.safetensors` (~1,06 GB) — bobot encoder XLM-RoBERTa (diperlukan secara lokal jika ingin memuat varian model XLM-R pada D1; model tradisional & `.keras` tetap tersedia di repository).
- `absa/backend/data/processed/` (~62 MB) — hasil pemrosesan batch (dapat dibuat ulang dengan perintah di atas).
- `*.zip` (termasuk `model.zip` dan `code.zip`).
- `.venv/`, `node_modules/`, `dist/`, `Paper/`, dan `Penulisan/`.

---

## Dokumentasi Tambahan

- [absa/SENTIMIND_DASHBOARD_DOCUMENTATION.md](./absa/SENTIMIND_DASHBOARD_DOCUMENTATION.md) — dokumentasi implementasi detail dashboard Sentimind
- [absa/backend/README.md](./absa/backend/README.md) — panduan backend FastAPI dan validasi model
- [Skripsi_Code/Eksekusi/README.md](./Skripsi_Code/Eksekusi/README.md) — dokumentasi teknis riset dan audit dataset
